#!/usr/bin/env python3
"""Verify repository completeness, encoding, and vendored dependency hashes."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
WHEEL_DIR = ROOT / "vendor" / "wheels"
MANIFEST = WHEEL_DIR / "SHA256SUMS"
IGNORED_PARTS = {
    ".git",
    ".pytest_cache",
    ".super-run",
    ".venv",
    "__pycache__",
    "artifacts",
    "build",
    "dist",
}
TEXT_SUFFIXES = {
    "",
    ".example",
    ".json",
    ".lock",
    ".md",
    ".py",
    ".service",
    ".sh",
    ".txt",
    ".yaml",
    ".yml",
}
REQUIRED_FILES = {
    ".dockerignore",
    ".editorconfig",
    ".env.example",
    ".gitattributes",
    ".gitignore",
    ".github/workflows/ci.yml",
    "Dockerfile",
    "README.md",
    "compose.yaml",
    "credential_store.py",
    "deploy/install.sh",
    "deploy/run-live.sh",
    "deploy/super-runctl.sh",
    "deploy/super-run.service",
    "region_delay_universe_neutralization_lib.json",
    "super_run.py",
    "super_runctl.py",
    "super_setting.py",
    "tools/verify_pypi_hashes.py",
    "vendor/requirements.lock",
    "vendor/wheels/SHA256SUMS",
}


def _load_manifest() -> dict[str, str]:
    entries: dict[str, str] = {}
    for line_number, raw_line in enumerate(
        MANIFEST.read_text(encoding="utf-8").splitlines(), start=1
    ):
        line = raw_line.strip()
        if not line:
            continue
        digest, separator, filename = line.partition("  ")
        if not separator or len(digest) != 64 or not filename:
            raise ValueError(f"invalid SHA256SUMS line {line_number}")
        entries[filename] = digest
    return entries


def _is_ignored(path: Path) -> bool:
    if any(
        part in IGNORED_PARTS
        or part.startswith(".venv-")
        or part.endswith(".egg-info")
        for part in path.parts
    ):
        return True
    return path.name in {".coverage", ".credentials.enc"} or path.suffix.lower() in {
        ".log",
        ".pyc",
        ".pyo",
    }


def main() -> int:
    errors: list[str] = []
    included_paths = [
        path for path in ROOT.rglob("*") if path.is_file() and not _is_ignored(path)
    ]
    actual_files = {
        path.relative_to(ROOT).as_posix() for path in included_paths
    }
    missing = sorted(REQUIRED_FILES - actual_files)
    if missing:
        errors.append("missing required files: " + ", ".join(missing))
    if (ROOT / ".env").exists():
        errors.append("root .env must never be committed")

    for path in ROOT.rglob("*"):
        if not path.is_file() or _is_ignored(path):
            continue
        if path.suffix.lower() not in TEXT_SUFFIXES:
            continue
        raw = path.read_bytes()
        relative = path.relative_to(ROOT).as_posix()
        if raw.startswith(b"\xef\xbb\xbf"):
            errors.append(f"UTF-8 BOM is not allowed: {relative}")
        try:
            raw.decode("utf-8")
        except UnicodeDecodeError:
            errors.append(f"file is not valid UTF-8: {relative}")

    try:
        manifest = _load_manifest()
    except (OSError, ValueError) as exc:
        errors.append(str(exc))
        manifest = {}

    actual_wheels = {path.name for path in WHEEL_DIR.glob("*.whl")}
    if actual_wheels != set(manifest):
        errors.append(
            "wheel set differs from SHA256SUMS: "
            f"actual={sorted(actual_wheels)!r}, expected={sorted(manifest)!r}"
        )
    for filename, expected_digest in manifest.items():
        path = WHEEL_DIR / filename
        if not path.is_file():
            continue
        actual_digest = hashlib.sha256(path.read_bytes()).hexdigest()
        if actual_digest != expected_digest:
            errors.append(f"wheel hash mismatch: {filename}")

    result = {
        "event": "repository_verification",
        "status": "failed" if errors else "ok",
        "files": len(actual_files),
        "repository_bytes": sum(path.stat().st_size for path in included_paths),
        "wheels": len(actual_wheels),
        "wheel_bytes": sum(path.stat().st_size for path in WHEEL_DIR.glob("*.whl")),
        "errors": errors,
    }
    print(json.dumps(result, ensure_ascii=False, sort_keys=True), flush=True)
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
