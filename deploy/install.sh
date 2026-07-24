#!/usr/bin/env sh
set -eu

SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
APP_DIR=$(CDPATH= cd -- "$SCRIPT_DIR/.." && pwd)
PYTHON_BIN=${PYTHON_BIN:-python3}
VENV_DIR=${VENV_DIR:-$APP_DIR/.venv}

"$PYTHON_BIN" -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 11) else "Python 3.11 or newer is required")'
"$PYTHON_BIN" "$APP_DIR/tools/verify_repo.py"
"$PYTHON_BIN" -m venv "$VENV_DIR"
"$VENV_DIR/bin/python" -m pip install \
    --disable-pip-version-check \
    --no-index \
    --find-links "$APP_DIR/vendor/wheels" \
    --require-hashes \
    --requirement "$APP_DIR/vendor/requirements.lock"
"$VENV_DIR/bin/python" -m unittest discover -s "$APP_DIR/tests" -v
"$VENV_DIR/bin/python" "$APP_DIR/super_run.py" --dry-run --seed 20260724

printf '%s\n' "Installation complete: $VENV_DIR"
