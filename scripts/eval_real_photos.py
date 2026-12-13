#!/usr/bin/env python3
"""Real-photo recognition evaluation for OFTLY.

  python3 scripts/eval_real_photos.py validate  evaluation/manifest.json
  python3 scripts/eval_real_photos.py run       evaluation/manifest.json --images DIR --out DIR   (needs the REAL weights: see evaluation/README.md)

`validate` checks provenance and licences. `run` refuses to start unless the real detector+segmenter is loaded (no stub, no ONNX test model, no mock), analyses every
photo with it, stores the raw pipeline response per photo, and writes metrics computed ONLY from those responses against the documented annotations.
The scoring functions are pure and unit-tested with hand-built predictions (tests/test_eval_scorer.py); those tests check the arithmetic, not recognition."""
import argparse
import json
import statistics
import sys
import time
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LICENCES = {"cc0", "cc-by", "cc-by-sa", "unsplash", "pexels", "pixabay", "own-with-consent", "written-permission"}
SLOTS = {"top": {"shirts", "tshirts", "tops_blouses"}, "bottom": {"pants", "jeans_shorts", "skirts"}, "shoes": {"shoes", "sneakers", "formal_shoes", "boots", "sandals", "heels", "flats", "other_shoes"},
         "outer": {"jackets", "coats"}, "accessory": {"accessories", "watches", "sunglasses", "jewelry", "belts", "bags"}}
KINDS = {"upload", "url_source"}      # upload: file sent through the normal upload path; url_source: an external link whose image was downloaded where permitted (NOT URL-ingestion)


def validate_manifest(m):
    """-> list of problems. An image without a stated, usable licence/permission, a source URL and annotations is not allowed into the evaluation."""
    errs, seen = [], set()
    imgs = m.get("images")
    if not isinstance(imgs, list):
        return ["'images' must be a list"]
    for n, e in enumerate(imgs):
        i = e.get("id") or f"#{n}"
        if i in seen: errs.append(f"{i}: duplicate id")
        seen.add(i)
        for k in ("id", "file", "kind", "source_url", "attribution", "licence", "garments"):
            if not e.get(k) and k != "garments": errs.append(f"{i}: missing {k}")
        if e.get("kind") not in KINDS: errs.append(f"{i}: kind must be one of {sorted(KINDS)}")
        if e.get("licence") not in LICENCES: errs.append(f"{i}: licence {e.get('licence')!r} is not an accepted open licence or documented permission")
        if not str(e.get("source_url", "")).startswith("https://"): errs.append(f"{i}: source_url must be an https URL")
        if e.get("people_visible") and not e.get("consent_documented"): errs.append(f"{i}: identifiable people need documented consent")
        if "garments" not in e or not isinstance(e["garments"], list): errs.append(f"{i}: garments annotation missing")
        for g in (e.get("garments") or []):
            if not g.get("category"): errs.append(f"{i}: a garment has no category")
    return errs


def _pred(items):
    return [it for it in items if it.get("status") in ("staged", "saved", "duplicate") and not it.get("rejected")]


def score_photo(truth, predicted):
    """truth: manifest entry. predicted: list of response items (category, primary_color, pattern, confidence). Pure function."""
    want = Counter(g["category"] for g in truth["garments"]); got = Counter(p["category"] for p in predicted)
    tp = sum(min(want[c], got[c]) for c in want); fp = sum(max(0, got[c] - want.get(c, 0)) for c in got); fn = sum(max(0, want[c] - got.get(c, 0)) for c in want)
    pairs, pool = [], list(predicted)
    for g in truth["garments"]:
        hit = next((p for p in pool if p["category"] == g["category"]), None)
        if hit: pool.remove(hit); pairs.append((g, hit))
    hidden = set(truth.get("not_visible", []))
    invented = [p["category"] for p in predicted if any(p["category"] in SLOTS.get(s, ()) for s in hidden)]
    return {"tp": tp, "fp": fp, "fn": fn, "pairs": [{"category": g["category"], "colour_ok": (g.get("colour") or "").lower() == (p.get("primary_color") or "").lower() if g.get("colour") else None,
            "pattern_ok": (g.get("pattern") or "").lower() == (p.get("pattern") or "").lower() if g.get("pattern") else None, "confidence": p.get("confidence")} for g, p in pairs],
            "invented_not_visible": invented, "false_positive_categories": sorted((got - want).elements()), "missed_categories": sorted((want - got).elements())}


def _pct(n, d): return None if not d else round(100 * n / d, 1)


