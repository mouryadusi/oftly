#!/usr/bin/env python3
"""Measure colour naming on YOUR labelled photos. There is no dataset in the repository and none was measured: this is how you measure it.
Folder layout:  DIR/labels.csv with header  file,colour   (colour = one of the names in app/colour.py PALETTE; optional 3rd column 'mask' = a PNG whose alpha is the garment)
Usage: python3 scripts/eval_colour.py DIR
Reports accuracy over confident answers, coverage (share answered without 'uncertain'), the accuracy of the top-2 suggestion, and a confusion list."""
import csv, sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))
from PIL import Image  # noqa: E402
from app import colour  # noqa: E402


def main(d):
    d = Path(d)
    rows = list(csv.DictReader((d / "labels.csv").open()))
    n = ok = conf = conf_ok = top2 = 0
    wrong = Counter()
    for r in rows:
        img = Image.open(d / r["file"])
        mask = Image.open(d / r["mask"]).getchannel("A") if r.get("mask") else None
        res = colour.analyse(img, mask)
        n += 1
        hit = res["name"] == r["colour"]
        ok += hit
        top2 += hit or any(a["name"] == r["colour"] for a in res["alternatives"][:1])
        if not res["uncertain"]:
            conf += 1; conf_ok += hit
        if not hit:
            wrong[(r["colour"], res["name"])] += 1
    print(f"images: {n}")
    print(f"accuracy (all answers): {ok / n:.1%}")
    print(f"coverage (answered without 'uncertain'): {conf / n:.1%}")
    print(f"accuracy when confident: {conf_ok / conf:.1%}" if conf else "accuracy when confident: n/a")
    print(f"correct name in top 2: {top2 / n:.1%}")
    for (truth, got), c in wrong.most_common(10):
        print(f"  {truth} -> {got}: {c}")


if __name__ == "__main__":
    main(sys.argv[1]) if len(sys.argv) == 2 else sys.exit(__doc__)
