#!/usr/bin/env sh
set -eu

SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
APP_DIR=$(CDPATH= cd -- "$SCRIPT_DIR/.." && pwd)
VENV_DIR=${VENV_DIR:-$APP_DIR/.venv}
ENV_FILE=${SUPER_RUN_ENV_FILE:-$APP_DIR/.env}

exec "$VENV_DIR/bin/python" "$APP_DIR/super_run.py" \
    --live \
    --max-batches 0 \
    --env-file "$ENV_FILE" \
    "$@"
