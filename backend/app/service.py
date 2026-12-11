"""Framework-free service layer for items, preferences and Style Me.

Everything here works on a plain sqlite3 connection (see db.py) and never imports FastAPI, so the full recommendation
pipeline (user's own garments -> context -> engine -> styled outfits -> diagnosis) can be tested against real per-user
databases without the web stack. main.py's routes are thin wrappers around these functions.
"""
import json
from datetime import date, datetime, timedelta, timezone
from typing import Optional

from . import verdict, engine, fallback, inspiration, intelligence, weather
from .models import ItemIn

FIELDS = list(ItemIn.model_fields)
LIST_F = ("secondary_colors", "occasions", "seasons")
ITEM_SELECT = """SELECT i.*, c.label AS category_label, c.slot AS slot,
 (SELECT COUNT(*) FROM calendar cal JOIN outfit_items oi ON oi.outfit_id=cal.outfit_id WHERE oi.item_id=i.id AND cal.worn=1) AS wear_count,
 (SELECT MAX(cal.date) FROM calendar cal JOIN outfit_items oi ON oi.outfit_id=cal.outfit_id WHERE oi.item_id=i.id AND cal.worn=1) AS last_worn
 FROM items i LEFT JOIN categories c ON c.id=i.category"""
PREF_DEFAULTS = {"preferred_styles": [], "favorite_colors": [], "preferred_categories": [], "preferred_occasions": [],
                 "default_occasion": "", "default_season": "", "onboarded": False, "walkthrough_done": False,
                 "preferred_name": "", "gender": "", "city": "", "use_weather": False,
                 "fit": "", "disliked_colors": [], "hidden_categories": [],
                 "body_type": "", "clothing_size": "", "shoe_size": "", "silhouettes": [],
                 "learn_colour_pairs": True, "ignored_colour_pairs": []}

SECTION_OF_SLOT = {"top": "clothes", "bottom": "clothes", "dress": "clothes", "outer": "clothes", "other": "clothes", "shoes": "shoes", "bag": "accessories", "accessory": "accessories"}
SLOTS_OF_SECTION = {sec: [s for s, x in SECTION_OF_SLOT.items() if x == sec] for sec in ("clothes", "shoes", "accessories")}

def row_to_item(r):
    d = dict(r)
    for k in LIST_F:
        d[k] = json.loads(d[k] or "[]")
    d["favorite"], d["is_demo"] = bool(d["favorite"]), bool(d["is_demo"])
    d["image_url"] = f"/media/{d['image']}" if d["image"] else None
    d["section"] = SECTION_OF_SLOT.get(d.get("slot"), "clothes")      # clothes | shoes | accessories: decided only by the category's slot, so shoes can never land on the clothes stand
    return d

def load_items(c, where="", params=()):
    return [row_to_item(r) for r in c.execute(ITEM_SELECT + where, params)]

def insert_item(c, m: ItemIn, demo_flag=0):
    d = m.model_dump()
    vals = [json.dumps(d[f]) if f in LIST_F else d[f] for f in FIELDS]
    cur = c.execute(f"INSERT INTO items({','.join(FIELDS)},is_demo) VALUES({','.join('?' * (len(FIELDS) + 1))})", vals + [demo_flag])
    return cur.lastrowid

def load_prefs(c):
    out = dict(PREF_DEFAULTS)
    for r in c.execute("SELECT key,value FROM preferences"):
        if r["key"] in out:
            out[r["key"]] = json.loads(r["value"])
    return out

def colour_pairs(c, prefs):
    """-> (all learned pairs for display, {pair: lean} that is allowed to influence scores). Influence needs learning switched on, at least
    PAIR_MIN_OBS observations, and the pair not being forgotten by the person."""
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    cols, slots = {}, {}
    for r in c.execute("SELECT i.id, i.primary_color pc, k.slot slot FROM items i JOIN categories k ON k.id=i.category"):
        cols[r["id"]], slots[r["id"]] = r["pc"], r["slot"]
    obs = []
    for r in c.execute("SELECT signature, action, created_at FROM feedback WHERE action IN ('wear','like','reject')"):
        ids = [int(x) for x in r["signature"].split("-") if x.isdigit()]
        obs.append((ids, r["action"], (now - datetime.fromisoformat(r["created_at"])).total_seconds() / 86400))
    allp = engine.learn_pairs(obs, cols, slots)
    ign = set(prefs.get("ignored_colour_pairs") or [])
    active = {} if not prefs.get("learn_colour_pairs", True) else {k: v["lean"] for k, v in allp.items() if v["n"] >= engine.PAIR_MIN_OBS and k not in ign}
    return allp, active

