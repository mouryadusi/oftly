#!/usr/bin/env bash
# Consistent backup of the whole data directory (accounts + every account's database and photos). Safe while OFTLY is running.
# Usage: ./scripts/backup.sh [destination-folder]      Restore: see docs/DEPLOYMENT.md
set -e
cd "$(dirname "$0")/.."
PY=python3; [ -x .venv/bin/python ] && PY=.venv/bin/python
cd backend && "$PY" -m app.backup backup --data "${OFTLY_DATA:-../data}" --to "${1:-../backups}"
