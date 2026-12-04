#!/usr/bin/env python3
"""DEV ONLY: ask Gemini what it sees in photos from a dataset you own, to compare with your own detector. Never run on users' photos.
    GEMINI_API_KEY=... OFTLY_GEMINI_MODEL=<model> OFTLY_ALLOW_THIRD_PARTY_AI_DEV=1 python3 scripts/gemini_dev_probe.py DATASET_DIR
DATASET_DIR must contain a file NO_PERSONAL_DATA.txt in which YOU state the photos are yours / licensed and show no identifiable bystanders.
Prints advisory JSON per photo; it does not write to any wardrobe or training set. See backend/app/gemini_dev.py for the safeguards."""
import json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))
from app import gemini_dev  # noqa: E402

if len(sys.argv) != 2:
    sys.exit(__doc__)
root = Path(sys.argv[1])
if not (root / "NO_PERSONAL_DATA.txt").is_file():
    sys.exit("Refusing: add NO_PERSONAL_DATA.txt to the dataset folder first (see the docstring).")
try:
    gemini_dev.check_allowed()
except gemini_dev.GeminiDevRefused as e:
    sys.exit(str(e))
for f in sorted(root.iterdir()):
    if f.suffix.lower() in {".jpg", ".jpeg", ".png"}:
        print(f.name, json.dumps(gemini_dev.describe(f.read_bytes())))
