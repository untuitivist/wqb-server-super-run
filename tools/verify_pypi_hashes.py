#!/usr/bin/env python3
"""Compare vendored wheel hashes with the official PyPI JSON API."""

from __future__ import annotations

from email.parser import BytesParser
from email.policy import default
import hashlib
import json
from pathlib import Path
from urllib.parse import quote
from urllib.request import Request, urlopen
import zipfile


ROOT = Path(__file__).resolve().parents[1]
WHEEL_DIR = ROOT / "vendor" / "wheels"


def _wheel_identity(path: Path) -> tuple[str, str]:
    with zipfile.ZipFile(path) as archive:
        metadata_names = [
            name
            for name in archive.namelist()
            if name.endswith(".dist-info/METADATA")
        ]
        if len(metadata_names) != 1:
            raise ValueError(f"wheel has an invalid METADATA layout: {path.name}")
        metadata = BytesParser(policy=default).parsebytes(
            archive.read(metadata_names[0])
        )
    name = metadata.get("Name")
    version = metadata.get("Version")
    if not name or not version:
        raise ValueError(f"wheel metadata lacks Name or Version: {path.name}")
    return str(name), str(version)


def _official_hashes(name: str, version: str) -> dict[str, str]:
    url = f"https://pypi.org/pypi/{quote(name)}/{quote(version)}/json"
    request = Request(url, headers={"User-Agent": "super-run-vendor-verifier/1"})
    with urlopen(request, timeout=30) as response:
        value = json.load(response)
    return {
        item["filename"]: item["digests"]["sha256"]
        for item in value.get("urls", [])
        if isinstance(item, dict)
    }


def main() -> int:
    errors: list[str] = []
    cache: dict[tuple[str, str], dict[str, str]] = {}
    wheels = sorted(WHEEL_DIR.glob("*.whl"))
    for path in wheels:
        try:
            identity = _wheel_identity(path)
            if identity not in cache:
                cache[identity] = _official_hashes(*identity)
            expected = cache[identity]
            official_digest = expected.get(path.name)
            local_digest = hashlib.sha256(path.read_bytes()).hexdigest()
            if official_digest is None:
                errors.append(f"wheel is absent from official PyPI: {path.name}")
            elif local_digest != official_digest:
                errors.append(f"official PyPI hash mismatch: {path.name}")
        except (KeyError, OSError, ValueError, zipfile.BadZipFile) as exc:
            errors.append(str(exc))

    result = {
        "event": "pypi_hash_verification",
        "status": "failed" if errors else "ok",
        "packages": len(cache),
        "wheels": len(wheels),
        "errors": errors,
    }
    print(json.dumps(result, ensure_ascii=False, sort_keys=True), flush=True)
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
