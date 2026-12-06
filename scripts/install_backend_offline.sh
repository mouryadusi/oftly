#!/usr/bin/env bash
# Installs the backend into a virtualenv from a supplied wheelhouse ONLY (no network, no index). Refuses to run without one.
# Usage: bash scripts/install_backend_offline.sh [wheelhouse_dir]   (default ./wheelhouse, made by scripts/make_wheelhouse.sh)
set -euo pipefail
cd "$(dirname "$0")/.."
W="${1:-wheelhouse}"
[ -d "$W" ] || { echo "no wheelhouse at $W: build one with scripts/make_wheelhouse.sh on a machine allowed to reach PyPI"; exit 2; }
[ -f "$W/SHA256SUMS" ] && ( cd "$W" && sha256sum -c SHA256SUMS --quiet ) || { echo "missing or failing $W/SHA256SUMS"; exit 2; }
python3 -m venv .venv
. .venv/bin/activate
pip install --no-index --find-links "$W" -r requirements.txt -r requirements-dev.txt pip-audit
pip freeze > requirements.lock
echo "Installed. Frozen versions written to requirements.lock (review, then commit it)."
echo "Next: python3 -m pytest -q   and   pip-audit -r requirements.txt   (pip-audit queries a vulnerability database, so it needs network access to an allowed source)"
