"""Smart Outfit Logger + weekly tracker in a real browser. The mock API runs the REAL outfit_log.py and the real main.py route functions (real Pillow, SQLite, onnxruntime)
with a SYNTHETIC colour segmenter: this proves the screens and the plumbing. It does NOT prove a real model recognises real clothing."""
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

def edge_shirt():
    im = Image.new("RGB", (256, 384), RGB["background"]); d = ImageDraw.Draw(im)
    d.rectangle((0, 90, 96, 190), fill=RGB["shirt"]); d.rectangle((90, 190, 166, 310), fill=RGB["pants"]); d.rectangle((84, 320, 172, 350), fill=RGB["shoe"])
    b = io.BytesIO(); im.save(b, "PNG"); return b.getvalue()
def up(name, buf, mime="image/png"): return {"name": name, "mimeType": mime, "buffer": buf}
with sync_playwright() as pw:
    b = pw.chromium.launch(); errs = []
    # ---- no model: honest and disabled
    os.environ.pop("OFTLY_SEGMENTER_MODEL", None); extract.reset_cache()
    be = MockBackend(items=[dict(name="Old tee", category="tshirts", primary_color="white")]); c = ctx(b, be); p = c.new_page(); p.on("pageerror", lambda e: errs.append(str(e)))
    p.goto(base + "/#/log"); ready(p)
    check("No outfit-segmentation model" in p.inner_text("#lgnote") and p.is_disabled("#lggo"), "without a model the page says so and logging is disabled")
    p.set_input_files("#lgf", [up("a.png", photo(["shirt", "pants", "shoe"]))]); settle(p)
    check(p.is_disabled("#lggo"), "even with a photo chosen, logging stays disabled without a model")
    c.close()
    # ---- with a synthetic model
    os.environ["OFTLY_SEGMENTER_MODEL"] = str(tmp / "m.onnx"); os.environ["OFTLY_SEGMENTER_LABELS"] = str(tmp / "l.json"); extract.reset_cache()
    be = MockBackend(items=[dict(name="Old tee", category="tshirts", primary_color="white")]); c = ctx(b, be); p = c.new_page(); p.on("pageerror", lambda e: errs.append(str(e)))
    p.goto(base + "/#/"); ready(p)
    check(p.locator("a.lg-cta:has-text('Log Today')").count() == 1, "Today page has a Log Today's Outfit button")
    p.click("a.lg-cta"); ready(p)
    check(p.url.endswith("#/log") and p.is_disabled("#lggo") and p.get_attribute("#lgc", "capture") == "environment", "button opens the log page; Log disabled until a photo exists; camera capture offered")
    p.set_input_files("#lgf", [up("a.txt", b"hello", "text/plain")]); settle(p)
    check("Only JPG, JPEG or PNG" in p.inner_text("#lgmsg") and p.is_disabled("#lggo"), "unsupported file refused with a reason", (p.inner_text("#lgmsg"), p.is_disabled("#lggo")))
    p.set_input_files("#lgf", [up("o.png", photo(["shirt", "pants", "shoe"]))]); settle(p)
    check(p.locator("#lgp img").count() == 1 and not p.is_disabled("#lggo") and p.get_attribute("#lgd", "max") != "", "photo previewed; date limited to today at most")
    p.click("#lggo"); p.wait_for_selector(".lg-list", timeout=30000)
    t = p.inner_text("main")
    check("Recorded as worn." in t and t.count("New") >= 3, "automatic: recorded as worn with 3 new garments", t[:300])
    check(p.locator(".gal3 .exc").count() == 3 and p.locator(".gal3 img").count() == 3, "three individual garment cards with their own images")
    check(p.locator("img.lg-photo").get_attribute("src").startswith("/api/log-outfit/") and "logged at" in t, "private photo shown from the authenticated route, date and time shown")
    with be._db() as cc:
        n_items = cc.execute("SELECT COUNT(*) FROM items").fetchone()[0]; cats = sorted(r[0] for r in cc.execute("SELECT category FROM items WHERE name!='Old tee'"))
        cal = cc.execute("SELECT worn,worn_at,date FROM calendar").fetchall()
    check(n_items == 4 and cats == ["pants", "shoes", "tshirts"], "closet has the old tee plus three separate garments", (n_items, cats))
    check(len(cal) == 1 and cal[0][0] == 1 and cal[0][1] and cal[0][2] == __import__("datetime").date.today().isoformat(), "worn calendar entry with date and time was written")
    # repeat submission
    p.click("a:has-text('Log another')"); ready(p)
    p.set_input_files("#lgf", [up("o.png", photo(["shirt", "pants", "shoe"]))]); settle(p); p.click("#lggo"); p.wait_for_selector(".lg-list", timeout=30000)
    check("already logged" in p.inner_text("main") and be._db().__enter__().execute("SELECT COUNT(*) FROM items").fetchone()[0] == 4, "same photo again: told it is already logged, nothing duplicated")
    # planner tracker
    p.goto(base + "/#/planner"); ready(p)
    check(p.locator(".wk .wk-day").count() == 7 and "Wear tracker" in p.inner_text("main"), "Planner shows the weekly Wear tracker")
    check(p.locator(".wk-entry:has-text('from photo')").count() == 1 and p.locator(".wk-freq tbody tr").count() == 3, "today's photo-logged outfit and per-garment frequency shown")
    check(p.locator("a.btn:has-text('Log today')").count() == 1, "Planner has a Log today's outfit button")
    p.click(".wk-entry a >> nth=0"); ready(p)
    p.wait_for_function("location.hash.startsWith('#/outfit/') && document.body.dataset.page === 'outfit' && document.querySelectorAll('main img').length >= 3", timeout=8000)
    check("/outfit/" in p.url and p.locator("main img").count() >= 3, "a past outfit opens and its garments can be inspected", (p.url, p.locator("main img").count(), p.inner_text("main")[:200]))
    # undo
    p.goto(base + "/#/planner"); ready(p); p.click(".wk-entry a:has-text('Worn')"); ready(p)
    p.goto(base + "/#/log?id=1"); ready(p); p.on("dialog", lambda d: d.accept()); p.click("#lgundo"); p.wait_for_function("location.hash === '#/planner'", timeout=8000); ready(p)
    with be._db() as cc:
        check(cc.execute("SELECT COUNT(*) FROM items").fetchone()[0] == 1 and cc.execute("SELECT COUNT(*) FROM calendar").fetchone()[0] == 0, "undo removes the log's calendar entry and the garments it created, keeps the old tee")
    # partly visible garment -> needs confirmation, nothing saved yet
    p.goto(base + "/#/log"); ready(p); p.set_input_files("#lgf", [up("e.png", edge_shirt())]); settle(p); p.click("#lggo"); p.wait_for_selector(".lg-card", timeout=30000)
    check("A few things need your OK" in p.inner_text("main") and p.locator(".lg-card.review").count() == 1, "uncertain garment is put to the person")
    with be._db() as cc:
        check(cc.execute("SELECT COUNT(*) FROM items").fetchone()[0] == 1 and cc.execute("SELECT COUNT(*) FROM calendar").fetchone()[0] == 0, "nothing was saved while waiting")
    p.click("#lgok"); settle(p)
    check("Choose what to do" in p.inner_text("#lgmsg"), "confirming without choosing is refused with guidance")
    p.check("input[value='new']"); p.click("#lgok"); p.wait_for_selector(".lg-list", timeout=30000)
    check("Recorded as worn." in p.inner_text("main"), "after the person confirms, the outfit is recorded")
    # correction
    p.click("#lgfix"); p.wait_for_selector(".lgk", timeout=8000)
    check(p.locator(".lgk").count() == 3 and p.get_attribute("#lgfix", "aria-expanded") == "true", "correction panel lists the garments")
    p.locator(".lgk").first.uncheck(); p.select_option("#lgadd", label="Old tee"); p.click("#lgsave"); settle(p)
    check("Old tee" in p.inner_text(".gal3"), "a correction replaces a garment with one from the closet")
    # Style Me intact
    p.goto(base + "/#/looks?occasion=work"); ready(p); settle(p)
    check(p.locator("main").inner_text().strip() != "" and not errs, "Style Me still renders after logging", errs[:2])
    check(not errs, "no page errors", errs[:3])
    c.close(); b.close()
print(f"{len(passes)} passed, {len(fails)} failed")
for f in fails: print("FAIL:", f)
sys.exit(1 if fails else 0)
