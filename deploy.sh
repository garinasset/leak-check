#!/bin/bash

set -Eeuo pipefail

: "${APP_NAME:?APP_NAME must be supplied by deploy workflow}"
if [[ ! "$APP_NAME" =~ ^[a-zA-Z0-9][a-zA-Z0-9._-]*$ ]]; then
    echo "Invalid application name: $APP_NAME" >&2
    exit 1
fi

APP_DIR="/home/deploy/${APP_NAME}"
SERVICE="uvicorn-${APP_NAME}.service"
UV="/home/deploy/.local/bin/uv"

trap 'echo "ERROR: Deployment failed at line $LINENO" >&2' ERR

export PATH="/home/deploy/.local/bin:/usr/local/bin:/usr/bin:/bin:$PATH"

cd "$APP_DIR"

if [[ ! -s db/leak-check.db ]]; then
    echo "ERROR: db/leak-check.db is missing or empty; migrate the database before deploying" >&2
    exit 1
fi

echo "==> uv: $("$UV" --version)"
echo "==> Installing dependencies"
"$UV" sync --frozen
echo "==> Python: $("$UV" run --frozen python --version)"

echo "==> Restarting $SERVICE"
sudo systemctl restart "$SERVICE"
sudo systemctl --no-pager --full status "$SERVICE"

echo "==> Deployment finished."