def build_ctx(c, occasion, season=None, destination="", day=0):
    prefs = load_prefs(c)
    if occasion is None:
        occasion = prefs["default_occasion"]
    recent, today = {}, date.today()
    for r in c.execute("SELECT date d, outfit_id o FROM calendar WHERE worn=1 AND date>=?", ((today - timedelta(days=14)).isoformat(),)):
        ids = [x[0] for x in c.execute("SELECT item_id FROM outfit_items WHERE outfit_id=?", (r["o"],))]
        sig = engine.signature(ids)
        recent[sig] = min(recent.get(sig, 99), (today - date.fromisoformat(r["d"])).days)
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    rows = [(r["signature"], r["action"], (now - datetime.fromisoformat(r["created_at"])).total_seconds() / 86400)
            for r in c.execute("SELECT signature, action, created_at FROM feedback")]
    rejected, affinity = engine.learn(rows)
    pair_pref = colour_pairs(c, prefs)[1]
    place = (destination or "").strip() or prefs["city"]
    wx = weather.lookup(place, day) if prefs["use_weather"] and place else None
    ok = wx if wx and wx.get("available") else None
    return {"occasion": occasion or None, "season": None if ok else (season or None), "prefs": prefs, "today": today,
            "recent_outfits": recent, "rejected": rejected, "affinity": affinity, "pair_pref": pair_pref,
            "weather": ok, "climate": ok["band"] if ok else None, "destination": place or None, "weather_raw": wx}

def rerank_hook(ctx):
    """Returns a rerank(outfits) callable for the configured intelligence provider, or None for the built-in engine only."""
    prov = intelligence.get_provider()
    if prov.name == "none":
        return None
    w, prefs = ctx.get("weather") or {}, ctx["prefs"]
    rc = intelligence.base.RankContext(occasion=ctx.get("occasion"), climate_band=ctx.get("climate"), temp_c=w.get("temp_c"),
                                       rain_chance=w.get("rain_chance"), favorite_colors=prefs["favorite_colors"], disliked_colors=prefs["disliked_colors"])
    def run(outs):
        views = [intelligence.base.OutfitView(id=o["signature"], base_score=o["score"], pieces=[
            intelligence.base.PieceView(id=i["id"], slot=i["slot"], category=i["category"], colour=i.get("primary_color") or "",
                                        pattern=i.get("pattern") or "", style=i.get("style") or "", formality=i.get("formality") or 3) for i in o["items"]]) for o in outs]
        return {a.id: (a.delta, a.note) for a in prov.rank_outfits(views, rc)}
    return run

def public(o):
    return {k: v for k, v in o.items() if k != "core_ids"}


