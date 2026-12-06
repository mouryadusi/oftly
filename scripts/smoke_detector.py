#!/usr/bin/env python3
"""Run ON THE TARGET MACHINE after setting OFTLY_DETECTOR* variables: loads the detector+segmenter and prints what it finds in one photo.
This is the first time the bindings in backend/app/detector_models.py ever execute; it proves the model loads and returns boxes, not that it is accurate."""
import sys, time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))
from app import detector_provider, outfit_extract  # noqa: E402

if len(sys.argv) != 2:
    sys.exit(__doc__)
if not detector_provider.configured():
    sys.exit("not configured: " + (detector_provider.error() or "set OFTLY_DETECTOR"))
t = time.time(); cands, stages, err = outfit_extract.analyse(Path(sys.argv[1]).read_bytes())
print("error:", err or "-", f"| {time.time() - t:.1f}s")
for c in cands:
    print(c["category"], c["confidence"], c.get("box_frac"), "REJECTED: " + c["rejected"] if c.get("rejected") else "")
