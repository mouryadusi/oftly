"""Rule-based outfit engine. Pure functions over item dicts (no DB, no I/O).

Scoring is transparent: each component is 0..1 with a fixed weight; the weighted mean
becomes a 0-100 score and is returned with a per-component breakdown and reasons.
To plug in a local ML model later, add a component to `score_outfit` (see docs/ML_INTEGRATION.md).
"""
import itertools
import random
from datetime import date

SLOT_ORDER = ["top", "outer", "dress", "bottom", "shoes", "bag", "accessory"]
CORE = {"top", "bottom", "dress"}
NEUTRAL = {"black", "white", "grey", "gray", "beige", "cream", "navy", "brown", "khaki", "denim", "tan", "silver",
           "charcoal", "ivory", "taupe", "camel", "stone", "off-white"}
HUE = {"red": 0, "burgundy": 350, "pink": 330, "orange": 30, "gold": 48, "yellow": 55, "olive": 75,
       "green": 120, "teal": 175, "light blue": 200, "blue": 220, "purple": 280, "maroon": 350, "mustard": 48}
OCC_FORMALITY = {"casual": 2, "college": 2, "brunch": 2, "travel": 2, "date": 3, "party": 3, "work": 4, "office": 4,
                 "formal": 5, "wedding": 5, "gym": 1, "traditional": 4, "business meeting": 5}      # kept in step with OCCASIONS below (tests enforce it)
# Occasion profiles: a formality target plus which garment categories suit it and which do not. Rules of thumb that are easy to read and change here, not fashion law.
# `avoid` is a hard filter ONLY while the wardrobe still allows a complete outfit without those pieces; otherwise they stay and the person is told why.
# There is no activewear category yet, so "gym" is approximated with T-shirts, shorts and sneakers and says so.
_LOUD_CASUAL = {"tshirts", "jeans_shorts", "sneakers", "sandals"}
OCCASIONS = {
    "casual":   {"label": "Casual", "formality": 2, "prefer": {"tshirts", "jeans_shorts", "sneakers", "sandals", "shirts"}, "avoid": {"formal_shoes", "heels"}},
    "college":  {"label": "College", "formality": 2, "prefer": {"tshirts", "shirts", "pants", "jeans_shorts", "sneakers", "jackets"}, "avoid": {"formal_shoes", "heels", "traditional"}},
    "brunch":   {"label": "Brunch", "formality": 2, "prefer": {"shirts", "dresses", "flats", "sneakers", "sandals"}, "avoid": set()},
    "travel":   {"label": "Travel", "formality": 2, "prefer": {"tshirts", "pants", "jeans_shorts", "sneakers", "jackets"}, "avoid": {"heels", "formal_shoes"}},
    "gym":      {"label": "Gym", "formality": 1, "prefer": {"tshirts", "jeans_shorts", "sneakers"},
                 "avoid": {"formal_shoes", "heels", "boots", "sandals", "flats", "dresses", "skirts", "traditional", "tops_blouses", "shirts", "jackets", "coats"},
                 "note": "OFTLY has no activewear category yet, so Gym looks are built from T-shirts, shorts and sneakers."},
    "date":     {"label": "Date", "formality": 3, "prefer": {"shirts", "dresses", "boots", "jackets", "heels", "flats", "skirts"}, "avoid": set()},
    "party":    {"label": "Party", "formality": 3, "prefer": {"dresses", "heels", "shirts", "skirts", "boots", "jackets"}, "avoid": set()},
    "work":     {"label": "Work", "formality": 4, "prefer": {"shirts", "pants", "formal_shoes", "jackets", "coats", "tops_blouses", "skirts", "dresses"}, "avoid": _LOUD_CASUAL | {"traditional"}},
    "office":   {"label": "Office", "formality": 4, "prefer": {"shirts", "pants", "formal_shoes", "jackets", "coats", "tops_blouses", "skirts", "dresses"}, "avoid": _LOUD_CASUAL | {"traditional"}},
    "traditional": {"label": "Traditional", "formality": 4, "prefer": {"traditional", "formal_shoes", "flats", "sandals"}, "avoid": {"sneakers", "tshirts", "jeans_shorts"}},
    "formal":   {"label": "Formal", "formality": 5, "prefer": {"shirts", "pants", "formal_shoes", "jackets", "dresses", "heels", "skirts"}, "avoid": _LOUD_CASUAL},
    "business meeting": {"label": "Business meeting", "formality": 5, "prefer": {"shirts", "pants", "formal_shoes", "jackets", "coats", "skirts", "dresses"}, "avoid": _LOUD_CASUAL | {"traditional"}},
    "wedding":  {"label": "Wedding", "formality": 5, "prefer": {"dresses", "traditional", "formal_shoes", "heels", "jackets", "shirts", "pants"}, "avoid": _LOUD_CASUAL},
}
OCC_ALIASES = {"business": "business meeting", "business_meeting": "business meeting", "business-meeting": "business meeting", "meeting": "business meeting"}


