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


def confusion(pairs, labels=None):
    """pairs: [(true_category, predicted_category|None)] -> {labels, matrix[true][pred], per_category{accuracy,support}, accuracy, top_confusions}.
    None = missed (no prediction). Shows exactly which categories are mistaken for which (e.g. shirts -> jeans_shorts)."""
    labs = sorted(set(labels or []) | {t for t, _ in pairs} | {p for _, p in pairs if p})
    m = {t: {p: 0 for p in labs + ["(missed)"]} for t in labs}
    for t, p in pairs:
        m[t][p or "(missed)"] += 1
    per = {}
    for t in labs:
        n = sum(m[t].values())
        per[t] = {"support": n, "accuracy": round(m[t][t] / n, 4) if n else None}
    tot = len(pairs)
    top = sorted(((t, p, v) for t, row in m.items() for p, v in row.items() if p != t and v), key=lambda x: -x[2])[:5]
    return {"labels": labs, "matrix": m, "per_category": per, "accuracy": round(sum(m[t][t] for t in labs) / tot, 4) if tot else None,
            "top_confusions": [{"true": t, "predicted": p, "count": v} for t, p, v in top]}
