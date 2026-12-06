#!/usr/bin/env bash
# RUN ON A MACHINE THAT IS ALLOWED TO REACH PyPI (your laptop or CI). Downloads every backend dependency, with transitive ones,
# into ./wheelhouse so an isolated machine can install with scripts/install_backend_offline.sh. Writes wheelhouse/SHA256SUMS.
# Pick the Python version and platform of the TARGET machine, e.g.:  PYVER=3.13 PLATFORM=manylinux2014_x86_64 bash scripts/make_wheelhouse.sh
set -euo pipefail
cd "$(dirname "$0")/.."
OUT="${1:-wheelhouse}"; mkdir -p "$OUT"
args=(-r requirements.txt -r requirements-dev.txt -d "$OUT")
if [ -n "${PLATFORM:-}" ]; then args+=(--platform "$PLATFORM" --python-version "${PYVER:?set PYVER with PLATFORM}" --only-binary=:all:); fi
python3 -m pip download "${args[@]}"
python3 -m pip download pip-audit -d "$OUT"
( cd "$OUT" && sha256sum * > SHA256SUMS )
echo "Wheelhouse: $OUT ($(ls "$OUT" | wc -l) files). Copy it to the isolated machine together with this repository."
