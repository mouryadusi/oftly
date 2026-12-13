#!/usr/bin/env python3
"""Turns a folder of downloaded Pexels photographs into an evaluation manifest SKELETON, using only facts that can be checked:
  python3 scripts/build_pexels_manifest.py ~/oftly-eval/photos [--out evaluation/manifest.json]
Each file is matched to evaluation/pexels_provenance.json by the Pexels photo number in its filename. Recorded per photo: filename, SHA256, byte size, pixel size,
source URL, photographer (as read from the Pexels page; spot-check it), licence evidence, and the file's modification time as an APPROXIMATE download date (labelled as such).
Garment annotations are left null ("pending"): they are written afterwards from looking at each photograph and are never inferred from captions or from OFTLY's own output.
Files that match no provenance entry are listed and left out; nothing is invented for them."""
import argparse
import datetime
import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EXT = {".jpg", ".jpeg", ".png", ".webp"}


def build(photos, prov):
    by_num = {e["id"].split("-")[-1]: e for e in prov["images"]}
    images, unmatched = [], []
    for f in sorted(p for p in Path(photos).iterdir() if p.suffix.lower() in EXT):
        nums = [n for n in re.findall(r"\d{6,9}", f.stem) if n in by_num]
        if not nums:
            unmatched.append(f.name); continue
        e = by_num[nums[-1]]; data = f.read_bytes()
        try:
            from PIL import Image
            import io
            with Image.open(io.BytesIO(data)) as im: size = list(im.size)
        except Exception:
            size = None
        images.append({"id": e["id"], "file": f.name, "kind": "url_source", "sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data), "pixels": size,
                       "source_url": e["source_url"], "photographer": e["photographer"], "attribution": f"Photo by {e['photographer']} on Pexels",
                       "licence": "pexels", "licence_url": e["licence_url"], "licence_evidence": e["licence_evidence"],
                       "downloaded_on": datetime.datetime.fromtimestamp(f.stat().st_mtime, datetime.timezone.utc).date().isoformat(),
                       "downloaded_on_basis": "file modification time: approximate, not a recorded download date",
                       "people_visible": True, "consent_documented": False,
                       "consent_status": "NO model release documented. The Pexels licence covers use of the photo, not the consent of the person pictured. Do not publish or redistribute these photos.",
                       "annotation_status": "pending", "garments": None, "not_visible": None, "annotation_confidence": None})
    missing = sorted(set(by_num) - {i["id"].split("-")[-1] for i in images})
    return {"_note": "Skeleton built by scripts/build_pexels_manifest.py. Annotations pending.", "images": images}, unmatched, missing


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("photos"); ap.add_argument("--out", default=str(ROOT / "evaluation" / "manifest.json")); a = ap.parse_args()
    m, un, miss = build(Path(a.photos).expanduser(), json.loads((ROOT / "evaluation" / "pexels_provenance.json").read_text()))
    Path(a.out).write_text(json.dumps(m, indent=1, ensure_ascii=False))
    print(f"{len(m['images'])} photos matched; unmatched files: {un or 'none'}; provenance entries with no photo: {len(miss)} {miss}")


if __name__ == "__main__":
    main()
