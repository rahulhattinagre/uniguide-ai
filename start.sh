#!/bin/sh
set -eu
cd "$(dirname "$0")"
if [ ! -x .venv/bin/python ]; then
    python3 -m venv .venv
fi
if [ ! -f .venv/installed.flag ]; then
    .venv/bin/python -m pip install -r requirements.txt
    touch .venv/installed.flag
fi
echo "Open http://127.0.0.1:5050 when the server is ready"
exec .venv/bin/python app.py
