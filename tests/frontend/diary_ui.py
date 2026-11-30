"""Outfit diary (month view) in a real browser against the REAL style_memory / put_prefs route functions and real SQLite."""
import functools, http.server, io, json, os, sys, tempfile, threading
from pathlib import Path
from PIL import Image, ImageDraw
from playwright.sync_api import sync_playwright
sys.path.insert(0, str(Path(__file__).parent)); sys.path.insert(0, str(Path(__file__).parents[1]))
ROOT = Path(__file__).resolve().parents[2]
passes, fails = [], []
def check(c, l, d=""): (passes if c else fails).append(l if c else f"{l} {d}")
import onnx_synth
from mock_backend import MockBackend
PROTO = {"background": (1, 1, 1), "face": (1, .8, .6), "shirt": (1, 0, 0), "pants": (0, 0, 1), "shoe": (0, 1, 0), "watch": (0, 0, 0), "bag": (1, 1, 0)}
RGB = {k: tuple(round(v * 255) for v in p) for k, p in PROTO.items()}; L = list(PROTO)
CFG = {"labels": L, "size": 64, "groups": {"shirt": {"key": "top", "category": "tshirts", "name": "Shirt"}, "pants": {"key": "pants", "category": "pants", "name": "Trousers"},
       "shoe": {"key": "shoes", "category": "shoes", "name": "Shoes"}, "watch": {"key": "watch", "category": "watches", "name": "Watch"}, "bag": {"key": "bag", "category": "bags", "name": "Handbag"}}}
def photo(parts, shift=0, round_=False):
    im = Image.new("RGB", (256, 384), RGB["background"]); d = ImageDraw.Draw(im); s = shift
    d.ellipse((100 + s, 20, 156 + s, 80), fill=RGB["face"])
    box = {"shirt": (80 + s, 90, 176 + s, 190), "pants": (90 + s, 190, 166 + s, 310), "shoe": (84 + s, 320, 172 + s, 350), "watch": (46 + s, 140, 78 + s, 184), "bag": (190 + s, 200, 240 + s, 250)}
    for p in parts: (d.ellipse if round_ and p in ("shirt", "pants") else d.rectangle)(box[p], fill=RGB[p])
    b = io.BytesIO(); im.save(b, "PNG"); return b.getvalue()
def files(*specs): return [{"name": f"p{i}.png", "mimeType": "image/png", "buffer": photo(*sp)} for i, sp in enumerate(specs)]
def settle(p): p.wait_for_timeout(900)
def ready(p): p.wait_for_function("(() => { const m = document.querySelector('main'); return m && !m.hasAttribute('aria-busy') && m.innerText.trim().length > 10 && !m.querySelector('.skeleton'); })()", timeout=15000)
class Q(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Q, directory=str(ROOT / "frontend"))); threading.Thread(target=srv.serve_forever, daemon=True).start()
base = f"http://127.0.0.1:{srv.server_address[1]}"
tmp = Path(tempfile.mkdtemp()); (tmp / "m.onnx").write_bytes(onnx_synth.build_seg([PROTO[k] for k in L], size=64)); (tmp / "l.json").write_text(json.dumps(CFG))
from app import outfit_extract as extract
def ctx(b, be):
    c = b.new_context(viewport={"width": 390, "height": 844}, has_touch=True, color_scheme="light"); c.route("**/api/**", be.handle); c.route("**/media/**", be.handle)
    c.add_init_script("try{sessionStorage.setItem('oftly.opened','1')}catch(e){}"); return c



