#!/usr/bin/env bash
# Starts the mail plugin (ai-serve starts it through its manifest).
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"
[ -x .venv/bin/python ] || { echo "Run ./setup.sh first." >&2; exit 1; }
exec .venv/bin/python -m uvicorn mail_plugin.app:app --host 127.0.0.1 --port "${PORT:-8101}"