def occasion_key(occ):
    o = " ".join((occ or "").lower().replace("_", " ").replace("-", " ").split())
    return OCC_ALIASES.get(o, OCC_ALIASES.get(o.replace(" ", "_"), o)) if o else ""


def occasion_profile(occ):
    return OCCASIONS.get(occasion_key(occ))


def occasion_fit(items, profile):
    """0..1: how well the garments' categories suit the occasion (core pieces only; a bag or watch is neutral). Preferred 1.0, neutral 0.6, avoided 0.0."""
    vals = []
    for i in items:
        if i.get("slot") not in ("top", "bottom", "dress", "shoes", "outer"):
            continue
        c = i.get("category")
        vals.append(0.0 if c in profile["avoid"] else 1.0 if c in profile["prefer"] else 0.6)
    return sum(vals) / len(vals) if vals else None


PLAIN = {"", "solid", "plain", "none"}
WEIGHTS = {"color": 40, "formality": 20, "occasion": 15, "season": 10, "preference": 10, "freshness": 5}

def norm(c):
    return (c or "").strip().lower()

def signature(ids):
    return "-".join(str(i) for i in sorted(ids))

def completeness(items):
    """The single definition of a complete outfit: shoes, plus either a dress or a top and a bottom.
    Returns (complete, missing) where `missing` lists slot names ("shoes", "top", "bottom"). Used by the engine, the fallback,
    saved outfits and evaluation so they can never disagree."""
    have = {i.get("slot") for i in items}
    missing = []
    if "shoes" not in have:
        missing.append("shoes")
    if "dress" not in have:
        missing += [s for s in ("top", "bottom") if s not in have]
    return not missing, missing

def core_signature(ids, slot_of):
    """Signature of only the garments that define an outfit (top, bottom, dress, shoes), ignoring bags and accessories, so that a
    rejected combination is recognised even when a different bag or accessory is added to it. '' when nothing is known."""
    return signature([i for i in ids if slot_of.get(i) in CORE or slot_of.get(i) == "shoes"])

def rejected_cores(rejected, items):
    slot_of = {i["id"]: i.get("slot") for i in items}
    return {c for c in (core_signature([int(x) for x in sig.split("-") if x.isdigit()], slot_of) for sig in rejected) if c}

def sort_items(items):
    return sorted(items, key=lambda i: (SLOT_ORDER.index(i["slot"]) if i.get("slot") in SLOT_ORDER else 9, i["id"]))

def color_pair(a, b):
    """Compatibility of two colour names, 0..1."""
    a, b = norm(a), norm(b)
    if not a or not b:
        return 0.6
    if a in NEUTRAL and b in NEUTRAL:
        return 0.7 if a == b else 0.92
    if a in NEUTRAL or b in NEUTRAL:
        return 0.85
    if a == b:
        return 0.65
    ha, hb = HUE.get(a), HUE.get(b)
    if ha is None or hb is None:
        return 0.5
    d = abs(ha - hb)
    d = min(d, 360 - d)
    if d <= 40:
        return 0.8      # analogous
    if d >= 150:
        return 0.72     # complementary
    return 0.5 if d >= 100 else 0.35

