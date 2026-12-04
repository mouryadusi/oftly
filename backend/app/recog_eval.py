"""Detection/recognition metrics. Pure functions, no models: they only compare what a provider returned with a human-labelled set.

An image's ground truth is a list of garments {category, box:[x1,y1,x2,y2] as fractions 0..1 of the image}. A prediction matches a ground-truth garment when the
category is equal AND box IoU >= iou_min; each ground-truth garment matches at most one prediction (greedy by confidence). Everything reported comes from
these counts; nothing is estimated or rounded up."""
from collections import defaultdict

from .detector_provider import iou


def match_image(gt, pred, iou_min=0.5):
    """gt: [{category, box}] ; pred: [{category, box, confidence}] -> list of (pred_index, matched:bool) plus unmatched gt categories."""
    used, res = set(), []
    for pi in sorted(range(len(pred)), key=lambda i: -pred[i]["confidence"]):
        best, bi = 0.0, None
        for gi, g in enumerate(gt):
            if gi in used or g["category"] != pred[pi]["category"]:
                continue
            v = iou(g["box"], pred[pi]["box"])
            if v >= iou_min and v > best:
                best, bi = v, gi
        if bi is not None:
            used.add(bi)
        res.append((pi, bi is not None))
    return res, [g["category"] for gi, g in enumerate(gt) if gi not in used]


def prf(tp, fp, fn):
    p = tp / (tp + fp) if tp + fp else None
    r = tp / (tp + fn) if tp + fn else None
    f = 2 * p * r / (p + r) if p and r else (0.0 if tp + fp + fn else None)      # missed everything / predicted only wrong things = F1 0, never 'undefined'
    return {"tp": tp, "fp": fp, "fn": fn, "precision": p, "recall": r, "f1": f}


def calibration(points, bins=5):
    """points: [(confidence, correct:bool)] -> expected calibration error and per-bin table. Perfect calibration = 0."""
    if not points:
        return {"ece": None, "bins": []}
    table, n, ece = [], len(points), 0.0
    for b in range(bins):
        lo, hi = b / bins, (b + 1) / bins
        sel = [(c, ok) for c, ok in points if lo <= c < hi or (b == bins - 1 and c == 1.0)]
        if not sel:
            continue
        conf, acc = sum(c for c, _ in sel) / len(sel), sum(ok for _, ok in sel) / len(sel)
        ece += len(sel) / n * abs(conf - acc)
        table.append({"range": [lo, hi], "n": len(sel), "mean_confidence": round(conf, 4), "accuracy": round(acc, 4)})
    return {"ece": round(ece, 4), "bins": table}


def evaluate(images, iou_min=0.5):
    """images: [{file, gt:[...], pred:[...]}] -> report dict with per-category and overall counts, macro/micro F1, image-level exact match and calibration."""
    cat = defaultdict(lambda: [0, 0, 0]); pts = []; exact = 0; n_gt = 0
    for im in images:
        res, missed = match_image(im["gt"], im["pred"], iou_min)
        n_gt += len(im["gt"])
        for pi, ok in res:
            c = im["pred"][pi]["category"]; cat[c][0 if ok else 1] += 1; pts.append((float(im["pred"][pi]["confidence"]), ok))
        for c in missed:
            cat[c][2] += 1
        exact += all(ok for _, ok in res) and not missed
    per = {c: {**prf(*v), "support": sum(1 for im in images for g in im["gt"] if g["category"] == c)} for c, v in sorted(cat.items())}
    tp, fp, fn = (sum(v[i] for v in cat.values()) for i in range(3))
    f1s = [v["f1"] for v in per.values() if v["f1"] is not None and v["support"] > 0]
    return {"images": len(images), "ground_truth_garments": n_gt, "iou_min": iou_min, "micro": prf(tp, fp, fn),
            "macro_f1": round(sum(f1s) / len(f1s), 4) if f1s else None, "per_category": per,
            "image_exact_match": round(exact / len(images), 4) if images else None, "calibration": calibration(pts)}
