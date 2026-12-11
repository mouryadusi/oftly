"""Real-Chromium screenshots of the web frontend with a MOCKED API (no backend runs). Visual verification only: the data is invented test data.
usage: python3 scripts/web_shots.py OUTDIR [page ...]   pages: landing login register home wardrobe ..."""
import http.server, json, re, socketserver, sys, threading
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1] / "frontend"
OUT = Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True)
WANT = sys.argv[2:]

class H(http.server.SimpleHTTPRequestHandler):
    def __init__(s, *a, **k): super().__init__(*a, directory=str(ROOT), **k)
    def log_message(s, *a): pass
srv = socketserver.TCPServer(("127.0.0.1", 0), H); port = srv.server_address[1]
threading.Thread(target=srv.serve_forever, daemon=True).start()

CATS = [{"id": i, "label": l, "slot": s, "parent": None} for i, l, s in [("shirts", "Shirts", "top"), ("pants", "Pants", "bottom"), ("jackets", "Jackets", "outer"), ("shoes", "Shoes", "shoes"), ("bags", "Bags", "bag")]]
def svg(fill, kind):
    paths = {"top": "M30 18 L10 34 L20 48 L30 42 L30 104 L70 104 L70 42 L80 48 L90 34 L70 18 Q50 32 30 18Z", "bottom": "M30 12 L70 12 L74 108 L54 108 L50 48 L46 108 L26 108Z", "shoe": "M12 66 L42 62 L54 76 Q80 78 94 90 L94 102 L12 102Z", "coat": "M34 14 L12 30 L16 62 L28 56 L28 108 L72 108 L72 56 L84 62 L88 30 L66 14 L58 28 L50 20 L42 28Z"}
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 120"><rect width="100" height="120" fill="#EFEAE2"/><path d="{paths[kind]}" fill="{fill}" stroke="#555" stroke-width="1.5"/></svg>'
ITEMS = [("White shirt", "shirts", "white", "#FBF9F5", "top"), ("Navy trousers", "pants", "navy", "#2E3A4F", "bottom"), ("Camel coat", "jackets", "camel", "#B58C5E", "coat"), ("Leather shoes", "shoes", "black", "#3A3732", "shoe"),
         ("Sage shirt", "shirts", "green", "#78816C", "top"), ("Grey trousers", "pants", "grey", "#8A8A8A", "bottom"), ("Cream shirt", "shirts", "cream", "#EFE6D6", "top"), ("Black coat", "jackets", "black", "#2b2b2b", "coat")]
def items():
    return [{"id": i + 1, "name": n, "category": c, "category_label": c.title(), "primary_color": col, "image_url": f"/mock/{i}.svg", "favorite": i % 3 == 0, "status": "available", "brand": "", "section": "clothes", "wear_count": i, "formality": 3, "occasions": ["casual"]} for i, (n, c, col, f, k) in enumerate(ITEMS)]

def outfit(ix, title, story, oid=None):
    its = [items()[k] for k in ix]
    o = {"items": its, "item_ids": [i["id"] for i in its], "score": 88, "signature": "-".join(map(str, ix)), "complete": True, "missing": [], "suggested_additions": [],
         "style": {"title": title, "story": story, "intention": story, "colour_story": "Neutral base with one warm accent.", "pieces": [{"id": i["id"], "note": "Keeps the palette calm."} for i in its],
                   "why_for_you": ["Neutrals keep it easy to repeat.", "Dark shoes tie the look together."], "practical": ["Layer for a cooler evening."], "not_assessed": "fit and fabric"}, "reason": story}
    if oid: o.update({"id": oid, "name": title, "all_available": True, "wear_count": 2, "notes": "", "favorite": False})
    return o
GENERATED = [outfit([0, 1, 3], "Quiet confidence", "A clean white shirt against deep navy, finished with dark leather."), outfit([4, 5, 3], "Soft and sure", "Sage and grey stay calm; the shoes add weight."), outfit([6, 1, 2], "Camel layers", "Warm cream under a camel coat.")]
SAVED = [outfit([0, 1, 3], "Quiet confidence", "A clean white shirt.", 1), outfit([4, 5, 3], "Soft and sure", "Sage and grey.", 2)]

