#!/usr/bin/env python3
"""Measures the CONFIGURED garment detector/segmenter (or ONNX segmenter) on YOUR labelled outfit photos, using the same code path the server uses.

    OFTLY_DETECTOR=... (or OFTLY_SEGMENTER_MODEL=...) python3 scripts/eval_detection.py DATASET_DIR --out docs/reports/recognition_eval.json

DATASET_DIR/annotations.json: {"name": "...", "licence": "...", "consent": "...", "images": [{"file": "a.jpg", "garments": [{"category": "shirts", "box": [x1,y1,x2,y2]}]}]}
boxes are fractions 0..1 of the image (x1,y1 top-left). Photos must be ones you may use (your own, or licensed for evaluation) and must NOT be users' photos.
Writes the report that OFTLY_RECOGNITION_EVAL_REPORT points at; the server only makes accuracy statements when that report passes the thresholds in
backend/app/recog_claims.py. Exit 0 = passes the gate, 1 = measured but below it, 2 = could not run. Nothing is estimated: the numbers are counts over your labels."""
import argparse, datetime, hashlib, json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))
from app import detector_provider, outfit_extract, recog_claims, recog_eval, recognise  # noqa: E402


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("dataset"); ap.add_argument("--out", required=True); ap.add_argument("--iou", type=float, default=0.5)
    a = ap.parse_args(); root = Path(a.dataset)
    try:
        ann = json.loads((root / "annotations.json").read_text(encoding="utf-8"))
    except Exception as e:
        print(f"cannot read annotations.json: {e}", file=sys.stderr); return 2
    for k in ("name", "licence", "consent"):
        if not ann.get(k):
            print(f"annotations.json must state '{k}' (where the photos came from and that you may use them)", file=sys.stderr); return 2
    st = outfit_extract.status()
    if not st["available"]:
        print("no detector/segmenter is configured:", st["reason"], file=sys.stderr); return 2
    prov = detector_provider.configured()
    ident = prov.identity if prov else "onnx-segmenter:" + Path(__import__("os").environ.get("OFTLY_SEGMENTER_MODEL", "")).name
    h = hashlib.sha256(); rows = []
    for im in ann["images"]:
        data = (root / im["file"]).read_bytes(); h.update(data)
        for g in im["garments"]:
            if g["category"] not in recognise.VALID:
                print(f"unknown category {g['category']}", file=sys.stderr); return 2
        cands, _stages, err = outfit_extract.analyse(data)
        if err:
            print(f"{im['file']}: {err}", file=sys.stderr); return 2
        pred = [{"category": c["category"], "box": c["box_frac"], "confidence": c["confidence"]} for c in cands if "box_frac" in c and not c.get("rejected")]
        rows.append({"file": im["file"], "gt": im["garments"], "pred": pred})
    h.update(json.dumps(ann["images"], sort_keys=True).encode())
    rep = recog_eval.evaluate(rows, a.iou)
    out = {"meta": {"provider": ident, "dataset": ann["name"], "dataset_licence": ann["licence"], "dataset_consent": ann["consent"], "dataset_sha256": h.hexdigest(),
                    "date": datetime.date.today().isoformat()}, "report": rep}
    Path(a.out).write_text(json.dumps(out, indent=2)); print(json.dumps(rep, indent=2))
    import os
    os.environ["OFTLY_RECOGNITION_EVAL_REPORT"] = a.out
    s = recog_claims.summary(ident)
    print("\nclaims gate:", "PASS" if s and s["claims_allowed"] else "NOT PASSED (accuracy claims stay disabled)", s)
    return 0 if s and s["claims_allowed"] else 1


if __name__ == "__main__":
    sys.exit(main())