def style_me(c, occasion: Optional[str] = None, season: Optional[str] = None, destination: str = "", day: int = 0,
             count: int = 3, seed: Optional[int] = None, exclude=frozenset(), anchor: Optional[int] = None,
             colour: str = "", style: str = "") -> dict:
    """The complete Style Me response for the account behind connection `c`.

    Reads only that account's own garments, builds the context (occasion, preferences, feedback history, optional weather),
    generates deterministic styled outfits and always returns a `diagnosis` explaining from the owned garments whether an
    outfit is possible and what is missing. Weather problems never raise: the context simply has no weather."""
    ctx = build_ctx(c, occasion, season, destination, day)
    items = load_items(c)
    colour, style = engine.norm(colour), engine.norm(style)
    options = {}
    if style:                                       # a request-only nudge: pieces tagged with this style are favoured; nothing is saved to the profile
        ctx["prefs"] = {**ctx["prefs"], "preferred_styles": [style]}
        tagged = sum(1 for i in items if i["status"] == "available" and engine.norm(i.get("style")) == style)
        options["style"] = {"value": style, "pieces_tagged": tagged, "effect": "favoured" if tagged else "none"}
    if colour:
        options["colour"] = {"value": colour, "required": True}
    outs, msg = engine.generate(items, ctx, count, seed, set(exclude), rerank=rerank_hook(ctx), anchor=anchor, colour=colour or None)
    if style and not options["style"]["pieces_tagged"]:
        note = f"None of your pieces are tagged {style}, so the style choice could not change these looks."
        msg = f"{msg} {note}".strip() if msg else note
    mode = "engine"
    for o in outs:
        o.setdefault("suggested_additions", []); o["repeat"] = False
    if not outs and anchor is not None:            # the generic fallbacks ignore the anchor, so they must not answer for it
        return {"outfits": [], "message": msg or "No outfit could be built around that piece.", "diagnosis": engine.diagnose(items), "mode": "anchor", "inspiration": [],
                "destination": ctx["destination"], "weather": ctx["weather_raw"], "anchor": anchor}
    if not outs and colour:                        # the generic fallbacks ignore the colour, so they must not answer for it
        return {"outfits": [], "message": msg or f"No {colour} outfit could be built from your wardrobe.", "diagnosis": engine.diagnose(items), "mode": "colour", "inspiration": [],
                "destination": ctx["destination"], "weather": ctx["weather_raw"], "options": options, **({"anchor": anchor} if anchor is not None else {})}
    if not outs:                                   # never an empty screen: partial outfits, then repeats, then inspiration
        outs, fmsg = fallback.generate(items, ctx, count, seed, set(exclude))
        mode, msg = ("fallback", fmsg) if outs else ("inspiration", fmsg)
    ideas = []
    if not outs:
        for look in inspiration.LOOKS[:6]:
            m = inspiration.match(look, items)
            ideas.append({"id": look["id"], "title": look["title"], "about": look["about"], "pieces": [p["label"] for p in look["pieces"]], "palette": list(dict.fromkeys(p["colour"] for p in look["pieces"] if p["colour"])), "matched": m["item_ids"], "summary": m["summary"]})
    diag = engine.diagnose(items)
    if not outs and diag["code"] == "ok":          # outfits are possible, but every one was rejected or already seen: say so instead of "add shoes"
        diag = {**diag, "code": "all_seen", "message": msg or "You've seen or rejected every combination available. Add more items or change the occasion for fresh ideas."}
    elif not outs and not msg:
        msg = diag["message"]
    verdict.attach(outs, items, ctx)
    return {"outfits": [public(o) for o in outs], "message": msg, "diagnosis": diag, "mode": mode, "inspiration": ideas,
            "destination": ctx["destination"], "weather": ctx["weather_raw"], **({"options": options} if options else {}), **({"anchor": anchor} if anchor is not None else {})}


def looks(c, occasion=None, count=6, direction=0, avoid=(), seed=None) -> dict:
    """Up to `count` distinct looks for an occasion, built from the account's own garments only (same engine/fallback as style_me).
    direction -1 = more casual, +1 = more elegant (re-ordered by the formality of the items actually chosen); avoid = colour names to move away from.
    Never invents wardrobe items; `all_owned` is true only when the look has no suggested additions."""
    r = style_me(c, occasion, None, "", 0, max(count * 2, 12), seed, frozenset())
    outs = r["outfits"]
    def f(o): return sum((i.get("formality") or 3) for i in o["items"]) / max(1, len(o["items"]))
    def cols(o): return {engine.norm(i.get("primary_color")) for i in o["items"] if i.get("primary_color")}
    av = {engine.norm(x) for x in avoid if x}
    if direction:
        outs = sorted(outs, key=lambda o: (-direction * f(o), -o["score"]))
    if av:
        outs = sorted(outs, key=lambda o: (len(cols(o) & av), -o["score"]))
    outs = outs[:count]
    for o in outs:
        o["all_owned"] = bool(o.get("complete", True)) and not o.get("suggested_additions")
        o["avg_formality"] = round(f(o), 1)
        o["palette"] = sorted(cols(o))
    return {"occasion": occasion, "looks": outs, "total": len(outs), "requested": count, "message": r["message"], "mode": r["mode"], "diagnosis": r["diagnosis"],
            "inspiration": r["inspiration"], "direction": direction, "avoid": sorted(av)}
