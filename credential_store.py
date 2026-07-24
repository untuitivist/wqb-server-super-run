#!/usr/bin/env python3
"""Authenticated, password-based storage for BRAIN credentials."""

from __future__ import annotations

import base64
import json
import os
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Mapping

from cryptography.fernet import Fernet, InvalidToken
from cryptography.hazmat.primitives.kdf.argon2 import Argon2id


FORMAT_NAME = "super-run-credentials"
FORMAT_VERSION = 1
MIN_PASSPHRASE_LENGTH = 12
SALT_BYTES = 16


class CredentialStoreError(ValueError):
    """Raised when a credential file is invalid or cannot be decrypted."""


@dataclass(frozen=True, slots=True)
class Credentials:
    email: str
    password: str

    def validate(self) -> None:
        if not self.email.strip():
            raise CredentialStoreError("BRAIN email must not be empty")
        if not self.password:
            raise CredentialStoreError("BRAIN password must not be empty")

    def as_dict(self) -> dict[str, str]:
        self.validate()
        return {"email": self.email.strip(), "password": self.password}


@dataclass(frozen=True, slots=True)
class Argon2Parameters:
    length: int = 32
    iterations: int = 3
    lanes: int = 4
    memory_cost_kib: int = 2**16

    def validate(self) -> None:
        if self.length != 32:
            raise CredentialStoreError("unsupported Argon2id output length")
        if not 1 <= self.iterations <= 10:
            raise CredentialStoreError("unsafe Argon2id iteration count")
        if not 1 <= self.lanes <= 16:
            raise CredentialStoreError("unsafe Argon2id lane count")
        if not 2**13 <= self.memory_cost_kib <= 2**18:
            raise CredentialStoreError("unsafe Argon2id memory cost")

    def as_dict(self, salt: bytes) -> dict[str, Any]:
        self.validate()
        return {
            "name": "argon2id",
            "salt": base64.urlsafe_b64encode(salt).decode("ascii"),
            "length": self.length,
            "iterations": self.iterations,
            "lanes": self.lanes,
            "memory_cost_kib": self.memory_cost_kib,
        }


DEFAULT_ARGON2_PARAMETERS = Argon2Parameters()


def _decode_base64(value: object, *, field: str) -> bytes:
    if not isinstance(value, str):
        raise CredentialStoreError(f"{field} must be base64 text")
    try:
        return base64.b64decode(value, altchars=b"-_", validate=True)
    except (ValueError, TypeError) as exc:
        raise CredentialStoreError(f"{field} is not valid base64") from exc


def _parse_kdf(value: object) -> tuple[Argon2Parameters, bytes]:
    if not isinstance(value, Mapping) or value.get("name") != "argon2id":
        raise CredentialStoreError("unsupported credential KDF")
    try:
        parameters = Argon2Parameters(
            length=int(value["length"]),
            iterations=int(value["iterations"]),
            lanes=int(value["lanes"]),
            memory_cost_kib=int(value["memory_cost_kib"]),
        )
    except (KeyError, TypeError, ValueError) as exc:
        raise CredentialStoreError("invalid Argon2id parameters") from exc
    parameters.validate()
    salt = _decode_base64(value.get("salt"), field="KDF salt")
    if len(salt) != SALT_BYTES:
        raise CredentialStoreError("KDF salt must be 16 bytes")
    return parameters, salt


def _derive_fernet_key(
    passphrase: str,
    salt: bytes,
    parameters: Argon2Parameters,
) -> bytes:
    if not passphrase:
        raise CredentialStoreError("master passphrase must not be empty")
    parameters.validate()
    kdf = Argon2id(
        salt=salt,
        length=parameters.length,
        iterations=parameters.iterations,
        lanes=parameters.lanes,
        memory_cost=parameters.memory_cost_kib,
    )
    return base64.urlsafe_b64encode(kdf.derive(passphrase.encode("utf-8")))


