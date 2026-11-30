#!/usr/bin/env python3
"""Measures a recognition model on YOUR labelled photos before you enable it for people.

    OFTLY_RECOGNISER_MODEL=model.onnx OFTLY_RECOGNISER_LABELS=labels.json \\
        python3 scripts/eval_recognition.py PHOTOS_DIR [--min-top1 0.80] [--json out.json]

PHOTOS_DIR holds one sub-folder per OFTLY category id (shirts/, pants/, shoes/ ...) with real photos of that kind, ideally ones the model has never seen
and including the awkward cases (folded, hanging, on a bed, several items, poor light). Reports, using the same code path the server uses:
top-1 accuracy over photos the model answered, how often it abstained (below min_confidence), per-category precision/recall, and the commonest confusions.
Exit code 0 = at or above --min-top1 (default 0.80) AND abstention at most --max-abstain (default 0.40); 1 = below; 2 = could not run.
A model is "unverified" until this has been run on photos that represent your users. It makes no claim beyond the photos you give it."""
import argparse, json, sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))
from app import recognise  # noqa: E402

EXT = {".jpg", ".jpeg", ".png", ".webp"}


def evaluate(root: Path):
    rows = []
    for d in sorted(p for p in root.iterdir() if p.is_dir()):
        if d.name not in recognise.VALID:
            raise SystemExit(f"'{d.name}' is not an OFTLY category id (valid: {', '.join(sorted(recognise.VALID))})")
        for f in sorted(d.iterdir()):
            if f.suffix.lower() in EXT:
                r = recognise.classify(f.read_bytes())
                if not r["available"]:
                    raise RuntimeError(r["reason"])
                rows.append((d.name, f.name, r))
    return rows


def summarise(rows):
    total = len(rows); answered = [(t, r["suggestion"]["category"]) for t, _, r in rows if r["suggestion"]]
    correct = sum(1 for t, p in answered if t == p)
    cats = sorted({t for t, _, _ in rows} | {p for _, p in answered})
    per = {}
    for c in cats:
        tp = sum(1 for t, p in answered if t == c and p == c); fp = sum(1 for t, p in answered if t != c and p == c); fn_total = sum(1 for t, _, _ in rows if t == c)
        per[c] = {"photos": fn_total, "precision": round(tp / (tp + fp), 3) if tp + fp else None, "recall": round(tp / fn_total, 3) if fn_total else None}
    conf = Counter((t, p) for t, p in answered if t != p).most_common(8)
    return {"photos": total, "answered": len(answered), "abstained": total - len(answered), "abstain_rate": round((total - len(answered)) / total, 3) if total else None,
            "top1_of_answered": round(correct / len(answered), 3) if answered else None, "per_category": per, "top_confusions": [{"true": t, "predicted": p, "count": n} for (t, p), n in conf]}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0]); ap.add_argument("photos"); ap.add_argument("--min-top1", type=float, default=.80)
    ap.add_argument("--max-abstain", type=float, default=.40); ap.add_argument("--json")
    a = ap.parse_args(argv)
    root = Path(a.photos)
    if not root.is_dir():
        print(f"{root} is not a folder", file=sys.stderr); return 2
    try:
        rows = evaluate(root)
    except RuntimeError as e:
        print(f"Cannot run: {e}", file=sys.stderr); return 2
    if len(rows) < 20:
        print(f"Only {len(rows)} photos: too few for a meaningful measurement (use at least 20 per category you care about).", file=sys.stderr)
    s = summarise(rows)
    if a.json: Path(a.json).write_text(json.dumps(s, indent=2))
    print(json.dumps(s, indent=2))
    ok = s["top1_of_answered"] is not None and s["top1_of_answered"] >= a.min_top1 and s["abstain_rate"] <= a.max_abstain
    print("RESULT:", "meets the thresholds you set" if ok else "BELOW the thresholds: do not enable for people")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
