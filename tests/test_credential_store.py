from __future__ import annotations

import json
import os
from pathlib import Path
import sys
import tempfile
import unittest


PROJECT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_DIR))

from credential_store import (  # noqa: E402
    Argon2Parameters,
    CredentialStoreError,
    Credentials,
    decrypt_credentials,
    encrypt_credentials,
    read_credential_file,
    write_credential_file,
)


FAST_TEST_PARAMETERS = Argon2Parameters(
    iterations=1,
    lanes=1,
    memory_cost_kib=2**13,
)
PASSPHRASE = "correct horse battery staple"


class CredentialStoreTests(unittest.TestCase):
    def test_authenticated_encryption_round_trip(self) -> None:
        credentials = Credentials("brain@example.com", "very-secret-password")
        envelope = encrypt_credentials(
            credentials,
            PASSPHRASE,
            parameters=FAST_TEST_PARAMETERS,
        )

        serialized = json.dumps(envelope)
        self.assertNotIn(credentials.email, serialized)
        self.assertNotIn(credentials.password, serialized)
        self.assertEqual(credentials, decrypt_credentials(envelope, PASSPHRASE))

    def test_wrong_passphrase_and_tampering_are_rejected(self) -> None:
        envelope = encrypt_credentials(
            Credentials("brain@example.com", "very-secret-password"),
            PASSPHRASE,
            parameters=FAST_TEST_PARAMETERS,
        )
        with self.assertRaisesRegex(CredentialStoreError, "decryption failed"):
            decrypt_credentials(envelope, "this is the wrong passphrase")

        envelope["cipher"]["token"] = envelope["cipher"]["token"][:-2] + "AA"
        with self.assertRaisesRegex(CredentialStoreError, "decryption failed"):
            decrypt_credentials(envelope, PASSPHRASE)

    def test_file_is_utf8_atomic_and_owner_only(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            path = Path(temporary_directory) / "credentials.enc"
            credentials = Credentials("brain@example.com", "very-secret-password")
            write_credential_file(
                path,
                credentials,
                PASSPHRASE,
                parameters=FAST_TEST_PARAMETERS,
            )

            self.assertFalse(path.read_bytes().startswith(b"\xef\xbb\xbf"))
            self.assertEqual(credentials, read_credential_file(path, PASSPHRASE))
            if os.name != "nt":
                self.assertEqual(0o600, path.stat().st_mode & 0o777)
            with self.assertRaisesRegex(CredentialStoreError, "already exists"):
                write_credential_file(
                    path,
                    credentials,
                    PASSPHRASE,
                    parameters=FAST_TEST_PARAMETERS,
                )


if __name__ == "__main__":
    unittest.main()
