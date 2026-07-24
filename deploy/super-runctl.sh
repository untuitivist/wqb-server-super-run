#!/usr/bin/env sh
set -eu

SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
APP_DIR=$(CDPATH= cd -- "$SCRIPT_DIR/.." && pwd)
VENV_DIR=${VENV_DIR:-$APP_DIR/.venv}

exec "$VENV_DIR/bin/python" "$APP_DIR/super_runctl.py" "$@"
