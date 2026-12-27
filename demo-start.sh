#!/bin/bash
set -eu
unset LLM_API_KEY OPENAI_API_KEY DEEPSEEK_API_KEY
export HOSTNAME=0.0.0.0
export CAREERCOMPASS_DB=/tmp/demo.sqlite3
uvicorn apps.api.main:app --host 127.0.0.1 --port 8765 --no-access-log --no-proxy-headers &
api=$!
node /web/server.js &
web=$!
trap 'kill "$api" "$web" 2>/dev/null || true' EXIT
trap 'exit 0' INT TERM
wait -n
exit 1
