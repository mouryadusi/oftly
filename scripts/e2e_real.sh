#!/usr/bin/env bash
# Real-server end-to-end run (needs: pip install -r requirements-dev.txt && playwright install chromium). Starts uvicorn on a temp data dir.
set -e
cd "$(dirname "$0")/.."
python3 tests/frontend/e2e_real.py
