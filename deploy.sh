#!/bin/bash
set -eu
export APP_BASE_URL="${RENDER_EXTERNAL_URL:-http://localhost:10000}"
export CORS_ORIGINS="$APP_BASE_URL"
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 &
api=$!
env -i BUNDLE_API=1 NEXT_PUBLIC_API_URL=/api/v1 PATH="$PATH" HOME="$HOME" NODE_ENV=production NEXT_TELEMETRY_DISABLED=1 HOSTNAME=0.0.0.0 PORT="${PORT:-10000}" node /web/node_modules/next/dist/bin/next start /web -H 0.0.0.0 &
web=$!
trap 'kill "$api" "$web" 2>/dev/null || true' EXIT
trap 'exit 0' TERM INT
wait -n "$api" "$web"
