#!/bin/bash
set -eu
unset OPENAI_API_KEY DEEPSEEK_API_KEY
export CAREERCOMPASS_REPORT_VERSION=v3
export HOSTNAME=0.0.0.0
export CAREERCOMPASS_DB=/tmp/demo.sqlite3
uvicorn apps.api.main:app --host 127.0.0.1 --port 8765 --no-access-log --no-proxy-headers &
api=$!
unset LLM_API_KEY
node /web/server.js &
web=$!
trap 'kill "$api" "$web" 2>/dev/null || true' EXIT
trap 'exit 0' INT TERM
wait -n
exit 1
