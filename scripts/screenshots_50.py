"""Takes the web app screenshots for docs/screenshots and measures how long the Clothes stand takes to render 300 garments, in headless Chromium
against the REAL route functions and a real SQLite file (tests/frontend/mock_backend.py with real_wardrobe). The photographs are GENERATED
solid-colour placeholders (no real user photos exist here), so the screenshots show layout, not photography. Usage: python3 scripts/screenshots_50.py"""
import functools, http.server, io, json, sys, threading, time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests" / "frontend")); sys.path.insert(0, str(ROOT / "tests"))
from PIL import Image, ImageDraw  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

from mock_backend import MockBackend  # noqa: E402

OUT = ROOT / "docs" / "screenshots"
class Q(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Q, directory=str(ROOT / "frontend"))); threading.Thread(target=srv.serve_forever, daemon=True).start()
base = f"http://127.0.0.1:{srv.server_address[1]}"


def png(rgb, shape):
    im = Image.new("RGB", (300, 400), (243, 238, 228)); d = ImageDraw.Draw(im)
    if shape == "top": d.polygon([(70, 90), (110, 70), (190, 70), (230, 90), (260, 170), (225, 185), (215, 150), (215, 330), (85, 330), (85, 150), (75, 185), (40, 170)], fill=rgb)
    elif shape == "bottom": d.polygon([(90, 60), (210, 60), (225, 340), (160, 340), (150, 160), (140, 340), (75, 340)], fill=rgb)
    elif shape == "shoe": d.rounded_rectangle([50, 220, 250, 290], 25, fill=rgb); d.rectangle([50, 280, 250, 300], fill=(40, 40, 40))
    else: d.ellipse([100, 140, 200, 240], outline=rgb, width=14); d.rectangle([140, 90, 160, 140], fill=rgb)
    b = io.BytesIO(); im.save(b, "PNG"); return b.getvalue()


WARD = [("White linen shirt", "shirts", "white", (250, 250, 248), "top"), ("Navy T-shirt", "tshirts", "navy", (40, 60, 110), "top"), ("Denim jacket", "jackets", "blue", (90, 120, 170), "top"),
        ("Camel coat", "coats", "camel", (190, 150, 100), "top"), ("Black trousers", "pants", "black", (35, 35, 38), "bottom"), ("Grey chinos", "pants", "grey", (140, 140, 145), "bottom"),
        ("White sneakers", "sneakers", "white", (245, 245, 245), "shoe"), ("Brown boots", "boots", "brown", (110, 70, 45), "shoe"), ("Black formal shoes", "formal_shoes", "black", (30, 30, 30), "shoe"),
        ("Steel watch", "watches", "silver", (150, 150, 160), "acc"), ("Tan belt", "belts", "tan", (170, 120, 70), "acc"), ("Leather tote", "bags", "brown", (120, 80, 50), "acc")]


def seed(be, many=0):
    import app.images as im
    with be._db() as cc:
        ids = {}
        for n, cat, col, rgb, shape in WARD:
            name = im.save_upload(png(rgb, shape))[0]
            ids[n] = cc.execute("INSERT INTO items(name,category,primary_color,image) VALUES(?,?,?,?)", (n, cat, col, name)).lastrowid
        if many:
            name = im.save_upload(png((120, 120, 200), "top"))[0]
            for i in range(many):
                cc.execute("INSERT INTO items(name,category,primary_color,image) VALUES(?,?,?,?)", (f"Extra shirt {i}", ["shirts", "tshirts", "jackets", "pants"][i % 4], "blue", name))
    return ids


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        for w, h, tag in ((390, 844, "phone"), (1280, 860, "desktop")):
            be = MockBackend(); be.real_wardrobe = True; ids = seed(be)
            c = b.new_context(viewport={"width": w, "height": h}, device_scale_factor=2 if w < 500 else 1); c.route("**/api/**", be.handle); c.route("**/media/**", be.handle)
            c.add_init_script("try{sessionStorage.setItem('oftly.opened','1')}catch(e){}")
            p = c.new_page(); p.goto(base + "/#/"); p.wait_for_timeout(800)
            def post(path, body): return p.evaluate("([u,b]) => fetch(u,{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify(b)}).then(r=>r.json())", [path, body])
            o = post("/api/outfits", {"name": "Smart casual", "item_ids": [ids["White linen shirt"], ids["Black trousers"], ids["Black formal shoes"]]})
            post(f"/api/outfits/{o['id']}/wear", {})
            post("/api/outfits", {"name": "Weekend", "item_ids": [ids["Navy T-shirt"], ids["Grey chinos"], ids["White sneakers"]]})
            for route, name in (("", "home"), ("stand", "clothes-stand"), ("rack", "shoe-rack"), ("accessories", "accessories"), (f"hanger/{ids['White linen shirt']}", "hanger-view"), ("diary", "diary"), ("add", "add-garment")):
                p.goto(base + "/#/" + route); p.reload(); p.wait_for_function("(e) => document.body.dataset.page === e && document.querySelector('main') && !document.querySelector('main').hasAttribute('aria-busy')", arg={"": "today", "diary": "diary", "add": "add"}.get(route.split("/")[0], "item" if route.startswith("hanger") else "wardrobe"), timeout=15000); p.wait_for_timeout(1200)   # reload: a same-hash goto would not redraw the page
                p.screenshot(path=str(OUT / f"web-{tag}-{name}.png"), full_page=(name == "hanger-view"))
            c.close()
        # render time of the Clothes stand with 300 garments (headless software rendering; indicative only)
        be = MockBackend(); be.real_wardrobe = True; seed(be, many=288)
        c = b.new_context(viewport={"width": 390, "height": 844}); c.route("**/api/**", be.handle); c.route("**/media/**", be.handle)
        c.add_init_script("try{sessionStorage.setItem('oftly.opened','1')}catch(e){}")
        p = c.new_page(); p.goto(base + "/#/"); p.wait_for_timeout(800)
        a = time.perf_counter(); p.goto(base + "/#/stand"); p.reload(); p.wait_for_function("document.querySelectorAll('.hrail .hanger, .hrail a').length >= 100", timeout=30000)
        ms = (time.perf_counter() - a) * 1000
        n = p.evaluate("document.querySelectorAll('.hrail a').length"); nodes = p.evaluate("document.querySelectorAll('*').length")
        print(json.dumps({"clothes_in_dom": n, "dom_nodes": nodes, "stand_reload_to_rendered_ms": round(ms)}))
        b.close()


main()
