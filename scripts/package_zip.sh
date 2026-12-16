#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

OUT_FILE="${1:-Rafael-Resource-Monitor-Submission.zip}"

python3 - "$ROOT_DIR" "$OUT_FILE" <<'PY'
import os
import sys
import zipfile
from pathlib import Path

root = Path(sys.argv[1]).resolve()
out_path = root / sys.argv[2]

EXCLUDED_DIRS = {
    ".git",
    ".venv",
    "venv",
    "node_modules",
    "dist",
    "build",
    "data",
    "__pycache__",
    ".pytest_cache",
}
EXCLUDED_FILES = {
    ".DS_Store",
    "Computer_Monitoring_Assignment.pdf",
    out_path.name,
}

added = 0
with zipfile.ZipFile(out_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in EXCLUDED_DIRS)
        for fname in sorted(filenames):
            if fname in EXCLUDED_FILES or fname.endswith((".pyc", ".zip", ".db", ".db-wal", ".db-shm", ".mov", ".mp4")):
                continue
            full_path = Path(dirpath) / fname
            rel_path = full_path.relative_to(root)
            zf.write(full_path, rel_path)
            added += 1

size_kb = out_path.stat().st_size / 1024.0
print(f"Created {out_path.name} ({added} files, {size_kb:.1f} KB)")
PY
