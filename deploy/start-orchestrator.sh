#!/bin/sh
set -eu

for attempt in $(seq 1 60); do
  if /app/.venv/bin/python -c 'import urllib.request; [urllib.request.urlopen(url, timeout=1).read() for url in ("http://127.0.0.1:8001/.well-known/agent-card.json", "http://127.0.0.1:8002/.well-known/agent-card.json")]' >/dev/null 2>&1; then
    break
  fi
  sleep 1
done

exec /app/.venv/bin/uvicorn --factory orquestrador.main:criar_app --host 127.0.0.1 --port 8000 --no-access-log
