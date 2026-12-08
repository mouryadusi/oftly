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

def api(route, signed_in):
    u = route.request.url; p = re.sub(r"^.*?/api", "", u).split("?")[0]; m = route.request.method
    def j(x, s=200): route.fulfill(status=s, content_type="application/json", body=json.dumps(x))
    if p == "/auth/config": return j({"demo_enabled": False, "invite_required": False, "recovery_available": True})
    if p == "/auth/me": return j({"email": "test@example.com", "age_needed": False}) if signed_in else j({"detail": "no"}, 401)
    if p == "/categories": return j(CATS)
    if p == "/preferences": return j({"preferred_name": "Maya", "walkthrough_done": True, "use_weather": False, "city": "Dubai"})
    if p == "/summary": return j({"total": len(ITEMS)})
    if p.startswith("/items") and p != "/items": return j(items()[0])
    if p == "/items": return j({"items": items(), "total": len(ITEMS), "page": 1, "pages": 1})
    if p == "/facets": return j({"colors": ["black", "white"], "brands": []})
    if p == "/outfits": return j([])
    if p == "/insights": return j({"total": 8, "worn_30d": 5, "dormant_60d": 2, "never_worn": 1, "cost_per_wear": [], "colours": [["navy", 2], ["white", 2], ["black", 2]], "gaps": [], "duplicates": []})
    if p == "/editorial": return j({"versatile": [], "colours_to_try": [], "one_piece_ways": None, "week_edit": []})
    return j({})

def main():
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        sizes = {"phone": (390, 844, 2), "tablet": (820, 1180, 1), "desktop": (1440, 900, 1), "wide": (1920, 1080, 1)}
        shots = {  # name -> (signed_in, hash)
            "landing": (False, "#/welcome"), "login": (False, "#/login"), "register": (False, "#/register"), "forgot": (False, "#/forgot"),
            "home": (True, "#/"), "wardrobe": (True, "#/wardrobe"), "add": (True, "#/add"), "planner": (True, "#/planner"), "profile": (True, "#/settings"), "ask": (True, "#/ask"),
        }
        for name, (signed, h) in shots.items():
            if WANT and name not in WANT: continue
            for sz, (w, ht, dpr) in sizes.items():
                ctx = b.new_context(viewport={"width": w, "height": ht}, device_scale_factor=dpr, reduced_motion="reduce")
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
