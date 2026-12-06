"""The gate between 'a model is configured' and 'OFTLY may say it recognises clothing'.

Measured results come only from a report file written by scripts/eval_detection.py (OFTLY_RECOGNITION_EVAL_REPORT points at it). The report is trusted only
when it is well-formed, was produced for the provider that is configured NOW, and is large enough. Otherwise `summary()` is None and nothing may be
described as accurate. Thresholds are deliberately conservative defaults; the owner can raise them, and lowering them is a visible decision (env)."""
import json
import os
from pathlib import Path

MIN_IMAGES, MIN_GARMENTS, MIN_PER_CATEGORY = 100, 300, 20
MIN_MACRO_F1, MAX_ECE = 0.80, 0.15


def _num(name, default):
    try:
        return float(os.environ.get(name, default))
    except ValueError:
        return float(default)


def summary(identity=None):
    path = os.environ.get("OFTLY_RECOGNITION_EVAL_REPORT", "")
    if not path or not Path(path).is_file():
        return None
    try:
        r = json.loads(Path(path).read_text(encoding="utf-8"))
        rep, meta = r["report"], r["meta"]
        n_img, n_gt = int(rep["images"]), int(rep["ground_truth_garments"])
        macro, ece = rep["macro_f1"], rep["calibration"]["ece"]
        per = rep["per_category"]
        if macro is None or ece is None or not meta.get("provider") or not meta.get("dataset_sha256"):
            return None
        if identity is not None and meta["provider"] != identity:
            return None                                              # measured a different model than the one now running
        weak = sorted(c for c, v in per.items() if v["support"] < _num("OFTLY_EVAL_MIN_PER_CATEGORY", MIN_PER_CATEGORY))
        passed = (n_img >= _num("OFTLY_EVAL_MIN_IMAGES", MIN_IMAGES) and n_gt >= _num("OFTLY_EVAL_MIN_GARMENTS", MIN_GARMENTS) and not weak
                  and macro >= _num("OFTLY_EVAL_MIN_MACRO_F1", MIN_MACRO_F1) and ece <= _num("OFTLY_EVAL_MAX_ECE", MAX_ECE))
        return {"measured": True, "claims_allowed": bool(passed), "images": n_img, "garments": n_gt, "macro_f1": macro, "ece": ece,
                "under_sampled_categories": weak, "date": meta.get("date", ""), "provider": meta["provider"]}
    except (KeyError, TypeError, ValueError, json.JSONDecodeError):
        return None
