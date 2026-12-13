#!/usr/bin/env python3
"""Builds evaluation/manifest.draft.json from a folder of photographs: stable ids, filename, SHA256, size, pixel dimensions.
  python3 scripts/build_eval_manifest.py ~/oftly-eval/photos [--sources sources.json]
`sources.json` (optional) maps filename -> {"source_url","photographer","downloaded_on"} for what a person has VERIFIED. Anything not supplied stays null: nothing is guessed.
The draft is not a usable manifest: garments (ground truth) are null and consent is undocumented until filled in, so `scripts/eval_real_photos.py validate` rejects it."""
import argparse
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def build(photos, sources=None):
    from PIL import Image
    sources = sources or {}
    out = []
    for n, f in enumerate(sorted(p for p in Path(photos).iterdir() if p.suffix.lower() in (".jpg", ".jpeg", ".png")), 1):
        data = f.read_bytes()
        with Image.open(f) as im:
            w, h = im.size
        s = sources.get(f.name, {})
        out.append({"id": f"p{n:02d}", "file": f.name, "sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data), "width": w, "height": h, "kind": "url_source",
                    "source_url": s.get("source_url"), "photographer": s.get("photographer"), "attribution": s.get("photographer"), "licence": "pexels" if s.get("source_url") else None,
                    "downloaded_on": s.get("downloaded_on"), "people_visible": True, "consent_documented": False, "garments": None, "not_visible": None,
                    "annotation_status": "PENDING: write by looking at the photograph; mark uncertain items"})
    return {"_note": "DRAFT. Ground truth, source and consent are filled in only where verified.", "images": out}


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("photos"); ap.add_argument("--sources"); a = ap.parse_args()
    m = build(a.photos, json.loads(Path(a.sources).read_text()) if a.sources else None)
    (ROOT / "evaluation" / "manifest.draft.json").write_text(json.dumps(m, indent=1)); print(f"{len(m['images'])} photographs -> evaluation/manifest.draft.json")
