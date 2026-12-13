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


def dhash(im):
    """64-bit difference hash: survives resizing and re-saving, so an original can be matched to the screenshot it was annotated from."""
    from PIL import Image
    px = list(im.convert("L").resize((9, 8), Image.LANCZOS).tobytes()); b = 0
    for r in range(8):
        for c in range(8):
            b = (b << 1) | (px[r * 9 + c] > px[r * 9 + c + 1])
    return f"{b:016x}"


def match_annotation(h, anns, max_dist=12):
    best = min(((bin(int(h, 16) ^ int(a["dhash"], 16)).count("1"), a) for a in anns if a.get("garments")), key=lambda t: t[0], default=None)
    return best if best and best[0] <= max_dist else None


def build(photos, prov, anns=()):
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
            with Image.open(io.BytesIO(data)) as im: size = list(im.size); h = dhash(im)
        except Exception:
            size = None; h = None
        hit = match_annotation(h, anns) if h and anns else None
        images.append({"id": e["id"], "file": f.name, "kind": "url_source", "sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data), "pixels": size,
                       "source_url": e["source_url"], "photographer": e["photographer"], "attribution": f"Photo by {e['photographer']} on Pexels",
                       "licence": "pexels", "licence_url": e["licence_url"], "licence_evidence": e["licence_evidence"],
                       "downloaded_on": datetime.datetime.fromtimestamp(f.stat().st_mtime, datetime.timezone.utc).date().isoformat(),
                       "downloaded_on_basis": "file modification time: approximate, not a recorded download date",
                       "people_visible": True, "consent_documented": False,
                       "consent_status": "NO model release documented. The Pexels licence covers use of the photo, not the consent of the person pictured. Do not publish or redistribute these photos.",
                       "dhash": h, **({"annotation_status": "machine-assisted draft (Claude, visual inspection); not independently verified", "annotation_id": hit[1]["annotation_id"], "annotation_match_distance": hit[0],
                       "garments": hit[1]["garments"], "not_visible": hit[1]["not_visible"], "multi_person": hit[1]["multi_person"]} if hit else
                       {"annotation_status": "pending", "garments": None, "not_visible": None})})
    missing = sorted(set(by_num) - {i["id"].split("-")[-1] for i in images})
    return {"_note": "Skeleton built by scripts/build_pexels_manifest.py. Annotations pending.", "images": images}, unmatched, missing


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("photos"); ap.add_argument("--out", default=str(ROOT / "evaluation" / "manifest.json")); a = ap.parse_args()
    anns = json.loads((ROOT / "evaluation" / "annotations_draft.json").read_text())["images"]
    m, un, miss = build(Path(a.photos).expanduser(), json.loads((ROOT / "evaluation" / "pexels_provenance.json").read_text()), anns)
    Path(a.out).write_text(json.dumps(m, indent=1, ensure_ascii=False))
    print(f"{sum(1 for i in m['images'] if i.get('annotation_id'))} of {len(m['images'])} photos matched to a draft annotation (by image similarity); ", end="")
    print(f"{len(m['images'])} photos matched; unmatched files: {un or 'none'}; provenance entries with no photo: {len(miss)} {miss}")


if __name__ == "__main__":
    main()
