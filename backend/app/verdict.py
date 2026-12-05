"""Stylist verdict for one outfit: wear it as it is, or the single change that would help most.

Deterministic and rule-based, built only from the person's own garments with the same scoring the engine already uses (no language model,
no invented items). For every replaceable slot we ask the engine for the best available alternative; if one beats the current piece by
CHANGE_MARGIN points the verdict is "change that slot", otherwise a strong outfit is "wear it as it is"."""
from . import engine

WEAR_AS_IS = 74.0       # score at or above this, with nothing clearly better, is worn as it is
CHANGE_MARGIN = 4.0     # a swap must beat the current piece by this many points to be worth suggesting
SWAPPABLE = ("shoes", "top", "bottom", "outer", "dress")
LABEL = {"shoes": "shoes", "top": "top", "bottom": "bottoms", "outer": "layer", "dress": "dress"}


def _actions(kind, slot=None):
    a = [{"kind": "wear", "label": "Wear as it is" if kind == "wear_as_is" else "I wore this"}, {"kind": "keep", "label": "Keep this combination"}]
    if slot:
        a.insert(1, {"kind": "change", "slot": slot, "label": f"Change the {LABEL.get(slot, slot)}"})
    return a


def for_outfit(outfit, items, ctx):
    """-> {"key", "title", "detail", "slot", "suggest": {id,name,gain}|None, "actions": [...]}. Never raises on odd input."""
    chosen = outfit.get("items") or []
    if not chosen:
        return None
    complete, missing = engine.completeness(chosen)
    if not complete:
        return {"key": "incomplete", "title": f"Add {', '.join(missing)}", "slot": None, "suggest": None,
                "detail": "This look is missing " + " and ".join(missing) + ", so it is a start rather than a finished outfit.",
                "actions": [{"kind": "keep", "label": "Keep this combination"}]}
    now = engine.score_outfit(chosen, ctx)["score"]
    ids = {i["id"] for i in chosen}
    best = None
    for piece in chosen:
        if piece.get("slot") not in SWAPPABLE:
            continue
        try:
            alts = engine.alternatives(items, ids, piece["id"], ctx, 1)
        except KeyError:
            continue
        if alts and alts[0]["score"] - now >= CHANGE_MARGIN and (best is None or alts[0]["score"] - now > best[0]):
            best = (alts[0]["score"] - now, piece, alts[0]["item"])
    if best:
        gain, piece, alt = best
        slot = piece["slot"]
        return {"key": "change_" + slot, "title": f"Change the {LABEL.get(slot, slot)}", "slot": slot,
                "suggest": {"id": alt["id"], "name": alt["name"], "gain": round(gain, 1)},
                "detail": f"{alt['name']} would suit this look better than {piece['name']}.", "actions": _actions("change", slot)}
    if now >= WEAR_AS_IS:
        return {"key": "wear_as_is", "title": "Wear it as it is", "slot": None, "suggest": None,
                "detail": "Nothing in your wardrobe improves this combination.", "actions": _actions("wear_as_is")}
    return {"key": "good", "title": "A solid option", "slot": None, "suggest": None,
            "detail": "A workable combination; no single swap from your wardrobe clearly improves it.", "actions": _actions("good")}


def attach(outfits, items, ctx):
    for o in outfits:
        try:
            o["verdict"] = for_outfit(o, items, ctx)
        except Exception:                      # a verdict is an extra; it must never break the outfit list
            o["verdict"] = None
    return outfits