from datetime import date, timedelta
with sync_playwright() as pw:
    b = pw.chromium.launch(); errs = []
    be = MockBackend(); be.real_diary = True
    os.environ["OFTLY_SEGMENTER_MODEL"] = str(tmp / "m.onnx"); os.environ["OFTLY_SEGMENTER_LABELS"] = str(tmp / "l.json"); extract.reset_cache()
    c = ctx(b, be); p = c.new_page(); p.on("pageerror", lambda e: errs.append(str(e)))
    with be._db() as cc:
        ids = []
        for nm, cat, col in (("Blue shirt", "shirts", "blue"), ("Grey pants", "pants", "grey"), ("Black shoes", "shoes", "black")):
            ids.append(cc.execute("INSERT INTO items(name,category,primary_color) VALUES(?,?,?)", (nm, cat, col)).lastrowid)
        oid = cc.execute("INSERT INTO outfits(name) VALUES('Office look')", ()).lastrowid
        for i in ids: cc.execute("INSERT INTO outfit_items(outfit_id,item_id) VALUES(?,?)", (oid, i))
    today = date.today(); yday = today - timedelta(days=1) if today.day > 1 else today
    p.goto(base + "/#/profile"); ready(p)
    check(p.locator("a[href='#/diary']").count() >= 1, "Profile links to the Outfit diary")
    p.goto(base + "/#/diary"); ready(p)
    check(p.locator(".dy-day").count() >= 28 and p.locator(".dy-day.today").count() == 1, "month grid with today marked")
    check("No outfit recorded" in p.inner_text("#dyday") or "Nothing" in p.inner_text("#dyday"), "empty day says so honestly")
    # record a saved outfit for an earlier day this month
    target = (today.replace(day=1)).isoformat() if today.day > 1 else today.isoformat()
    p.click(f".dy-day[data-date='{target}']"); settle(p)
    p.click("#dypick"); p.wait_for_selector(".dy-use"); p.click(".dy-use"); settle(p)
    check("Office look" in p.inner_text("#dyday") and "worn" in p.inner_text("#dyday").lower(), "saved outfit recorded against the chosen date", p.inner_text("#dyday"))
    check(p.locator(f".dy-day[data-date='{target}'].has").count() == 1 and p.locator(f".dy-day[data-date='{target}'] .dy-img").count() == 1, "the calendar cell now shows that day's outfit")
    p.click("#dypick"); p.wait_for_selector(".dy-use"); p.click(".dy-use"); settle(p)
    check(p.locator(".dy-entry").count() == 1, "recording the same outfit twice for one day gives one entry")
    # revisit: reload the page and open the date again
    p.reload(); ready(p); p.click(f".dy-day[data-date='{target}']"); settle(p)
    check(p.locator(".dy-entry .minis a").count() == 3 and "Office look" in p.inner_text("#dyday"), "revisiting the date shows exactly the garments worn")
    # add by photo link pre-fills the date
    check(p.locator("a:has-text('Add a photo')").get_attribute("href") == f"#/log?date={target}", "photo link carries the date")
    p.click("a:has-text('Add a photo')"); ready(p)
    check(p.input_value("#lgd") == target, "log page opens on that date")
    p.goto(base + "/#/diary"); ready(p); p.click(f".dy-day[data-date='{target}']"); settle(p)
    # keyboard: day buttons are real buttons reachable by Tab
    check(p.evaluate("document.querySelector('.dy-day').tagName") == "BUTTON", "days are buttons (keyboard and screen-reader operable)")
    # removal keeps garments and saved outfit
    p.on("dialog", lambda d: d.accept()); p.click(".dy-del"); settle(p)
    with be._db() as cc:
        check(cc.execute("SELECT COUNT(*) FROM calendar").fetchone()[0] == 0 and cc.execute("SELECT COUNT(*) FROM items").fetchone()[0] == 3 and cc.execute("SELECT COUNT(*) FROM outfits").fetchone()[0] == 1, "removing the entry leaves garments and the saved outfit untouched")
    # navigation between months; future day offers planning, not 'worn'
    p.click("#dynext"); ready(p); settle(p)
    check(p.locator(".dy-day").count() >= 28 and "Add a photo" not in p.inner_text("#dyday"), "next month opens; a future day cannot be logged as worn")
    check(not errs, "no page errors", errs[:3])
    c.close(); b.close()
print(f"{len(passes)} passed, {len(fails)} failed")
for f in fails: print("FAIL:", f)
sys.exit(1 if fails else 0)
