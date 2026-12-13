#!/usr/bin/env bash
# One-command setup for the real-photo evaluation on YOUR Mac (the build sandbox cannot do this). Run from the repository root:
#   bash scripts/mac_eval_setup.sh ~/oftly-eval/photos ~/oftly-eval
# It writes a log to ~/oftly-eval/setup.log (including `pip freeze`, so versions are recorded). Nothing is uploaded anywhere except the package and model downloads pip and Hugging Face perform.
set -euo pipefail
PHOTOS="${1:?photos dir}"; OUT="${2:?output dir}"; mkdir -p "$OUT"; exec > >(tee "$OUT/setup.log") 2>&1
python3 -m venv "$OUT/venv"; source "$OUT/venv/bin/activate"
pip install --upgrade pip
pip install torch open_clip_torch onnx onnxruntime numpy pillow transformers
pip freeze > "$OUT/pip-freeze.txt"
python3 scripts/export_fashion_siglip.py "$OUT/siglip"                       # the existing exporter: writes model.onnx, text.json, labels.json
ls -la "$OUT/siglip"
shasum -a 256 "$OUT/siglip/model.onnx" | tee "$OUT/siglip/model.onnx.sha256"
python3 scripts/build_pexels_manifest.py "$PHOTOS" --out evaluation/manifest.json
echo "NEXT: send evaluation/manifest.json, $OUT/setup.log and $OUT/pip-freeze.txt back (and the photos, if annotations are still pending)."
