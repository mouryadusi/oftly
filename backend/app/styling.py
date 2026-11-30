"""Item styling: "How to style this" and "Your style opportunities", built only from the person's own available garments.

Ways to wear = the best-scoring distinct outfits (by the same engine that powers Style Me) that contain this piece.
Partners = for each other slot, the owned pieces that pair best with it, each with a plain-language reason taken from the real colours and formality.
General tips per category are written guidance (not derived from the person's data) and are labelled as such by the UI."""
import itertools

from . import engine, stylist

TIPS = {
    "shirts": ["Tucked in gives a cleaner line; worn open over a plain tee it reads more relaxed.", "Roll the sleeves once or twice to dress it down without looking untidy."],
    "tshirts": ["A plain tee works under almost anything; choose the fit that skims, not clings.", "Half-tuck the front to define the waist without looking formal."],
    "tops_blouses": ["Match the volume: a loose top suits a straighter bottom, a fitted top suits something fuller.", "Knitwear looks neater with the hem showing slightly below a jacket, not bunched inside it."],
    "pants": ["Let the hem just touch the top of the shoe for a clean line; a small break is fine for tailored trousers.", "Dark trousers dress up easily; pair with a plain top and polished shoes."],
    "jeans_shorts": ["Darker, plain denim dresses up; lighter or worn denim reads casual.", "Keep one casual item per outfit when wearing denim so the look stays intentional."],
    "skirts": ["Balance length and shoe: flat shoes suit most lengths, heels lengthen shorter ones.", "A tucked, fitted top keeps the shape of a fuller skirt."],
    "dresses": ["A belt defines the waist on a straight dress; an open jacket or shirt adds a casual layer.", "Switch the shoes to change the mood: sneakers for day, boots for cooler weather."],
    "shoes": ["Match shoe formality to the trousers: sneakers with relaxed pieces, leather shoes with tailored ones.", "Keep belt and shoe leathers in the same colour family."],
    "bags": ["Repeat the bag's colour once elsewhere in the outfit (shoes or belt) so it looks chosen.", "A structured bag lifts a casual outfit; a soft bag relaxes a formal one."],
    "watches": ["Metal and leather should agree with your other accessories: one metal tone is the simplest rule.", "A slim watch suits formal pieces; a larger one reads sporty."],
    "sunglasses": ["Choose the frame shape to contrast your face shape; wear them as part of the outfit, not an afterthought."],
    "jewelry": ["Stick to one metal and add a single focal piece; fine layers suit plain necklines."],
    "belts": ["Match the belt to the shoes, or the metal of the buckle to your watch."],
    "jackets": ["Keep the jacket's shoulder seam on your shoulder bone and the sleeve just at the wrist.", "Let the jacket or the top carry the pattern, not both."],
    "coats": ["A coat should close over your bulkiest layer; check the hem against the hem of what you wear underneath.", "Pick a coat colour you also own shoes and a bag for, so it pairs without effort."],
    "traditional": ["Check the fabric label before cleaning: embroidered and silk pieces often need dry cleaning or hand washing.", "Store heavy or embellished pieces folded with tissue, not on a thin hanger."],
    "other_clothing": ["Add notes about how you like to wear it so you remember later."],
    "sneakers": ["Clean white or neutral sneakers go with most casual outfits; keep the laces fresh."],
    "formal_shoes": ["Match the leather colour to your belt, and keep them polished and in shape with shoe trees."],
    "boots": ["Let trousers sit over or tuck cleanly into boots; avoid bunching at the ankle."],
    "sandals": ["Sandals suit lighter fabrics; keep toenails and the outfit's formality in the same register."],
    "heels": ["Pick a heel height you can walk in all evening; a block heel is steadier than a stiletto."],
    "flats": ["Flats with a visible instep elongate the leg; match the metal of any buckle to your other accessories."],
    "other_shoes": ["Add a note about when you wear them so you can find them quickly."],
    "accessories": ["Pick one accessory to carry the colour you want noticed and keep the rest quiet."],
}
FABRIC = {
    "cotton": "Cotton breathes and washes well; it creases easily, so steam or iron it before wearing.",
    "linen": "Linen is cool and airy in heat and creases by nature; that look is part of its charm.",
    "wool": "Wool insulates and recovers its shape; air it between wears and wash rarely.",
    "merino": "Merino is fine, soft wool that regulates temperature; wash cool and dry flat.",
    "cashmere": "Cashmere is very soft but delicate; fold rather than hang and wash by hand.",
    "silk": "Silk drapes well and marks easily; avoid perfume and water spots, and dry-clean or hand wash.",
    "polyester": "Polyester resists creasing and dries fast; it holds heat, so it suits cooler or active days.",
    "leather": "Leather lasts with conditioning; keep it away from heat and store it stuffed to hold its shape.",
    "suede": "Suede marks with water; brush it and protect it before first wear.",
    "denim": "Denim softens with wear; wash it less often and inside out to keep the colour.",
    "viscose": "Viscose drapes like silk but weakens when wet; wash gently and do not wring.",
    "nylon": "Nylon is light and strong and dries fast, which suits rain and travel.",
    "satin": "Satin has a sheen that catches light; it snags, so keep it away from rough surfaces.",
}


