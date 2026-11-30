"""5.1 interactive 3D clothes rail in a real browser (Chromium) against real item routes and SQLite: toggle, keyboard, drag, wheel, tap, windowing for a large wardrobe,
reduced motion, no gradients, graceful fallback when CSS 3D is unavailable. NOT proof of performance on a phone or of Safari rendering."""
import colorsys, functools, http.server, io, os, sys, threading
from pathlib import Path
from PIL import Image
from playwright.sync_api import sync_playwright
sys.path.insert(0, str(Path(__file__).parent)); sys.path.insert(0, str(Path(__file__).parents[1]))
ROOT = Path(__file__).resolve().parents[2]
passes, fails = [], []
def check(c, l, d=""): (passes if c else fails).append(l if c else f"{l} {d}")
from mock_backend import MockBackend
from app import config
def ready(p): p.wait_for_function("(() => { const m = document.querySelector('main'); return m && !m.hasAttribute('aria-busy') && m.innerText.trim().length > 10 && !m.querySelector('.skeleton'); })()", timeout=15000); p.wait_for_timeout(300)
class Q(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Q, directory=str(ROOT / "frontend"))); threading.Thread(target=srv.serve_forever, daemon=True).start()
base = f"http://127.0.0.1:{srv.server_address[1]}"
CATS = ["shirts", "tshirts", "jackets", "coats", "dresses", "pants", "skirts", "traditional"]
N = 60
items = [{"name": f"Garment {i:02d}", "category": CATS[i % len(CATS)], "primary_color": ["navy", "white", "black", "olive", "camel"][i % 5]} for i in range(N)]
be = MockBackend(items=items); be.real_wardrobe = True
with be._db() as c:                                     # give every garment a real photograph on disk
    for r in c.execute("SELECT id FROM items").fetchall():
        rgb = tuple(int(255 * x) for x in colorsys.hls_to_rgb((r[0] * 0.13) % 1, 0.55, 0.45)); buf = io.BytesIO(); Image.new("RGB", (300, 400), rgb).save(buf, "JPEG")
        name = f"g{r[0]}.jpg"; (config.media_dir() / name).write_bytes(buf.getvalue()); c.execute("UPDATE items SET image=? WHERE id=?", (name, r[0]))
def newctx(b, **kw):
    c = b.new_context(**kw); c.route("**/api/**", be.handle); c.route("**/media/**", be.handle)
    c.add_init_script("try{sessionStorage.setItem('oftly.opened','1')}catch(e){}"); return c
def info(p): return p.inner_text(".r3d-info")