def color_score(items):
    cols = [(i, norm(i.get("primary_color"))) for i in items]
    tot = wsum = 0.0
    for (a, ca), (b, cb) in itertools.combinations(cols, 2):
        w = 1.0 if a["slot"] in CORE and b["slot"] in CORE else 0.5
        tot += w * color_pair(ca, cb)
        wsum += w
    s = tot / wsum if wsum else 0.6
    if sum(1 for i in items if norm(i.get("pattern")) not in PLAIN) >= 2:
        s -= 0.35      # two patterned pieces compete (a stylist mixes patterns only deliberately, so plain alternatives win)
    if len({c for _, c in cols if c and c not in NEUTRAL}) > 2:
        s -= 0.2       # too many accent colours
    return max(0.0, min(1.0, s))

def formality_score(items, target=None):
    f = [i.get("formality") or 3 for i in items]
    s = 1 - (max(f) - min(f)) / 4
    if target:
        s = 0.5 * s + 0.5 * (1 - abs(sum(f) / len(f) - target) / 4)
        s -= 0.2 * sum(1 for x in f if abs(x - target) >= 2)        # one badly mismatched piece (a tee at work, oxfords at the beach) must not hide in the average
    return max(0.0, min(1.0, s))

def _match(items, key, want):
    if not want:
        return None
    vals = []
    for i in items:
        have = i.get(key) or []
        vals.append(0.5 if not have else 1.0 if (want in have or "all" in have) else 0.0)
    return sum(vals) / len(vals)

CLIMATE = ["winter", "autumn", "spring", "summer"]       # cold -> hot, same tags items already carry

def climate_fit(items, band):
    """1.0 if an item is tagged for the destination's temperature band, 0.6 for an adjacent band, 0 otherwise; untagged = 0.5."""
    k, out = CLIMATE.index(band), []
    for i in items:
        tags = i.get("seasons") or []
        if not tags:
            out.append(0.5)
        elif band in tags or "all" in tags:
            out.append(1.0)
        else:
            out.append(0.6 if any(t in CLIMATE and abs(CLIMATE.index(t) - k) == 1 for t in tags) else 0.0)
    return sum(out) / len(out)

def _fresh(i, today):
    lw = i.get("last_worn")
    return 1.0 if not lw else min((today - date.fromisoformat(lw)).days / 14, 1.0)

def score_outfit(items, ctx):
    items = sort_items(items)
    today = ctx.get("today") or date.today()
    occ = occasion_key(ctx.get("occasion")) or None
    profile = OCCASIONS.get(occ)
    season = (ctx.get("season") or "").lower() or None
    prefs = ctx.get("prefs") or {}
    fav_c = {x.lower() for x in prefs.get("favorite_colors", [])}
    fav_s = {x.lower() for x in prefs.get("preferred_styles", [])}
    parts = {"color": color_score(items),
             "formality": formality_score(items, OCC_FORMALITY.get(occ)),
             "freshness": sum(_fresh(i, today) for i in items) / len(items)}
    tag = _match(items, "occasions", occ)
    fit = occasion_fit(items, profile) if profile else None
    vals = [v for v in (tag, fit) if v is not None]
    if vals:
        parts["occasion"] = sum(vals) / len(vals)
    if ctx.get("climate"):
        parts["season"] = climate_fit(items, ctx["climate"])          # destination weather -> item climate tags
    elif (v := _match(items, "seasons", season)) is not None:         # legacy explicit season (API only; not in the UI)
        parts["season"] = v
    if fav_c or fav_s:
        flags = []
        for i in items:
            if fav_c:
                flags.append(norm(i.get("primary_color")) in fav_c)
            if fav_s:
                flags.append(norm(i.get("style")) in fav_s)
        parts["preference"] = sum(flags) / len(flags)
    total = sum(WEIGHTS[k] * v for k, v in parts.items()) / sum(WEIGHTS[k] for k in parts) * 100
    total += 3 * sum(1 for i in items if i.get("favorite")) / len(items)   # small favourites bonus
    ids = [i["id"] for i in items]
    if signature(ids) in ctx.get("recent_outfits", {}):
        total -= 15                                                       # worn in the last 14 days
    # Personal adjustments, reported separately so the score stays explainable.
    adjustments = {}
    dis = {x.lower() for x in prefs.get("disliked_colors", [])}
    n_dis = sum(1 for i in items if norm(i.get("primary_color")) in dis)
    if n_dis:
        adjustments["avoided_colour"] = -min(12.0, 6.0 * n_dis)
    aff = ctx.get("affinity") or {}
    learned = 6.0 * sum(aff.get(i["id"], 0.0) for i in items) / len(items)
    if abs(learned) >= 0.5:
        adjustments["learned"] = round(max(-6.0, min(6.0, learned)), 1)
    pp = ctx.get("pair_pref") or {}
    if pp:
        leans = [pp[k] for k in outfit_pairs(items) if k in pp]
        if leans:
            v = PAIR_MAX_ADJ * sum(leans) / len(leans)
            if abs(v) >= 0.5:
                adjustments["colour_pairs"] = round(v, 1)
    total += sum(adjustments.values())
    reasons = []
    names = list(dict.fromkeys(norm(i.get("primary_color")) for i in items if i.get("primary_color")))
    if parts["color"] >= 0.75 and names:
        reasons.append(f"Colours work together ({', '.join(names[:4])})")
    elif parts["color"] < 0.5:
        reasons.append("A bolder colour mix")
    if parts["formality"] >= 0.8:
        reasons.append("Consistent formality level")
    if parts.get("occasion", 0) >= 0.67:
        reasons.append(f"Suits {occ}")
    if parts.get("season", 0) >= 0.67:
        reasons.append(f"Right for {season}")
    if parts["freshness"] >= 0.9:
        reasons.append("Pieces you haven't worn lately")
    return {"score": round(max(0, min(100, total)), 1),
            "breakdown": {k: round(v * 100) for k, v in parts.items()}, "reasons": reasons,
            "adjustments": adjustments}

