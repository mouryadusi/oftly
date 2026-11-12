"""Wardrobe gap analysis and duplicate detection. Pure functions over the item dicts from service.load_items; no database, no network.

Everything reported is a fact about the owned garments with its evidence, or a plainly worded observation. There is no taste
judgement, no 'you should buy X' and nothing estimated. Retired pieces are ignored; pieces in the laundry still count as owned."""
import re
from urllib.parse import urlparse

from . import engine

NEUTRAL = engine.NEUTRAL


def _owned(items):
    return [i for i in items if i.get("status") != "retired"]


def _norm(s):
    return re.sub(r"[^a-z0-9]+", " ", (s or "").lower()).strip()


def _url_key(u):
    try:
        p = urlparse((u or "").strip())
    except ValueError:
        return ""
    return f"{(p.hostname or '').lower().removeprefix('www.')}{p.path.rstrip('/').lower()}" if p.hostname and p.path.strip("/") else ""


def duplicates(items):
    """Groups of pieces that look like the same garment, strongest evidence first: same product link; same name, category and colour;
    same brand, category, colour and pattern with a similar name. Each group says why. Possible duplicates only: the person decides."""
    live, groups, used = _owned(items), [], set()

    def add(ids, reason, strength):
        ids = sorted(i for i in ids if i not in used)
        if len(ids) > 1:
            used.update(ids)
            groups.append({"item_ids": ids, "reason": reason, "strength": strength})

    by = {}
    for i in live:
        k = _url_key(i.get("product_url"))
        if k:
            by.setdefault(k, []).append(i["id"])
    for ids in by.values():
        add(ids, "the same product link", "strong")
    by = {}
    for i in live:
        if i.get("name") and i.get("primary_color"):
            by.setdefault((i["category"], _norm(i["name"]), i["primary_color"]), []).append(i["id"])
    for ids in by.values():
        add(ids, "the same name, category and colour", "strong")
    by = {}
    for i in live:
        if i.get("brand") and i.get("primary_color"):
            by.setdefault((i["category"], _norm(i["brand"]), i["primary_color"], i.get("pattern") or ""), []).append(i)
    for rows in by.values():
        for a in range(len(rows)):
            near = [rows[a]["id"]] + [r["id"] for r in rows[a + 1:] if set(_norm(rows[a]["name"]).split()) & set(_norm(r["name"]).split()) - {"the", "a", "of", "and"}]
            add(near, "the same brand, category, colour and pattern, with similar names", "possible")
    names = {i["id"]: i["name"] for i in live}
    for g in groups:
        g["names"] = [names[i] for i in g["item_ids"]]
    return groups


def duplicates_of(fields, items):
    """Owned pieces that an about-to-be-added product (import result fields) may duplicate. Product link match is strong; name+category+colour likewise."""
    out, key, name = [], _url_key(fields.get("product_url")), _norm(fields.get("name"))
    for i in _owned(items):
        if key and _url_key(i.get("product_url")) == key:
            out.append({"id": i["id"], "name": i["name"], "reason": "the same product link"})
        elif name and fields.get("category") and fields.get("primary_color") and (i["category"], _norm(i["name"]), i.get("primary_color")) == (fields["category"], name, fields["primary_color"]):
            out.append({"id": i["id"], "name": i["name"], "reason": "the same name, category and colour"})
    return out[:5]


def gaps(items):
    """Observations about what limits outfit-making, each with the evidence it rests on. Empty list = nothing notable."""
    live = _owned(items)
    by = {}
    for i in live:
        by.setdefault(i["slot"], []).append(i)
    n = {s: len(by.get(s, [])) for s in ("top", "bottom", "dress", "shoes", "bag", "accessory")}
    out = []

    def add(code, severity, message, evidence):
        out.append({"code": code, "severity": severity, "message": message, "evidence": evidence})

    if not live:
        return out
    if not n["shoes"]:
        add("no_shoes", "blocking", "You have no shoes in your wardrobe, so OFTLY cannot complete an outfit.", {"shoes": 0})
    if not n["dress"] and not (n["top"] and n["bottom"]):
        miss = [w for w, k in (("a top", "top"), ("a bottom", "bottom")) if not n[k]]
        add("no_base", "blocking", f"You have no {' and '.join(miss)} (and no dress), so OFTLY cannot complete an outfit.", {"tops": n["top"], "bottoms": n["bottom"], "dresses": n["dress"]})
    combos = n["top"] * n["bottom"] * n["shoes"] + n["dress"] * n["shoes"]
    if not any(g["severity"] == "blocking" for g in out) and combos < 6:
        add("few_combinations", "note", f"Only {combos} outfit combination{'s' if combos != 1 else ''} are possible with what you own, so suggestions will repeat quickly.", {"combinations": combos})
    coloured = lambda lst: [i for i in lst if i.get("primary_color")]
    for slot, label in (("bottom", "bottoms"), ("shoes", "shoes")):
        c = coloured(by.get(slot, []))
        if len(c) >= 2 and not any(i["primary_color"] in NEUTRAL for i in c):
            add(f"no_neutral_{slot}", "note", f"None of your {label} are a neutral colour, which makes pairing harder.", {"count": len(c), "colours": sorted({i["primary_color"] for i in c})})
    colours = {i["primary_color"] for i in coloured(live)}
    if len(coloured(live)) >= 6 and len(colours) == 1:
        add("single_colour", "note", f"Every piece with a colour recorded is {next(iter(colours))}.", {"colour": next(iter(colours)), "count": len(coloured(live))})
    uncoloured = len([i for i in live if not i.get("primary_color")])
    if uncoloured:
        add("missing_colour", "note", f"{uncoloured} piece{'s have' if uncoloured != 1 else ' has'} no colour recorded, so colour matching cannot use {'them' if uncoloured != 1 else 'it'}.", {"count": uncoloured})
    if live and not any((i.get("formality") or 3) >= 4 for i in live):
        add("nothing_formal", "info", "You have no pieces rated 4 or 5 for formality. This only matters if you dress up.", {"max_formality": max((i.get("formality") or 3) for i in live)})
    tagged = [i for i in live if i.get("seasons")]
    if len(tagged) >= 5:
        for s, label in (("winter", "cold weather"), ("summer", "hot weather")):
            if not any(s in i["seasons"] for i in tagged):
                add(f"no_{s}", "info", f"None of your tagged pieces are marked for {label}.", {"tagged": len(tagged)})
    return out


def unlock(items):
    """Which ONE extra garment would add the most outfit combinations, counted arithmetically from the garments owned
    (complete outfit = (top x bottom or dress) x shoes). Returns None when nothing can be counted. It counts combinations, not whether they are good."""
    live = _owned(items)
    n = {s: sum(1 for i in live if i["slot"] == s and i.get("status", "available") == "available") for s in ("top", "bottom", "dress", "shoes")}
    base = n["top"] * n["bottom"] + n["dress"]
    now = base * n["shoes"]
    options = [("shoes", "a pair of shoes", base), ("top", "a top", n["bottom"] * n["shoes"]), ("bottom", "a bottom", n["top"] * n["shoes"]), ("dress", "a dress", n["shoes"])]
    slot, label, gain = max(options, key=lambda o: o[2])
    if gain <= 0:
        return None
    return {"slot": slot, "label": label, "gain": gain, "now": now, "basis": f"{n['top']} tops × {n['bottom']} bottoms + {n['dress']} dresses, with {n['shoes']} pair(s) of shoes"}
