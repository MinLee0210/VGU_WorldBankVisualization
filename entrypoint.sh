#!/usr/bin/env bash
set -euo pipefail

APP_PORT="${APP_PORT:-8501}"

echo "Checking if APP_PORT $APP_PORT is in use..."
if command -v lsof >/dev/null 2>&1; then
    if lsof -Pi :"$APP_PORT" -sTCP:LISTEN -t >/dev/null; then
        echo "Error: APP_PORT $APP_PORT is already in use. Please stop the existing process." >&2
        exit 1
    fi
fi

exec streamlit run app.py \
  --server.headless true \
  --server.port "$APP_PORT"