def build(items, ctx, describe=False):
    items = sort_items(items)
    s = score_outfit(items, ctx)
    ids = [i["id"] for i in items]
    complete, missing = completeness(items)
    o = {"item_ids": ids, "items": items, "signature": signature(ids), **s,
         "reason": "; ".join(s["reasons"]) or "A balanced combination", "complete": complete, "missing": missing}
    if describe:
        from . import stylist          # lazy: stylist imports engine's constants
        stylist.describe_all([o], ctx)
    return o

def learn(rows, today=None):
    """Gradual feedback learning. rows: (signature, action, age_days). Returns (recently_rejected, item_affinity).
    Signals fade with a 30-day half-life; one rejection moves an item by only about a third of the scale, so a single
    'not for me' never becomes a permanent dislike. Exact combinations are re-allowed 14 days after a rejection."""
    weight = {"reject": -1.0, "like": 1.0, "wear": 1.5}
    rejected, aff = set(), {}
    for sig, action, age in rows:
        w = weight.get(action)
        if w is None:
            continue
        if action == "reject" and age <= 14:
            rejected.add(sig)
        for part in sig.split("-"):
            if part.isdigit():
                aff[int(part)] = aff.get(int(part), 0.0) + w * 0.5 ** (max(age, 0) / 30)
    return rejected, {k: max(-1.0, min(1.0, v / 3)) for k, v in aff.items()}

PAIR_MIN_OBS = 3          # a pairing needs this many separate observations before it can move a score
PAIR_MAX_ADJ = 5.0        # points, at most; stated preferences and basic fit still matter more

def pair_key(a, b):
    a, b = norm(a), norm(b)
    return "+".join(sorted((a, b)))

def outfit_pairs(items):
    """Colour pairs of the garments that make up an outfit (not bags/accessories). Garments without a recorded colour contribute nothing."""
    cs = [norm(i.get("primary_color")) for i in items if i.get("slot") in CORE or i.get("slot") == "shoes"]
    cs = [c for c in cs if c]
    return {pair_key(a, b) for a, b in itertools.combinations(cs, 2)}

def learn_pairs(obs, colours, slots=None):
    """Personal colour pairings from the person's OWN behaviour. obs: (item_ids, action, age_days); colours / slots: id -> colour name / slot.
    Wearing counts most, liking next, rejecting counts against. Signals fade (30-day half-life). Returns {pair: {pos, neg, n, lean}} where lean
    is in -1..1 and shrunk towards 0 for thin evidence. Nothing is assumed from fashion rules here: only what this person did."""
    weight = {"reject": -1.0, "like": 1.0, "wear": 1.5}
    out = {}
    for ids, action, age in obs:
        w = weight.get(action)
        if w is None:
            continue
        items = [{"primary_color": colours.get(i), "slot": (slots or {}).get(i, "top")} for i in ids if i in colours]
        for pk in outfit_pairs(items):
            d = out.setdefault(pk, {"pos": 0.0, "neg": 0.0, "n": 0})
            d["n"] += 1
            fade = 0.5 ** (max(age, 0) / 30)
            if w > 0:
                d["pos"] += w * fade
            else:
                d["neg"] += -w * fade
    for d in out.values():
        d["lean"] = round((d["pos"] - d["neg"]) / (d["pos"] + d["neg"] + 2.0), 3)
    return out

