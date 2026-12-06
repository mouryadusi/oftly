"""Garment category decisions: a controlled taxonomy, per-category thresholds, top alternatives and an honest "please confirm".

Nothing here guesses from filenames, colours or keywords. Inputs are (a) the category the detector/segmenter proposed with its confidence,
(b) optionally the scores of a crop classifier (FashionCLIP-style, see `set_classifier`) and (c) where the garment sits in the photo.
Output per candidate: category, alternatives [{category, confidence|None, source}], needs_confirmation, confirm_reason.

Policy: a category is only used silently when it is above its own threshold, clearly ahead of its nearest confusable category, agrees with the
classifier (when one is configured) and is plausible for where it sits relative to the other garments in the same photo. Otherwise the item is kept
as a draft that the person must confirm or correct. A shirt therefore cannot silently become shorts.
"""
import os
from pathlib import Path

# category -> body zone. Unknown/custom categories are never dropped: zone "other", no geometry check.
ZONE = {"shirts": "upper", "tshirts": "upper", "tops_blouses": "upper", "jackets": "upper", "coats": "upper",
        "pants": "lower", "jeans_shorts": "lower", "skirts": "lower", "dresses": "full", "traditional": "full",
        "shoes": "feet", "sneakers": "feet", "formal_shoes": "feet", "boots": "feet", "sandals": "feet", "heels": "feet", "flats": "feet", "other_shoes": "feet"}

# Categories that are easily mistaken for each other: they need a larger margin over the runner-up.
CONFUSABLE = [{"shirts", "tshirts", "tops_blouses"}, {"jackets", "coats"}, {"pants", "jeans_shorts", "skirts"},
              {"shoes", "sneakers", "formal_shoes", "boots", "sandals", "heels", "flats", "other_shoes"}, {"bags", "accessories"}]
DEFAULT_MIN, CONFUSABLE_MIN, MARGIN = 0.50, 0.60, 0.15
THRESHOLDS = {"jeans_shorts": 0.60, "pants": 0.55, "dresses": 0.55, "skirts": 0.60}          # starting points; replace with values tuned on a labelled set
ALTERNATIVES = {"upper": ["shirts", "tshirts", "tops_blouses"], "lower": ["pants", "jeans_shorts", "skirts"],
                "full": ["dresses"], "feet": ["shoes", "sneakers", "formal_shoes", "boots"]}
MAX_ALTERNATIVES = 3
_state = {"classifier": None, "key": None, "loaded": None, "err": ""}


def zone_of(category):
    return ZONE.get(category, "other")


def threshold(category):
    base = THRESHOLDS.get(category)
    if base is not None:
        return base
    return CONFUSABLE_MIN if any(category in g for g in CONFUSABLE) else DEFAULT_MIN


def set_classifier(fn):
    """fn(rgba_image) -> {category: probability}. Tests inject one; production loads `load_classifier()`. None removes it."""
    _state["classifier"] = fn


def classifier():
    if _state["classifier"]:
        return _state["classifier"]
    key = (os.environ.get("OFTLY_CLASSIFIER_WEIGHTS", ""), os.environ.get("OFTLY_CLASSIFIER_LABELS", ""))
    if _state["key"] != key:
        _state["loaded"], _state["err"] = load_classifier(); _state["key"] = key
    return _state["loaded"]


def load_classifier():
    """Local FashionCLIP-style zero-shot binding (open_clip). Needs OFTLY_CLASSIFIER_WEIGHTS (a local file) and OFTLY_CLASSIFIER_LABELS (JSON-free: comma list of
    category ids). Never downloads. The binding is untested here (no torch); `status()` reports it as not loaded until it runs. Returns (fn|None, error)."""
    w, labels = os.environ.get("OFTLY_CLASSIFIER_WEIGHTS", ""), os.environ.get("OFTLY_CLASSIFIER_LABELS", "")
    if not w:
        return None, ""
    if not Path(w).is_file():
        return None, "OFTLY_CLASSIFIER_WEIGHTS is not a local file."
    cats = [c.strip() for c in labels.split(",") if c.strip()]
    if not cats:
        return None, "OFTLY_CLASSIFIER_LABELS is empty."
    try:
        import open_clip, torch                                                     # noqa: E401  (optional; absent in the sandbox)
    except ImportError as e:
        return None, f"A package required by the classifier is not installed ({e.name})."
    try:
        model, _, pre = open_clip.create_model_and_transforms("ViT-B-32", pretrained=w)
        tok = open_clip.get_tokenizer("ViT-B-32")
        with torch.no_grad():
            txt = model.encode_text(tok([f"a photo of {c.replace('_', ' ')}" for c in cats])); txt /= txt.norm(dim=-1, keepdim=True)

        def fn(img):
            with torch.no_grad():
                f = model.encode_image(pre(img.convert("RGB")).unsqueeze(0)); f /= f.norm(dim=-1, keepdim=True)
                p = (100 * f @ txt.T).softmax(dim=-1)[0].tolist()
            return dict(zip(cats, p))
        return fn, ""
    except Exception as e:
        return None, f"The classifier could not be loaded: {type(e).__name__}"


