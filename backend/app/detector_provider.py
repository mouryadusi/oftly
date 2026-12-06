"""Self-hosted, prompt-driven garment detection + segmentation (the zero-licence-fee route).

Two stages, both running on THIS server, never on the phone and never at a third party:
  1. an open-vocabulary DETECTOR turns text prompts ("a shirt", "trousers" ...) into boxes with scores   (e.g. Grounding DINO)
  2. a promptable SEGMENTER turns each box into a pixel mask                                             (e.g. SAM 2)
This module is the model-independent part: prompt -> OFTLY category mapping, score thresholds, non-maximum suppression, one-item-per-region
resolution and conversion to the masks the extractor already cuts out. The concrete model bindings live in `detector_models.py`
and are only imported when OFTLY_DETECTOR is set. NOTHING here is a trained model; with none configured `configured()` is None.

Config (env): OFTLY_DETECTOR = "grounding_dino_sam2" (see detector_models.py) ; OFTLY_DETECTOR_LABELS = JSON file:
  {"prompts": {"shirt": {"category": "shirts", "name": "Shirt"}, ...}, "score_threshold": 0.35, "nms_iou": 0.5, "max_items": 10}"""
import json
import os
from pathlib import Path

from . import recognise

DEFAULTS = {"score_threshold": 0.35, "nms_iou": 0.5, "cross_iou": 0.8, "max_items": 10, "min_area_frac": 0.004}


def iou(a, b):
    ix = max(0.0, min(a[2], b[2]) - max(a[0], b[0])); iy = max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
    inter = ix * iy
    union = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / union if union > 0 else 0.0


def load_config(path):
    cfg = json.loads(Path(path).read_text(encoding="utf-8"))
    prompts = cfg.get("prompts") or {}
    if not prompts:
        raise LookupError("The detector labels file needs a non-empty 'prompts' map.")
    for p, v in prompts.items():
        if not v.get("category") or not v.get("name"):
            raise LookupError(f"Prompt '{p}' needs a category and a name.")
        if v["category"] not in recognise.VALID:
            raise LookupError(f"Prompt '{p}' maps to unknown category '{v['category']}'.")
    return {**DEFAULTS, **{k: v for k, v in cfg.items() if k != "prompts"}, "prompts": prompts}


def resolve(detections, cfg):
    """detections: [{prompt, score, box:(x1,y1,x2,y2) in pixels}] -> the items to keep.
    Order of rules: drop below the score threshold; within a prompt suppress overlapping boxes (NMS); across prompts, when two boxes are nearly the same
    region (IoU >= cross_iou) keep only the more confident one (a region is one garment, not a 'shirt' AND a 'blouse'); cap at max_items."""
    keep = [d for d in detections if d["prompt"] in cfg["prompts"] and d["score"] >= cfg["score_threshold"]]
    keep.sort(key=lambda d: -d["score"])
    out = []
    for d in keep:
        if any(o["prompt"] == d["prompt"] and iou(o["box"], d["box"]) >= cfg["nms_iou"] for o in out):
            continue
        if any(iou(o["box"], d["box"]) >= cfg["cross_iou"] for o in out):
            continue
        out.append(d)
    return out[: int(cfg["max_items"])]


class Provider:
    """detector.detect(pil_image, prompts:list[str]) -> [{prompt, score, box}] ; segmenter.mask(pil_image, box) -> numpy bool array (H, W)."""
    def __init__(self, detector, segmenter, cfg, identity=""):
        self.detector, self.segmenter, self.cfg, self.identity = detector, segmenter, cfg, identity

    def find(self, img):
        """-> [(candidate, mask)] in the shape outfit_extract.analyse() builds from its own segmenter. Masks are full-image-size bool arrays."""
        import numpy as np
        W, H = img.size
        dets = resolve(self.detector.detect(img, list(self.cfg["prompts"])), self.cfg)
        found = []
        for d in dets:
            v = self.cfg["prompts"][d["prompt"]]
            cand = {"key": d["prompt"], "name": v["name"], "category": v["category"], "confidence": round(float(d["score"]), 3), "uncertain": [], "rejected": "",
                    "box_frac": [round(d["box"][0] / W, 4), round(d["box"][1] / H, 4), round(d["box"][2] / W, 4), round(d["box"][3] / H, 4)]}
            m = np.asarray(self.segmenter.mask(img, d["box"]), dtype=bool)
            if m.shape != (H, W):
                cand["rejected"] = "The segmenter returned a mask of the wrong size."; found.append((cand, None)); continue
            frac = float(m.mean())
            if frac < self.cfg["min_area_frac"]:
                cand["rejected"] = "Seen in the photo but too small to extract cleanly."; found.append((cand, None)); continue
            found.append((cand, m))
        return found


_cache = {"key": None, "prov": None, "err": ""}


def configured():
    """The configured Provider, or None. Errors are kept for status(); they never fall back to invented results."""
    kind, labels = os.environ.get("OFTLY_DETECTOR", ""), os.environ.get("OFTLY_DETECTOR_LABELS", "")
    key = (kind, labels)
    if _cache["key"] == key:
        return _cache["prov"]
    prov, err = None, ""
    if kind:
        try:
            if not labels or not Path(labels).is_file():
                raise LookupError("OFTLY_DETECTOR is set but OFTLY_DETECTOR_LABELS is missing or not a file.")
            cfg = load_config(labels)
            from . import detector_models
            det, seg, ident = detector_models.build(kind)
            prov = Provider(det, seg, cfg, ident)
        except ImportError as e:
            err = f"A package required by the detector is not installed ({e.name})."
        except (LookupError, ValueError, OSError) as e:
            err = str(e)
        except Exception as e:
            err = f"The detector could not be loaded: {type(e).__name__}"
    _cache.update(key=key, prov=prov, err=err)
    return prov


def error():
    configured()
    return _cache["err"]


def reset_cache():
    _cache.update(key=None, prov=None, err="")
