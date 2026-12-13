"""Reads the WHOLE outfit in one photograph, from the garments recognition found in it. Deterministic and rule-based, reusing the engine's colour,
formality and completeness rules and the stylist's palette wording. It states only what the detected pieces support:
a piece that is not in the photo (or was not detected) is reported as "not visible", never as "missing from your wardrobe", and nothing is invented
(no brand, no material, no occasion the person did not choose). Returns None when fewer than two garments were detected."""
from . import engine, stylist

SLOT = {"shirts": "top", "tshirts": "top", "tops_blouses": "top", "pants": "bottom", "jeans_shorts": "bottom", "skirts": "bottom", "dresses": "dress",
        "traditional": "dress", "jackets": "outer", "coats": "outer", "other_clothing": "other", "shoes": "shoes", "sneakers": "shoes", "formal_shoes": "shoes",
        "boots": "shoes", "sandals": "shoes", "heels": "shoes", "flats": "shoes", "other_shoes": "shoes", "bags": "bag", "accessories": "accessory",
        "watches": "accessory", "sunglasses": "accessory", "jewelry": "accessory", "belts": "accessory"}
# Rules of thumb on the engine's 1 (very casual) .. 5 (formal) scale; a category says little about one garment, so the read treats them as estimates.
FORMALITY = {"tshirts": 2, "shirts": 3, "tops_blouses": 3, "pants": 3, "jeans_shorts": 2, "skirts": 3, "dresses": 3, "traditional": 4, "jackets": 4, "coats": 4,
             "sneakers": 2, "sandals": 2, "flats": 3, "boots": 3, "heels": 4, "formal_shoes": 5, "shoes": 3, "other_shoes": 3, "bags": 3, "accessories": 3,
             "watches": 3, "sunglasses": 2, "jewelry": 3, "belts": 3, "other_clothing": 3}
# Warmth of a garment TYPE on a -2 (hot weather) .. +3 (cold weather) scale. Fabric weight is not visible in a photo, so this is an estimate from types only.
WARMTH = {"coats": 3, "jackets": 2, "boots": 2, "jeans_shorts": 0, "pants": 1, "shirts": 0, "tshirts": -1, "sandals": -2, "sneakers": 0, "skirts": 0, "dresses": 0, "tops_blouses": 0}


def _weather(pcs):
    vals = [WARMTH[p["category"]] for p in pcs if p["category"] in WARMTH]
    if "jeans_shorts" in {p["category"] for p in pcs} and any(p["name"].lower().find("short") >= 0 for p in pcs if p["category"] == "jeans_shorts"):
        vals.append(-2)
    if len(vals) < 2:
        return None
    m = sum(vals) / len(vals)
    label = "cold or cool weather" if m >= 1.6 else "cool to mild weather" if m >= 0.6 else "mild to warm weather" if m >= -0.4 else "warm or hot weather"
    return {"label": label, "basis": "Estimated from the garment types only; fabric weight and lining cannot be seen in a photo."}


def _occasion(f):
    return ("everyday and relaxed settings" if f < 2.4 else "smart-casual settings such as work-casual days or an evening out" if f < 3.6 else "dressier settings such as formal work or an event")


LABEL = {"shoes": "shoes", "top": "top", "bottom": "bottoms", "dress": "dress", "outer": "layer"}
CLOTHES = {"top", "bottom", "dress", "outer", "other"}


def read(cands):
    """cands: recognition candidates ({category, name, primary_color|colour, pattern, confidence, uncertain, rejected?}). -> dict or None."""
    pcs = []
    for n, c in enumerate(cands or []):
        cat = c.get("category")
        if c.get("rejected") or cat not in SLOT:
            continue
        pcs.append({"id": n + 1, "slot": SLOT[cat], "category": cat, "name": c.get("name") or cat, "primary_color": c.get("primary_color") or c.get("colour") or "",
                    "pattern": c.get("pattern") or "", "formality": FORMALITY.get(cat, 3), "status": "available", "confidence": c.get("confidence"),
                    "uncertain": list(c.get("uncertain") or [])})
    if len(pcs) < 2:
        return None
    slots = {p["slot"] for p in pcs}
    has_core = "dress" in slots or ("top" in slots and "bottom" in slots)
    layers = [p for p in pcs if p["slot"] in ("top", "dress", "outer")]
    f = sum(p["formality"] for p in pcs) / len(pcs)
    kind, cols, acc = stylist.palette(pcs)
    notes, mismatches = [], []
    for p in pcs:
        if abs(p["formality"] - f) >= 1.6 and len(pcs) >= 3:
            mismatches.append({"piece": p["name"], "detail": f"{p['name']} is {'more casual' if p['formality'] < f else 'dressier'} than the rest of the outfit."})
    not_visible = []
    if has_core and "shoes" not in slots:
        not_visible.append("shoes")
    if not has_core:
        not_visible += [LABEL[s] for s in ("top", "bottom") if s not in slots] if "dress" not in slots else []
    scored = engine.score_outfit(pcs, {}) if has_core else None
    if not has_core:
        notes.append("Not enough of a complete outfit was detected to score it.")
    if not_visible:
        notes.append("Not visible in the photo: " + ", ".join(not_visible) + ". They are not judged.")
    unsure = [p["name"] for p in pcs if p["uncertain"]]
    if unsure:
        notes.append("Less certain: " + ", ".join(unsure[:3]) + ". Check these before saving.")
    layering = ("layered: " + " over ".join(p["name"] for p in sorted(layers, key=lambda x: x["slot"] != "outer"))) if "outer" in slots and len(layers) >= 2 else "single layer"
    lo = min((p["confidence"] for p in pcs if p["confidence"] is not None), default=None)
    return {"pieces": [{"name": p["name"], "category": p["category"], "slot": p["slot"], "colour": p["primary_color"], "pattern": p["pattern"], "confidence": p["confidence"]} for p in pcs],
            "complete": has_core and "shoes" in slots, "not_visible": not_visible, "layering": layering,
            "formality": {"value": round(f, 1), "label": stylist._fl(f)}, "palette": {"kind": kind, "colours": cols, "story": stylist.colour_story(kind, cols, acc)},
            "weather": _weather(pcs), "occasion": {"label": _occasion(f), "basis": "Inferred from how formal the detected pieces are. It is a suggestion, not something you chose."},
            "mismatches": mismatches, "score": scored["score"] if scored else None, "reasons": scored["reasons"] if scored else [],
            "weakest_confidence": lo, "notes": notes,
            "basis": f"Read from the {len(pcs)} garments detected in this photo. Brand, material and anything not visible are not assessed."}