AUTHCFG = {}      # tests may add provider configuration here (public client ids), exactly as GET /api/auth/config would return it
STATE = {"deleted": set(), "patched": [], "created": [], "stylist": [], "opatch": [], "odel": [], "wear": [], "cal": [], "prefs_put": [], "prefs": {"preferred_name": "Maya", "walkthrough_done": True, "use_weather": False, "city": "Dubai", "preferred_styles": ["classic"], "favorite_colors": ["navy"], "fit": "regular", "disliked_colors": [], "hidden_categories": [], "preferred_categories": [], "preferred_occasions": [], "silhouettes": [], "gender": "", "body_type": "", "clothing_size": "", "shoe_size": "", "default_occasion": "", "default_season": "", "onboarded": True, "learn_colour_pairs": True, "ignored_colour_pairs": []}}
def api(route, signed_in):
    u = route.request.url; p = re.sub(r"^.*?/api", "", u).split("?")[0]; m = route.request.method
    def j(x, s=200): route.fulfill(status=s, content_type="application/json", body=json.dumps(x))
    if p == "/auth/config": return j({"demo_enabled": False, "invite_required": False, "recovery_available": True, **AUTHCFG})
    if p == "/auth/me": return j({"email": "test@example.com", "age_needed": False}) if signed_in else j({"detail": "no"}, 401)
    if p == "/categories": return j(CATS)
    if p == "/preferences" and m == "PUT":
        STATE["prefs_put"].append(json.loads(route.request.post_data or "{}")); STATE["prefs"].update(STATE["prefs_put"][-1]); return j(STATE["prefs"])
    if p == "/preferences": return j(STATE["prefs"])
    live = lambda: [x for x in items() if x["id"] not in STATE["deleted"]]
    mm = re.fullmatch(r"/items/(\d+)", p)
    if mm and m == "PATCH": STATE["patched"].append((int(mm.group(1)), json.loads(route.request.post_data or "{}"))); return j(items()[int(mm.group(1)) - 1])
    if mm and m == "DELETE": STATE["deleted"].add(int(mm.group(1))); return route.fulfill(status=204)
    if p == "/summary": return j({"total": len(live())})
    if re.fullmatch(r"/items/\d+/styling", p): return j({"intro": "A clean base piece that works with almost everything you own.", "ways": [{**GENERATED[0], "items": GENERATED[0]["items"]}], "tips": ["Tuck it in to sharpen the line."], "partners": [{"id": 2, "name": "Navy trousers", "slot": "bottom", "image_url": "/mock/1.svg", "reason": "Strong contrast"}], "care": "Machine wash cold."})
    if mm: return j(items()[int(mm.group(1)) - 1])
    if p == "/items" and m == "GET":
        from urllib.parse import urlparse, parse_qs
        qs = {k: v[0] for k, v in parse_qs(urlparse(u).query).items()}
        rows = live()
        if qs.get("q"): rows = [x for x in rows if qs["q"].lower() in x["name"].lower()]
        if qs.get("category"): cats = qs["category"].split(","); rows = [x for x in rows if x["category"] in cats]
        if qs.get("favorite") == "true": rows = [x for x in rows if x["favorite"]]
        ps = int(qs.get("page_size", 24)); pg = int(qs.get("page", 1)); pages_ = max(1, -(-len(rows) // ps))
        return j({"items": rows[(pg - 1) * ps: pg * ps], "total": len(rows), "page": pg, "pages": pages_})
    if m == "POST" and p == "/uploads": return j({"image": "up_1.jpg", "image_url": "/mock/0.svg", "suggested_color": "white", "recognition": {"available": True, "suggestion": {"category": "shirts", "confidence": 0.9}, "attributes": []}}, 201)
    if m == "POST" and p == "/items": STATE["created"].append(json.loads(route.request.post_data or "{}")); return j({**items()[0], "id": 50, "name": STATE["created"][-1].get("name", "x")}, 201)
    if m == "POST" and p == "/stylist": STATE["stylist"].append(json.loads(route.request.post_data or "{}")); return j({"understood": ["occasion: work"], "not_understood": [], "outfits": GENERATED, "message": ""})
    if p == "/inspiration" or p.startswith("/inspiration/search"): return j({"groups": ["Work", "Weekend", "Evening"], "query": "", "kind": "keyword", "looks": [{"id": "l%d" % k, "title": t, "group": g, "occasion": g.lower(), "palette": ["navy", "white", "tan"], "pieces": ["navy trousers", "white shirt", "leather shoes"], "saved_in": []} for k, (t, g) in enumerate([("Quiet office", "Work"), ("Sunday market", "Weekend"), ("Dinner in linen", "Evening"), ("Soft tailoring", "Work")])]})
    if p == "/collections": return j([{"id": 1, "name": "Favourites", "cover": "quiet-office", "looks": 2}])
    if p == "/diary": return j({"today": __import__("datetime").date.today().isoformat(), "weekday_of_first": 1, "month": "2026-12", "days": [{"date": "2026-12-%02d" % d, "entries": []} for d in range(1, 32)], "totals": {"days_worn": 0, "outfits_worn": 0, "days_missing": 0}})
    if p == "/style-memory": return j({"preferences": {}, "liked": items()[:2], "avoided": [], "signals": {}, "colour_min_observations": 3, "colour_learning": True, "colour_pairs": [{"a": "navy", "b": "tan", "lean": "pairs well", "observations": 4, "enough_evidence": True, "pair": "navy|tan", "forgotten": False}]})
    if p == "/auth/config": return j({"google": False, "apple": False, "password": True, "demo_enabled": False, **AUTHCFG})
    if p == "/facets": return j({"colors": ["black", "white"], "brands": []})
    if m == "POST" and p == "/outfits": return j({"id": 99, "name": "Saved", "items": [], "item_ids": []}, 201)
    if m == "POST" and p == "/calendar":
        b = json.loads(route.request.post_data or "{}"); STATE["cal"].append({"id": 100 + len(STATE["cal"]), "date": b["date"], "outfit_id": b["outfit_id"], "worn": False, "notes": b.get("notes", ""), "outfit": SAVED[(b["outfit_id"] - 1) % 2]}); return j({"id": 7}, 201)
    if m == "POST" and p == "/outfits/alternatives": return j({"alternatives": [{"item": items()[4], "score": 81, "item_ids": [5, 2, 4]}]})
    if m == "POST" and p == "/outfits/evaluate": return j(GENERATED[1])
    if m == "POST" and p in ("/feedback",): return j({"ok": True}, 201)
    if p == "/outfits/generate": return j({"mode": "engine", "outfits": GENERATED, "message": "", "weather": {"available": False, "reason": "Weather is off."}, "destination": ""})
    mo = re.fullmatch(r"/outfits/(\d+)", p)
    if mo and m == "PATCH": STATE["opatch"].append(json.loads(route.request.post_data or "{}")); return j({**SAVED[int(mo.group(1)) - 1], **STATE["opatch"][-1]})
    if mo and m == "DELETE": STATE["odel"].append(int(mo.group(1))); return route.fulfill(status=204)
    if mo and re.search(r"/wear", p) is None: return j(SAVED[int(mo.group(1)) - 1])
    if re.fullmatch(r"/outfits/\d+/wear", p): STATE["wear"].append(json.loads(route.request.post_data or "{}")); return j({"id": 3}, 201)
    if p == "/outfits": return j(SAVED)
    mc = re.fullmatch(r"/calendar/(\d+)", p)
    if p == "/calendar" and m == "GET":
        from urllib.parse import urlparse, parse_qs
        qs = {k: v[0] for k, v in parse_qs(urlparse(u).query).items()}
        return j([e for e in STATE["cal"] if qs.get("start", "") <= e["date"] <= qs.get("end", "9999")])
    if mc and m == "PATCH":
        for e in STATE["cal"]:
            if e["id"] == int(mc.group(1)): e.update(json.loads(route.request.post_data or "{}"))
        return j({"id": int(mc.group(1))})
    if mc and m == "DELETE": STATE["cal"] = [e for e in STATE["cal"] if e["id"] != int(mc.group(1))]; return route.fulfill(status=204)
    if p == "/history": return j({"entries": [{"date": "2026-12-01", "outfit_id": 1, "outfit": SAVED[0], "repeat_of": None, "recent_items": []}], "rotation": {"not_worn_recently": items()[:3]}})
    if p == "/insights": return j({"total": 8, "worn_30d": 5, "dormant_60d": 2, "never_worn": 1, "cost_per_wear": [], "colours": [["navy", 2], ["white", 2], ["black", 2]], "gaps": [], "duplicates": []})
    if p == "/editorial": return j({"versatile": [], "colours_to_try": [], "one_piece_ways": None, "week_edit": []})
    return j({})

def main():
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        sizes = {"phone": (390, 844, 2), "tablet": (820, 1180, 1), "desktop": (1440, 900, 1), "wide": (1920, 1080, 1)}
        shots = {  # name -> (signed_in, hash)
            "landing": (False, "#/welcome"), "login": (False, "#/login"), "register": (False, "#/register"), "forgot": (False, "#/forgot"),
            "home": (True, "#/"), "wardrobe": (True, "#/wardrobe"), "add": (True, "#/add"), "planner": (True, "#/planner"), "profile": (True, "#/settings"), "ask": (True, "#/ask"), "settings": (True, "#/settings"), "profile2": (True, "#/profile"), "item": (True, "#/item/1"), "discover": (True, "#/discover"), "collections": (True, "#/collections"),
            "faceoff": (True, "#/faceoff"), "refresh": (True, "#/refresh"), "diary": (True, "#/diary"), "log": (True, "#/log"), "extract": (True, "#/extract"), "help": (True, "#/help"), "privacy": (True, "#/privacy"),
            "outfits": (True, "#/outfits"), "outfit": (True, "#/outfit/1"), "memory": (True, "#/memory"), "learn": (True, "#/learn"), "start": (True, "#/start?replay=1"),
        }
        for name, (signed, h) in shots.items():
            if WANT and name not in WANT: continue
            for sz, (w, ht, dpr) in sizes.items():
                ctx = b.new_context(viewport={"width": w, "height": ht}, device_scale_factor=dpr, reduced_motion="reduce", service_workers="block")
                pg = ctx.new_page(); errs = []
                pg.on("pageerror", lambda e: errs.append(str(e)))
                pg.on("console", lambda m: errs.append(m.text) if m.type == "error" and "Failed to load resource" not in m.text else None)
                pg.route("**/api/**", (lambda s: (lambda r: api(r, s)))(signed))
                pg.route("**/mock/*.svg", lambda r: r.fulfill(content_type="image/svg+xml", body=svg(*[(x[3], x[4]) for x in ITEMS][int(re.search(r"(\d+)\.svg", r.request.url).group(1))])))
                pg.route("**/media/**", lambda r: r.fulfill(status=404, body=""))
                pg.goto(f"http://127.0.0.1:{port}/index.html{h}"); pg.wait_for_timeout(1200)
                pg.evaluate("sessionStorage.setItem('oftly.opened','1')")
                pg.screenshot(path=str(OUT / f"{name}-{sz}.png"), full_page=True)
                hs = pg.evaluate("document.documentElement.scrollWidth > document.documentElement.clientWidth"); errs.append("auth=" + str(pg.evaluate("document.body.dataset.auth")))
                print(name, sz, "HSCROLL" if hs else "ok", errs[:3])
                ctx.close()
        b.close()
main()
