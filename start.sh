#!/bin/sh
# Acty Flare Studio - starts the app and opens it in your browser.
cd "$(dirname "$0")"
PY=$(command -v python3 || command -v python)
[ -z "$PY" ] && { echo "Python 3 is needed: https://www.python.org/downloads/"; exit 1; }
"$PY" -c "import numpy, manifold3d" 2>/dev/null || "$PY" -m pip install --user -r requirements.txt || exit 1
exec "$PY" app.py "$@"