def _add_accessories(core, pool, ctx, rng):
    outfit = list(core)
    base = score_outfit(outfit, ctx)["score"]
    for _ in range(2):
        used = {(i["slot"] if i["slot"] == "bag" else i["category"]) for i in outfit if i["slot"] in ("bag", "accessory")}
        best, best_s = None, -1
        for a in pool:
            key = a["slot"] if a["slot"] == "bag" else a["category"]
            if key in used or any(a["id"] == i["id"] for i in outfit):
                continue
            s = score_outfit(outfit + [a], ctx)["score"]
            if s + rng.uniform(0, 2) > best_s:
                best, best_s = a, s + rng.uniform(0, 2)
        if best is None:
            break
        outfit.append(best)
    return outfit

COLD_BANDS = {"winter", "autumn"}


def layer_wanted(ctx, outfit):
    """A jacket or coat is added only when something recorded asks for one: a cool destination or season, or a dressy occasion
    (and never when the destination is in the summer band). Otherwise outfits stay unlayered rather than guessing."""
    climate = (ctx.get("climate") or "").lower()
    season = (ctx.get("season") or "").lower()
    if climate == "summer" or (not climate and season == "summer"):
        return False
    if climate in COLD_BANDS or (not climate and season in COLD_BANDS):
        return True
    return OCC_FORMALITY.get(occasion_key(ctx.get("occasion")), 0) >= 4


def _add_layer(outfit, outers, ctx, forced=None):
    """Adds one jacket/coat: the forced one (an anchor), or the best-scoring owned one if a layer is wanted and it does not hurt the outfit."""
    if forced is not None:
        return outfit + [forced]
    if not outers or not layer_wanted(ctx, outfit):
        return outfit
    base = score_outfit(outfit, ctx)["score"]
    best, best_s = None, -1.0
    for a in outers:
        s = score_outfit(outfit + [a], ctx)["score"]
        if s > best_s:
            best, best_s = a, s
    return outfit + [best] if best is not None and best_s >= base - 4 else outfit


def diagnose(items):
    """Explain, from the garments actually owned, whether a complete outfit can be built and what is missing.

    Pure function over item dicts. Returns {"code", "message", "counts", "unavailable", "missing", "next_steps"}.
    `code` is one of: ok, empty_wardrobe, none_available, missing_pieces. Nothing is guessed: counts come straight
    from each item's `status` and category `slot`."""
    total = len(items)
    avail = [i for i in items if i.get("status") == "available"]
    counts = {s: 0 for s in SLOT_ORDER}
    for i in avail:
        if i.get("slot") in counts:
            counts[i["slot"]] += 1
    unavailable = total - len(avail)
    shoes = counts["shoes"]
    has_core = counts["dress"] > 0 or (counts["top"] > 0 and counts["bottom"] > 0)
    base = {"counts": counts, "unavailable": unavailable}
    if total == 0:
        return {**base, "code": "empty_wardrobe", "missing": ["shoes", "top", "bottom"],
                "message": "Add shoes and a top and a bottom, or a dress to your wardrobe to generate outfits.",
                "next_steps": ["Add your first garment with a photo or by hand.",
                               "A complete outfit needs shoes plus either a top and a bottom, or a dress."]}
    if not avail:
        return {**base, "code": "none_available", "missing": [],
                "message": f"All {total} of your pieces are marked laundry or retired, so there is nothing available to style. "
                           "Mark some pieces as available to generate outfits.",
                "next_steps": ["Open a piece and set its status back to Available once it is clean.",
                               "Or add new pieces to your wardrobe."]}
    if shoes and has_core:
        return {**base, "code": "ok", "missing": [], "message": "", "next_steps": []}
    missing, steps = [], []
    if not shoes:
        missing.append("shoes")
        steps.append("Add a pair of shoes (category Shoes & Footwear).")
    if not has_core:
        if counts["top"] and not counts["bottom"]:
            missing.append("a bottom (or a dress)")
            steps.append("You have a top but no bottom: add trousers, jeans, shorts or a skirt.")
        elif counts["bottom"] and not counts["top"]:
            missing.append("a top (or a dress)")
            steps.append("You have a bottom but no top: add a shirt, T-shirt or blouse.")
        else:
            missing.append("a top and a bottom, or a dress")
            steps.append("Add a top and a bottom, or a dress.")
    note = f" ({unavailable} other piece{'s are' if unavailable != 1 else ' is'} in the laundry or retired.)" if unavailable else ""
    return {**base, "code": "missing_pieces", "missing": missing, "next_steps": steps,
            "message": "Add " + " and ".join(missing) + " to your wardrobe to generate outfits." + note}