def _centre_y(c):
    b = c.get("box_frac")
    return (b[1] + b[3]) / 2 if b else None


def geometry_conflict(c, group):
    """A lower-body garment sitting above a top in the same photo (or the reverse) is almost certainly mislabelled. -> reason or ''."""
    cy, z = _centre_y(c), zone_of(c.get("category"))
    if cy is None or z not in ("upper", "lower"):
        return ""
    for o in group:
        if o is c or o.get("rejected") or _centre_y(o) is None:
            continue
        oz, oy = zone_of(o.get("category")), _centre_y(o)
        if z == "lower" and oz == "upper" and cy < oy - 0.05:
            return "It sits above a top in the photo, so it may be a top rather than trousers or shorts."
        if z == "upper" and oz == "lower" and cy > oy + 0.05:
            return "It sits below the trousers or shorts in the photo, so it may not be a top."
    return ""


def _alts(c, scores):
    out, seen = [], {c["category"]}
    if scores:
        for cat, p in sorted(scores.items(), key=lambda kv: -kv[1]):
            if cat not in seen and p >= 0.05 and len(out) < MAX_ALTERNATIVES:
                out.append({"category": cat, "confidence": round(float(p), 3), "source": "classifier"}); seen.add(cat)
    return out, seen


def refine(cands):
    """Mutates and returns cands (photo-level list). Adds alternatives, needs_confirmation, confirm_reason. Rejected candidates are left alone."""
    live = [c for c in cands if not c.get("rejected") and "rgba" in c]
    fn = classifier()
    for c in live:
        cat, conf = c["category"], float(c.get("confidence") or 0.0)
        reasons, scores = [], None
        if fn:
            try:
                scores = fn(c["rgba"])
            except Exception:
                scores = None
                reasons.append("The category check failed, so please confirm the category.")
        if scores:
            top, tp = max(scores.items(), key=lambda kv: kv[1])
            if top != cat:
                if tp >= threshold(top) and tp - scores.get(cat, 0.0) >= MARGIN:
                    c["category_proposed"] = cat; c["category"] = cat = top; conf = round(float(tp), 3)
                    reasons.append("The detector and the category check disagreed, so please confirm.")
                else:
                    reasons.append("The detector and the category check disagree.")
            else:
                conf = round((conf + float(tp)) / 2, 3)
            c["confidence"] = conf
        alts, seen = _alts(c, scores)
        if conf < threshold(cat):
            reasons.append("Low confidence for this category.")
        g = geometry_conflict(c, live)
        if g:
            reasons.append(g)
            for a in ALTERNATIVES.get("upper" if zone_of(cat) == "lower" else "lower" if zone_of(cat) == "upper" else "", []):
                if a not in seen and len(alts) < MAX_ALTERNATIVES:
                    alts.append({"category": a, "confidence": None, "source": "position"}); seen.add(a)
        if not alts and reasons:
            for a in ALTERNATIVES.get(zone_of(cat), []):
                if a not in seen and len(alts) < MAX_ALTERNATIVES:
                    alts.append({"category": a, "confidence": None, "source": "same_area"}); seen.add(a)
        c["alternatives"] = alts
        c["needs_confirmation"] = bool(reasons)
        c["confirm_reason"] = " ".join(dict.fromkeys(reasons))
    return cands


def status():
    fn = classifier()
    return {"classifier": "loaded" if fn else "none", "error": "" if _state["classifier"] else _state["err"],
            "note": "Without a classifier the category is the detector's proposal, checked only by confidence and position."}
