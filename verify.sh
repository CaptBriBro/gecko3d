#!/bin/sh
# Full local verification. This script uses the real production dependencies.
set -eu
cd "$(dirname "$0")"
[ -x backend/.venv/bin/python ] || python3 -m venv backend/.venv
backend/.venv/bin/python -m pip install -r backend/requirements.txt
(cd backend && OMP_NUM_THREADS=1 PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 .venv/bin/python -m pytest -q)
(cd frontend && npm install && npm run check && npm run build)