def _relation(a, b):
    ca, cb = engine.norm(a.get("primary_color")), engine.norm(b.get("primary_color"))
    if not ca or not cb:
        return "Colour is not recorded for one of them, so this pairing rests on formality only."
    if ca == cb:
        return f"Both {ca}: a tonal pairing."
    if ca in engine.NEUTRAL and cb in engine.NEUTRAL:
        return f"{ca.capitalize()} and {cb}: two neutrals that sit together easily."
    if ca in engine.NEUTRAL or cb in engine.NEUTRAL:
        accent = cb if ca in engine.NEUTRAL else ca
        return f"A neutral that lets the {accent} lead."
    s = engine.color_pair(ca, cb)
    return f"{ca.capitalize()} and {cb} sit close on the colour wheel." if s >= 0.8 else f"{ca.capitalize()} and {cb} are contrasting colours; keep the rest plain." if s >= 0.7 else f"{ca.capitalize()} with {cb} is a bolder mix; use it with neutrals."


def _pair_score(a, b):
    f = 1 - abs((a.get("formality") or 3) - (b.get("formality") or 3)) / 4
    return 0.65 * engine.color_pair(a.get("primary_color"), b.get("primary_color")) + 0.35 * f


def _combos(item, avail):
    by = {}
    for i in avail:
        if i["id"] != item["id"]:
            by.setdefault(i["slot"], []).append(i)
    slot = item["slot"]
    if slot in ("top", "bottom", "dress", "shoes"):
        groups = [[item] if s == slot else by.get(s, []) for s in (("top", "bottom", "shoes") if slot != "dress" else ("dress", "shoes"))]
        if slot == "dress":
            groups = [[item], by.get("shoes", [])]
        if any(not g for g in groups):
            return []
        total = 1
        for g in groups:
            total *= len(g)
        return [list(c) for c in itertools.product(*groups)][:4000] if total <= 4000 else []
    return []


def style_item(item, items, ctx):
    avail = [i for i in items if i.get("status") == "available" and i["id"] != item["id"]] + ([item] if item.get("status") == "available" else [])
    out = {"item_id": item["id"], "ways": [], "partners": [], "intro": "", "tips": TIPS.get(item["category"], []), "care": "", "available": item.get("status") == "available"}
    mat = (item.get("material") or "").lower()
    out["care"] = next((v for k, v in FABRIC.items() if k in mat), "")
    if item["slot"] in ("bag", "accessory"):
        base, _ = engine.generate([i for i in items if i["id"] != item["id"]], ctx, 3, 1)
        combos = [[p for p in o["items"] if p["slot"] != item["slot"]] + [item] for o in base]
    else:
        combos = _combos(item, avail)
    scored = sorted(((engine.score_outfit(c, ctx)["score"], c) for c in combos), key=lambda t: -t[0])
    chosen = []
    for s, c in scored:
        ids = {i["id"] for i in c}
        if all(len(ids ^ {i["id"] for i in x}) >= 2 for x in chosen):
            chosen.append(c)
        if len(chosen) == 3:
            break
    ways = [engine.build(c, ctx) for c in chosen]
    stylist.describe_all(ways, ctx)
    out["ways"] = [{"item_ids": o["item_ids"], "items": o["items"], "signature": o["signature"], "score": o["score"], "style": o["style"]} for o in ways]
    for slot in ("top", "bottom", "dress", "shoes", "bag", "accessory"):
        if slot == item["slot"]:
            continue
        pool = [i for i in avail if i["slot"] == slot and i["id"] != item["id"]]
        for p in sorted(pool, key=lambda p: -_pair_score(item, p))[:2]:
            out["partners"].append({"slot": slot, "id": p["id"], "name": p["name"], "image_url": p.get("image_url"), "colour": p.get("primary_color") or "", "reason": _relation(item, p)})
    if ways:
        names = [i["name"] for i in ways[0]["items"] if i["id"] != item["id"]][:3]
        fmt = names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1] if names else ""
        out["intro"] = f"Your {item['name']} works with {fmt}. {ways[0]['style']['colour_story']}" if fmt else ""
    elif out["partners"]:
        out["intro"] = f"OFTLY can't build a complete outfit around {item['name']} yet, but these pieces pair well with it."
    else:
        out["intro"] = "Add a few more pieces and OFTLY will show ways to wear this."
    return out