with sync_playwright() as pw:
    b = pw.chromium.launch(); errs = []
    c = newctx(b, viewport={"width": 390, "height": 844}, has_touch=True)
    p = c.new_page(); p.on("pageerror", lambda e: errs.append(str(e)))
    p.goto(base + "/#/stand"); ready(p)
    check(p.locator("#wview").count() == 1 and p.inner_text("#wview") == "3D rail", "the 3D rail toggle is offered on the clothes stand")
    check(p.locator("#wview").get_attribute("aria-pressed") == "false" and p.locator(".r3d").count() == 0, "the grouped list is the default")
    p.click("#wview"); p.wait_for_selector(".r3d .r3d-item", timeout=8000); p.wait_for_timeout(600)
    check(p.inner_text("#wview") == "Grouped list" and p.locator("#wview").get_attribute("aria-pressed") == "true", "toggle reflects the state")
    n = p.locator(".r3d-item").count()
    check(0 < n <= 19, f"only the garments near the front are in the DOM ({n} of {N})")
    check("1 of 60" in info(p), "info shows position", info(p))
    check(p.locator(".r3d-item.front").count() == 1 and p.locator(".r3d-item img").first.evaluate("i => i.complete && i.naturalWidth > 0"), "one garment is in front and its photograph loaded")
    check(p.evaluate("getComputedStyle(document.querySelector('.r3d')).perspective") != "none", "the scene has real perspective")
    check(p.locator(".r3d-item").first.evaluate("e => getComputedStyle(e).transform").startswith("matrix3d"), "garments are placed in 3D (matrix3d)")
    p.focus(".r3d"); p.keyboard.press("ArrowRight"); p.wait_for_timeout(900)
    check("2 of 60" in info(p), "ArrowRight moves along the rail", info(p))
    for _ in range(5): p.keyboard.press("ArrowRight")
    p.wait_for_timeout(1500)
    check("7 of 60" in info(p), "repeated arrows keep up", info(p))
    p.keyboard.press("End"); p.wait_for_timeout(1500)
    check("60 of 60" in info(p) and p.locator(".r3d-item").count() <= 19, "End reaches the last garment and the window follows", info(p))
    p.keyboard.press("ArrowRight"); p.wait_for_timeout(400)
    check("60 of 60" in info(p), "cannot go past the end")
    p.keyboard.press("Home"); p.wait_for_timeout(1500)
    check("1 of 60" in info(p), "Home returns to the first")
    # drag (pointer) with a real mouse
    box = p.locator(".r3d").bounding_box()
    cx, cy = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
    c2 = newctx(b, viewport={"width": 1100, "height": 800}); q2 = c2.new_page(); q2.on("pageerror", lambda e: errs.append(str(e)))
    q2.goto(base + "/#/stand"); ready(q2); q2.click("#wview"); q2.wait_for_selector(".r3d-item"); q2.wait_for_timeout(500)
    bx = q2.locator(".r3d").bounding_box(); x0, y0 = bx["x"] + bx["width"] / 2, bx["y"] + 200
    q2.mouse.move(x0, y0); q2.mouse.down(); q2.mouse.move(x0 - 160, y0, steps=8); q2.mouse.move(x0 - 320, y0, steps=8); q2.mouse.up(); q2.wait_for_timeout(1500)
    check(any(f"{k} of 60" in info(q2) for k in (3, 4)), "dragging the rail slides it", info(q2))
    before = info(q2)
    q2.mouse.wheel(0, 120); q2.wait_for_timeout(1200)
    check(info(q2) != before, "the wheel moves one garment along", info(q2))
    q2.screenshot(path="/tmp/rail3d_desktop.png")
    # tapping a side garment brings it to the front; tapping the front garment opens it
    side = q2.locator(".r3d-item:not(.front)").nth(0); i_side = int(side.get_attribute("data-i"))
    side.dispatch_event("click"); q2.wait_for_timeout(1200)
    check(f"{i_side + 1} of 60" in info(q2), "tapping a side garment brings it to the front", info(q2))
    front = q2.locator(".r3d-item.front"); gid = be and None
    front.dispatch_event("click"); q2.wait_for_function("location.hash.startsWith('#/hanger/')", timeout=8000); ready(q2)
    check(q2.locator("h1").count() >= 1 and "Garment" in q2.inner_text("main"), "tapping the front garment opens its hanger view")
    q2.go_back(); ready(q2)
    check(q2.locator(".r3d").count() == 1, "the 3D view is remembered when coming back")      # localStorage
    q2.keyboard.press("Tab")
    # no gradients on the scene; mobile screenshot
    p.screenshot(path="/tmp/rail3d_mobile.png")
    g = p.evaluate("[...document.querySelectorAll('.r3d, .r3d *')].some(e => /gradient/.test(getComputedStyle(e).backgroundImage))")
    check(not g, "no gradients in the scene")
    check(p.evaluate("document.documentElement.scrollWidth <= innerWidth"), "no horizontal overflow on a phone")
    # back to the list
    p.click("#wview"); p.wait_for_selector(".hrail", timeout=8000)
    check(p.locator(".r3d").count() == 0, "toggling back shows the grouped list again")
    # reduced motion: still works, instantly
    c3 = newctx(b, viewport={"width": 390, "height": 844}, reduced_motion="reduce"); p3 = c3.new_page(); p3.on("pageerror", lambda e: errs.append(str(e)))
    p3.goto(base + "/#/stand"); ready(p3); p3.click("#wview"); p3.wait_for_selector(".r3d-item"); p3.focus(".r3d"); p3.keyboard.press("ArrowRight"); p3.wait_for_timeout(150)
    check("2 of 60" in info(p3), "reduced motion: moves at once", info(p3))
    check(p3.evaluate("getComputedStyle(document.querySelector('.r3d-item.front')).animationName") == "none", "reduced motion: no sway animation")
    # no CSS 3D: the toggle is not offered and the list stays
    c4 = newctx(b, viewport={"width": 390, "height": 844}); c4.add_init_script("const s=CSS.supports.bind(CSS); CSS.supports=(a,b)=>a==='transform-style'?false:s(a,b);")
    p4 = c4.new_page(); p4.on("pageerror", lambda e: errs.append(str(e)))
    p4.goto(base + "/#/stand"); ready(p4)
    check(p4.locator("#wview").count() == 0 and p4.locator(".hrail").count() > 0, "without CSS 3D the grouped list is shown and no dead toggle")
    check(p.evaluate("[OFTLYW.perWear({price: 90, wear_count: 4}), OFTLYW.perWear({price: 90, wear_count: 0}), OFTLYW.perWear({wear_count: 3}), OFTLYW.perWear({price: 0, wear_count: 3})]") == ["22.50", "", "", ""], "price per wear needs a price and at least one wear")
    check(not errs, "no page errors", errs)
    b.close()
print(f"rail3d_ui: {len(passes)} passed, {len(fails)} failed")
for f in fails: print("FAIL", f)
sys.exit(1 if fails else 0)
