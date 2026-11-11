"""Today's editorial modules, computed only from the person's own available garments (nothing is invented).

versatile        pieces that pair well with the most other pieces they own
colours_to_try   wearable colours they do not own yet that pair well with colours they do (shown as an idea, not as stock)
one_piece_ways   up to three different outfits around the most versatile top, from the same engine as Style Me
week_edit        up to five distinct outfits for the days ahead"""
from . import engine, stylist, styling

TRY = ["navy", "olive", "burgundy", "tan", "cream", "denim", "green", "teal", "mustard", "pink", "light blue", "brown"]
CORE = ("top", "bottom", "dress", "shoes")


def _partners(item, avail):
    n = 0
    for o in avail:
        if o["id"] != item["id"] and o["slot"] in CORE and o["slot"] != item["slot"] and styling._pair_score(item, o) >= 0.72:
            n += 1
    return n


def editorial(items, ctx):
    avail = [i for i in items if i.get("status") == "available"]
    out = {"versatile": [], "colours_to_try": [], "one_piece_ways": None, "week_edit": []}
    core = [i for i in avail if i["slot"] in CORE]
    ranked = sorted(((_partners(i, avail), i) for i in core), key=lambda t: (-t[0], t[1]["id"]))
    for n, i in ranked[:4]:
        if n:
            out["versatile"].append({"id": i["id"], "name": i["name"], "image_url": i.get("image_url"), "category": i.get("category_label") or i["category"], "pairs_with": n,
                                     "note": f"Pairs well with {n} other piece{'s' if n != 1 else ''} you own."})
    owned = {engine.norm(i.get("primary_color")) for i in avail if i.get("primary_color")}
    base = [i for i in core if i.get("primary_color")]
    if base:
        scored = []
        for col in TRY:
            if col in owned:
                continue
            hits = [i for i in base if engine.color_pair(col, i["primary_color"]) >= 0.8 and engine.norm(i["primary_color"]) != col]
            if len(hits) >= 2:
                scored.append((len(hits), col, hits))
        for n, col, hits in sorted(scored, key=lambda t: (-t[0], t[1]))[:3]:
            out["colours_to_try"].append({"colour": col, "note": f"You do not own {col} yet. It would sit well with your {', '.join(h['name'] for h in hits[:2])}.", "matches": n})
    tops = [i for n, i in ranked if i["slot"] == "top" and n]
    if tops:
        s = styling.style_item(tops[0], items, ctx)
        if len(s["ways"]) >= 2:
            out["one_piece_ways"] = {"item": {"id": tops[0]["id"], "name": tops[0]["name"], "image_url": tops[0].get("image_url")}, "ways": s["ways"]}
    wk, _ = engine.generate(items, ctx, 5, 7)
    out["week_edit"] = [{"item_ids": o["item_ids"], "items": o["items"], "signature": o["signature"]} for o in wk]
    return out
