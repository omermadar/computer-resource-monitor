#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

echo "==> Setting up Python virtual environment in .venv..."
if [ ! -d ".venv" ]; then
  python3 -m venv .venv
fi

.venv/bin/python -m pip install --upgrade pip
.venv/bin/pip install -r agent/requirements.txt -r server/requirements.txt pytest

if [ -f "frontend/package.json" ]; then
  echo "==> Installing frontend dependencies..."
  (cd frontend && npm install)
fi

echo "==> Install complete."
