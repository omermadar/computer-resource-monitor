#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "${BASH_SOURCE[0]}")"
PORT="${PORT:-8001}"

if [ ! -x ".venv/bin/python" ]; then
  echo "Creating agent virtual environment..."
  python3 -m venv .venv
fi

echo "Installing agent dependencies..."
.venv/bin/pip install -q -r requirements.txt

echo "Starting Resource Monitor Agent on 0.0.0.0:${PORT}"
exec .venv/bin/uvicorn main:app --host 0.0.0.0 --port "${PORT}"
