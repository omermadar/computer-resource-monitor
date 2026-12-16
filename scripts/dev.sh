#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

NO_AGENT=0
for arg in "$@"; do
  if [ "$arg" = "--no-agent" ]; then
    NO_AGENT=1
  fi
done

if [ ! -x ".venv/bin/uvicorn" ]; then
  echo "Missing .venv dependencies. Run ./scripts/install.sh first."
  exit 1
fi

PIDS=()
cleanup() {
  echo ""
  echo "==> Stopping services..."
  for pid in "${PIDS[@]:-}"; do
    if kill -0 "$pid" 2>/dev/null; then
      kill "$pid" 2>/dev/null || true
    fi
  done
  wait 2>/dev/null || true
}
trap cleanup EXIT INT TERM

if [ "$NO_AGENT" -eq 0 ]; then
  echo "==> Starting local Agent on http://127.0.0.1:8001"
  PYTHONPATH="$ROOT_DIR" .venv/bin/uvicorn agent.main:app --host 127.0.0.1 --port 8001 &
  PIDS+=($!)
fi

echo "==> Starting Central Server on http://0.0.0.0:8000"
PYTHONPATH="$ROOT_DIR" .venv/bin/uvicorn server.main:app --host 0.0.0.0 --port 8000 &
PIDS+=($!)

if [ -d "frontend/node_modules" ]; then
  echo "==> Starting Web Dashboard on http://localhost:5173"
  (cd frontend && npm run dev -- --host 0.0.0.0 --port 5173) &
  PIDS+=($!)
fi

echo "==> Stack is running. Press Ctrl+C to stop."
wait