def generate(items, ctx, count=3, seed=None, exclude=frozenset(), rerank=None, anchor=None, colour=None):
    """Return (outfits, message). Only uses items with status 'available'.
    colour = a colour name; every outfit must then contain at least one owned core piece (top, bottom, dress or shoes) of that colour. If nothing owned
    can do that, no outfits are returned and the message says so.
    anchor = id of one owned garment every outfit must contain ("reverse styling"). Jackets, coats and other layers are not combined
    by this engine yet, so an anchor in those slots returns no outfits and says so instead of pretending."""
    anchor_item = None
    if anchor is not None:
        anchor_item = next((i for i in items if i["id"] == anchor), None)
        if anchor_item is None:
            return [], "That garment is not in your wardrobe."
        if anchor_item["status"] != "available":
            return [], f"{anchor_item['name']} is marked {anchor_item['status']}, so it cannot be styled right now."
        if anchor_item["slot"] not in ("top", "outer", "bottom", "dress", "shoes", "bag", "accessory"):
            return [], f"OFTLY does not combine {anchor_item.get('category_label') or anchor_item['category']} into outfits yet, so it cannot style around {anchor_item['name']}."
    rng = random.Random(seed)
    avail = [i for i in items if i["status"] == "available"]
    profile, occ_note = occasion_profile(ctx.get("occasion")), ""
    if profile and profile["avoid"] and anchor_item is None:
        suited = [i for i in avail if i.get("category") not in profile["avoid"]]
        have = {i.get("slot") for i in suited}
        if "shoes" in have and ("dress" in have or {"top", "bottom"} <= have):
            avail = suited                                   # the occasion decides which pieces may be used, when enough suitable ones exist
        else:
            occ_note = f"Your wardrobe has few pieces suited to {profile['label']}, so these are the closest options. Add suitable pieces for better looks."
    if profile and profile.get("note"):
        occ_note = (occ_note + " " + profile["note"]).strip()
    by = {}
    for i in avail:
        by.setdefault(i["slot"], []).append(i)
    tops, bottoms, dresses, shoes = (by.get(s, []) for s in ("top", "bottom", "dress", "shoes"))
    combos = []
    if shoes and tops and bottoms:
        combos.append((tops, bottoms, shoes))
    if shoes and dresses:
        combos.append((dresses, shoes))
    if not combos:
        return [], diagnose(items)["message"]
    if anchor_item and anchor_item["slot"] in ("top", "bottom", "dress", "shoes"):
        combos = [g for g in combos if any(anchor_item in grp for grp in g)]
        combos = [[[anchor_item] if anchor_item in grp else grp for grp in g] for g in combos]      # pin the anchor in its group
        if not combos:
            return [], f"To style around {anchor_item['name']} you also need the pieces it is worn with (for example a top, trousers and shoes)."
    cores = []
    for groups in combos:
        size = 1
        for g in groups:
            size *= len(g)
        if size <= 3000:
            cores += [list(c) for c in itertools.product(*groups)]
        else:
            cores += [[rng.choice(g) for g in groups] for _ in range(3000)]
    want_colour = norm(colour)
    if want_colour:
        cores = [c for c in cores if any(norm(i.get("primary_color")) == want_colour for i in c)]
        if not cores:
            return [], f"None of your outfit pieces are {want_colour} yet, so OFTLY cannot build a {want_colour} look from what you own."
    scored = sorted(cores, key=lambda c: -(score_outfit(c, ctx)["score"] + rng.uniform(0, 3)))
    pool = by.get("bag", []) + by.get("accessory", [])
    outers = by.get("outer", [])
    skip = set(exclude) | set(ctx.get("rejected", ()))
    slot_of = {i["id"]: i["slot"] for i in avail}
    bad_cores = rejected_cores(ctx.get("rejected", ()), avail)      # a rejected top+bottom+shoes stays rejected whatever bag is added
    outs, want = [], max(count * 6, 12)
    for core in scored:                  # rejected/seen combinations are skipped BEFORE the candidate list is cut, so they cannot crowd out fresh ones
        if len(outs) >= want:
            break
        if core_signature([i["id"] for i in core], slot_of) in bad_cores:
            continue
        if anchor_item and anchor_item["slot"] in ("bag", "accessory"):
            full = core + [anchor_item]     # the anchor is always part of the outfit
        else:
            full = _add_accessories(core, pool, ctx, rng) if pool else core
        full = _add_layer(full, outers, ctx, anchor_item if anchor_item and anchor_item["slot"] == "outer" else None)
        o = build(full, ctx)
        if o["signature"] in skip:
            continue
        o["core_ids"] = {i["id"] for i in core}
        outs.append(o)
    if rerank and outs:                  # optional intelligence service: bounded nudges, reported separately
        for sig, (delta, note) in (rerank(outs) or {}).items():
            for o in outs:
                if o["signature"] == sig:
                    o["score"] = round(max(0, min(100, o["score"] + delta)), 1)
                    o["adjustments"] = {**o.get("adjustments", {}), "intelligence": round(delta, 1)}
                    if note:
                        o["intelligence_note"] = note
    outs.sort(key=lambda o: -(o["score"] + rng.uniform(0, 2)))
    chosen = []
    floor = (outs[0]["score"] - 10) if outs else 0          # variety must not drag in an outfit far worse than the best one (a tee and sneakers at work)
    for relaxed, minimum in ((False, floor), (True, floor), (True, -1)):       # differ in two pieces first, then relax, and only then accept weaker looks to fill the count
        for o in outs:
            if len(chosen) >= count:
                break
            if o in chosen or o["score"] < minimum:
                continue
            if relaxed or all(len(o["core_ids"] & c["core_ids"]) <= 1 for c in chosen):
                chosen.append(o)
    for o in chosen:
        o.pop("core_ids")
    from . import stylist
    stylist.describe_all(chosen, {**ctx, "anchor": anchor} if anchor is not None else ctx)
    msg = ""
    if not chosen:
        msg = "You've seen every combination available. Add more items or change the occasion for fresh ideas."
    elif len(chosen) < count:
        msg = f"Only {len(chosen)} distinct outfit(s) are possible with your current wardrobe. Add more items for variety."
    if chosen and profile and not occ_note:
        fits = [occasion_fit([i for i in avail if i["id"] in o["item_ids"]], profile) for o in chosen]
        if fits and max(f for f in fits if f is not None) < 0.55:
            occ_note = f"None of your pieces are a strong match for {profile['label']}; these are the closest."
    msg = (msg + " " + occ_note).strip() if occ_note else msg
    return chosen, msg

def alternatives(items, current_ids, replace_id, ctx, limit=8):
    """Rank available items that could replace `replace_id` while keeping the rest of the outfit."""
    cur = {i["id"]: i for i in items if i["id"] in current_ids}
    old = cur.get(replace_id)
    if old is None:
        raise KeyError(replace_id)
    rest = [i for i in cur.values() if i["id"] != replace_id]
    out = []
    for a in items:
        if a["id"] in cur or a["status"] != "available" or a["slot"] != old["slot"]:
            continue
        if old["slot"] == "accessory" and a["category"] != old["category"]:
            continue
        o = build(rest + [a], ctx)
        out.append({"item": a, "score": o["score"], "item_ids": o["item_ids"]})
    return sorted(out, key=lambda x: -x["score"])[:limit]
