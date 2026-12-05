"""Rule-based stylist request: turns a sentence such as "style my beige blazer for work" into a real outfit from the person's own wardrobe.

It is NOT a language model. It reads three kinds of cue and reports exactly what it understood:
  occasion  (work, date, wedding, travel, party, college, casual, formal ...)
  direction (more casual / more elegant / smart casual)
  an item they own, matched by name words (so "my beige blazer" finds the item called "Beige blazer")
and then uses the same scoring engine as Style Me. Anything it cannot read is listed as not understood, and the result is built only
from available garments; if nothing fits, it says why."""
import re

from . import engine, stylist, styling, verdict

OCC = {"work": "work", "office": "work", "meeting": "work", "interview": "work", "date": "date", "dinner": "date", "wedding": "wedding", "party": "party", "club": "party",
       "night out": "party", "travel": "travel", "airport": "travel", "flight": "travel", "trip": "travel", "college": "college", "uni": "college", "campus": "college", "class": "college",
       "casual": "casual", "weekend": "casual", "brunch": "casual", "formal": "formal", "gala": "formal"}
DIRECTION = [("more casual", -1), ("less formal", -1), ("dress down", -1), ("relaxed", -1), ("more elegant", 1), ("more formal", 1), ("dressier", 1), ("dress up", 1), ("elegant", 1), ("smart", 1)]
FILLER = {"create", "make", "me", "an", "a", "the", "my", "outfit", "outfits", "style", "styling", "for", "using", "use", "clothes", "i", "already", "own", "with", "to", "of", "some", "that", "from",
          "look", "wear", "something", "suggest", "version", "this", "weekend", "work", "date", "dinner", "wedding", "party", "travel", "casual", "formal", "elegant", "more", "less", "casual", "dressier"}


def parse(text, items):
    t = (text or "").lower()
    out = {"occasion": None, "direction": 0, "item": None, "understood": [], "not_understood": []}
    for k in sorted(OCC, key=len, reverse=True):
        if re.search(rf"\b{re.escape(k)}\b", t):
            out["occasion"] = OCC[k]
            out["understood"].append(f"occasion: {OCC[k]}")
            break
    for k, d in DIRECTION:
        if k in t:
            out["direction"] = d
            out["understood"].append("a more casual direction" if d < 0 else "a dressier direction")
            break
    words = [w for w in re.findall(r"[a-z]+", t) if w not in FILLER and len(w) > 2]
    best = None
    for it in items:
        name = set(re.findall(r"[a-z]+", it["name"].lower()))
        hit = [w for w in words if w in name or (w.endswith("s") and w[:-1] in name)]
        if hit and (best is None or len(hit) > best[0]):
            best = (len(hit), it)
    if best:
        out["item"] = best[1]
        out["understood"].append(f"your item: {best[1]['name']}")
    return out


def run(items, ctx, text, count=3):
    p = parse(text, items)
    c = {**ctx, "occasion": p["occasion"] or ctx.get("occasion")}
    result = {"understood": p["understood"], "mode": "rule-based", "outfits": [], "message": ""}
    if not any(i["status"] == "available" for i in items):
        result["message"] = "Everything is resting or retired, so there is nothing to style yet."
        return result
    if p["item"]:
        if p["item"]["status"] != "available":
            result["message"] = f"{p['item']['name']} is not available right now (laundry or retired)."
            return result
        s = styling.style_item(p["item"], items, c)
        outs = s["ways"]
        if not outs:
            result["message"] = s["intro"]
    else:
        outs, msg = engine.generate(items, c, 12, 3)
        result["message"] = msg
    if p["direction"]:
        key = lambda o: sum((i.get("formality") or 3) for i in o["items"]) / max(1, len(o["items"]))
        outs = sorted(outs, key=key, reverse=p["direction"] > 0)
    if not p["understood"]:
        result["not_understood"] = ["No occasion, direction or item name was found in that sentence. Showing general suggestions."]
    result["outfits"] = outs[:count]
    verdict.attach(result["outfits"], items, c)
    return result