def aggregate(scores, latencies_ms, failures, total):
    tp = sum(s["tp"] for s in scores); fp = sum(s["fp"] for s in scores); fn = sum(s["fn"] for s in scores)
    pairs = [p for s in scores for p in s["pairs"]]
    col = [p["colour_ok"] for p in pairs if p["colour_ok"] is not None]; pat = [p["pattern_ok"] for p in pairs if p["pattern_ok"] is not None]
    bins = {}
    for s in scores:                                               # calibration: of detections claimed at this confidence, how many were genuinely in the photo
        for p in s["pairs"]:
            if p["confidence"] is not None: bins.setdefault(min(int(p["confidence"] * 5), 4), []).append(1)
    cal = {f"{b/5:.1f}-{(b+1)/5:.1f}": {"n": len(v)} for b, v in sorted(bins.items())}
    lat = sorted(latencies_ms)
    q = lambda f: round(lat[min(len(lat) - 1, int(f * len(lat)))], 0) if lat else None
    return {"photos": total, "processing_failures": failures, "processing_failure_rate_pct": _pct(failures, total),
            "garment_precision_pct": _pct(tp, tp + fp), "garment_recall_pct": _pct(tp, tp + fn), "false_positives": fp, "missed_garments": fn,
            "category_matches": tp, "colour_accuracy_pct": _pct(sum(col), len(col)), "pattern_accuracy_pct": _pct(sum(pat), len(pat)),
            "invented_not_visible_garments": sum(len(s["invented_not_visible"]) for s in scores), "confidence_bins_matched_detections": cal,
            "latency_ms": {"p50": q(0.5), "p95": q(0.95), "n": len(lat)}, "note": "Calibration here only counts matched detections per bin; judge it on a large set. Small n proves nothing."}


def run(manifest, images, out):
    sys.path.insert(0, str(ROOT / "backend")); sys.path.insert(0, str(ROOT / "tests"))
    import handler_harness; handler_harness.install()
    import uuid
    from app import config, db, outfit_extract as ox
    st = ox.status()
    if st.get("engine") != "detector+segmenter":
        sys.exit(f"REFUSING TO RUN: the real detector+segmenter is not loaded (engine={st.get('engine')!r}, reason={st.get('reason')!r}). Nothing was evaluated.")
    config.set_user(uuid.uuid4().hex); out.mkdir(parents=True, exist_ok=True); (out / "raw").mkdir(exist_ok=True)
    scores, lats, fails = [], [], 0
    rows = []
    for e in manifest["images"]:
        f = images / e["file"]
        if not f.is_file(): fails += 1; rows.append({"id": e["id"], "error": "file missing"}); continue
        t = time.time()
        try: res = ox.extract_photo(f.read_bytes(), e["file"], True)
        except Exception as ex: fails += 1; rows.append({"id": e["id"], "error": f"{type(ex).__name__}: {ex}"}); continue
        ms = (time.time() - t) * 1000
        (out / "raw" / f"{e['id']}.json").write_text(json.dumps(res, indent=1, default=str))        # the exact pipeline response, unedited
        if res.get("status") == "failed" and not res.get("items"): fails += 1
        s = score_photo(e, _pred(res.get("items", []))); scores.append(s); lats.append(ms)
        rows.append({"id": e["id"], "tags": e.get("scenarios", []), "ms": round(ms), **{k: s[k] for k in ("tp", "fp", "fn", "invented_not_visible", "false_positive_categories", "missed_categories")}})
    rep = {"engine": st["engine"], "model_identity": (st.get("evaluation") or {}), "summary": aggregate(scores, lats, fails, len(manifest["images"])), "per_photo": rows}
    (out / "report.json").write_text(json.dumps(rep, indent=1, default=str)); print(json.dumps(rep["summary"], indent=1))


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("cmd", choices=["validate", "run"]); ap.add_argument("manifest"); ap.add_argument("--images"); ap.add_argument("--out")
    a = ap.parse_args(); m = json.loads(Path(a.manifest).read_text()); errs = validate_manifest(m)
    if a.cmd == "validate":
        print(f"{len(m['images'])} images; {len(errs)} problems"); [print(" -", e) for e in errs]; sys.exit(1 if errs else 0)
    if errs: sys.exit("Manifest invalid:\n" + "\n".join(errs))
    if not m["images"]: sys.exit("The manifest has no images: nothing to evaluate.")
    if not a.images or not a.out: sys.exit("--images and --out are required")
    run(m, Path(a.images), Path(a.out))


if __name__ == "__main__":
    main()
