#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
if [[ ! -x .venv/bin/python ]]; then
    echo "Execute primeiro bash install-linux.sh"; exit 1
fi
exec .venv/bin/python eyemouse_desktop.py
