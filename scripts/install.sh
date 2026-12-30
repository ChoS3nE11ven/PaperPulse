#!/bin/sh
set -eu
umask 077
cd "$(dirname "$0")/.."
case "${1:-}" in
  ""|--semantic) ;;
  *) echo "Usage: sh scripts/install.sh [--semantic]" >&2; exit 2 ;;
esac
if [ -e .venv ] || [ -L .venv ]; then
  echo "Existing .venv detected. Use a new checkout to install." >&2
  exit 1
fi
"${PYTHON:-python3.11}" -I -m venv .venv
export PIP_DISABLE_PIP_VERSION_CHECK=1
.venv/bin/python -I -m pip install --no-cache-dir .
if [ "${1:-}" = "--semantic" ]; then
  .venv/bin/python -I -m pip install --no-cache-dir -r requirements-semantic.txt
  .venv/bin/python -I -B scripts/download_model.py
fi
echo "Run .venv/bin/paperpulse demo"