def encrypt_credentials(
    credentials: Credentials,
    passphrase: str,
    *,
    parameters: Argon2Parameters = DEFAULT_ARGON2_PARAMETERS,
) -> dict[str, Any]:
    """Return a versioned authenticated-encryption envelope."""
    credentials.validate()
    if len(passphrase) < MIN_PASSPHRASE_LENGTH:
        raise CredentialStoreError(
            f"master passphrase must contain at least {MIN_PASSPHRASE_LENGTH} characters"
        )
    salt = os.urandom(SALT_BYTES)
    key = _derive_fernet_key(passphrase, salt, parameters)
    plaintext = json.dumps(
        {"version": 1, **credentials.as_dict()},
        ensure_ascii=False,
        separators=(",", ":"),
        sort_keys=True,
    ).encode("utf-8")
    token = Fernet(key).encrypt(plaintext).decode("ascii")
    return {
        "format": FORMAT_NAME,
        "version": FORMAT_VERSION,
        "kdf": parameters.as_dict(salt),
        "cipher": {"name": "fernet", "token": token},
    }


def decrypt_credentials(envelope: object, passphrase: str) -> Credentials:
    """Authenticate and decrypt a versioned credential envelope."""
    if not isinstance(envelope, Mapping):
        raise CredentialStoreError("credential file must contain a JSON object")
    if envelope.get("format") != FORMAT_NAME or envelope.get("version") != FORMAT_VERSION:
        raise CredentialStoreError("unsupported credential file format")
    parameters, salt = _parse_kdf(envelope.get("kdf"))
    cipher = envelope.get("cipher")
    if not isinstance(cipher, Mapping) or cipher.get("name") != "fernet":
        raise CredentialStoreError("unsupported credential cipher")
    token = cipher.get("token")
    if not isinstance(token, str):
        raise CredentialStoreError("credential token must be text")
    key = _derive_fernet_key(passphrase, salt, parameters)
    try:
        plaintext = Fernet(key).decrypt(token.encode("ascii"))
    except (InvalidToken, UnicodeEncodeError, ValueError) as exc:
        raise CredentialStoreError(
            "credential decryption failed: wrong passphrase or damaged file"
        ) from exc
    try:
        payload = json.loads(plaintext.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise CredentialStoreError("decrypted credential payload is invalid") from exc
    if not isinstance(payload, Mapping) or payload.get("version") != 1:
        raise CredentialStoreError("unsupported decrypted credential payload")
    email = payload.get("email")
    password = payload.get("password")
    if not isinstance(email, str) or not isinstance(password, str):
        raise CredentialStoreError("decrypted credential fields are invalid")
    credentials = Credentials(email=email, password=password)
    credentials.validate()
    return credentials


def write_credential_file(
    path: Path,
    credentials: Credentials,
    passphrase: str,
    *,
    overwrite: bool = False,
    parameters: Argon2Parameters = DEFAULT_ARGON2_PARAMETERS,
) -> None:
    """Atomically write a UTF-8 credential envelope with owner-only permissions."""
    path = path.resolve()
    if path.exists() and not overwrite:
        raise CredentialStoreError(f"credential file already exists: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    envelope = encrypt_credentials(credentials, passphrase, parameters=parameters)
    serialized = (
        json.dumps(envelope, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    ).encode("utf-8")
    descriptor, temporary_name = tempfile.mkstemp(
        prefix=f".{path.name}.", suffix=".tmp", dir=path.parent
    )
    temporary_path = Path(temporary_name)
    try:
        if os.name != "nt":
            os.fchmod(descriptor, 0o600)
        with os.fdopen(descriptor, "wb") as handle:
            descriptor = -1
            handle.write(serialized)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary_path, path)
        if os.name != "nt":
            path.chmod(0o600)
    finally:
        if descriptor >= 0:
            os.close(descriptor)
        if temporary_path.exists():
            temporary_path.unlink()


def read_credential_file(path: Path, passphrase: str) -> Credentials:
    try:
        raw = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise CredentialStoreError(f"cannot read credential file: {path}") from exc
    try:
        envelope = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise CredentialStoreError("credential file is not valid JSON") from exc
    return decrypt_credentials(envelope, passphrase)


def mask_password(password: str) -> str:
    if not password:
        return ""
    return "*" * min(max(len(password), 8), 16)
