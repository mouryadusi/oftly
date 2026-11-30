"""Outfit Extractor page in a real browser. The mock API runs the REAL extract.py (real Pillow, real SQLite, real onnxruntime) with a SYNTHETIC colour segmenter:
this proves upload -> extract -> transparent PNGs -> saved -> Closet. It does NOT prove a real model recognises real clothing."""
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
with sync_playwright() as pw:
    b = pw.chromium.launch(); errs = []
    # ---- no model configured: honest, nothing can be extracted
    os.environ.pop("OFTLY_SEGMENTER_MODEL", None); extract.reset_cache()
    be = MockBackend(items=[dict(name="Old tee", category="tshirts", primary_color="white")]); c = ctx(b, be); p = c.new_page(); p.on("pageerror", lambda e: errs.append(str(e)))
    p.goto(base + "/#/extract"); ready(p)
    check("No outfit-segmentation model" in p.inner_text("#exnote") and p.is_disabled("#exgo"), "without a model the page says so and Extract is disabled")
    c.close()
    # ---- with a (synthetic) model
    os.environ["OFTLY_SEGMENTER_MODEL"] = str(tmp / "m.onnx"); os.environ["OFTLY_SEGMENTER_LABELS"] = str(tmp / "l.json"); extract.reset_cache()
    be = MockBackend(items=[dict(name="Old tee", category="tshirts", primary_color="white")]); c = ctx(b, be); p = c.new_page(); p.on("pageerror", lambda e: errs.append(str(e)))
    p.goto(base + "/#/wardrobe"); ready(p)
    check(p.inner_text("main h1").strip() == "My Closet" and p.locator(".gal3 .gcard").count() == 1, "closet starts with the one existing item")
    p.goto(base + "/#/add"); ready(p); p.click("a:has-text('Extract items from an outfit photo')"); ready(p)
    check(p.is_disabled("#exgo") and p.get_attribute("#exc", "capture") == "environment" and "image/jpeg,image/png" == p.get_attribute("#exf", "accept"), "Extract disabled until a photo is chosen; camera capture and JPG/PNG accept present")
    p.set_input_files("#exf", files((["shirt", "pants", "shoe"], 0)))
    check(p.locator(".ex-th img").count() == 1 and not p.is_disabled("#exgo"), "photo preview shown before processing")
    p.set_input_files("#exf", [{"name": "a.txt", "mimeType": "text/plain", "buffer": b"hello"}])
    check("only JPG, JPEG or PNG" in p.inner_text("#exmsg") and p.locator(".ex-th").count() == 1, "unsupported file is refused with a reason")
    p.click("[data-rm='0']"); check(p.locator(".ex-th").count() == 0 and p.is_disabled("#exgo"), "a preview can be removed")
    p.set_input_files("#exf", files((["shirt", "pants", "shoe"], 0), (["bag", "watch"], 5), (["shirt", "pants"], 9, True)))
    check(p.locator(".ex-th").count() == 3, "three photos previewed")
    p.click("#exgo"); p.wait_for_selector(".exc", timeout=30000)
    t = p.inner_text("main")
    check("Your outfit has been added to your closet." in t, "confirmation shown")
    check("7 items identified and saved" in t, "the real saved count is shown", t[:300])
    check(all(h in t for h in ("TOPS", "PANTS", "SHOES", "ACCESSORIES")), "grouped into TOPS / PANTS / SHOES / ACCESSORIES")
    check(p.locator(".exc").count() == 7 and p.locator(".exc img").count() == 7, "one thumbnail per extracted item")
    srcs = p.evaluate("[...document.querySelectorAll('.exc img')].map(i => i.getAttribute('src'))")
    check(all(s.startswith("/media/") and s.endswith(".png") for s in srcs) and len(set(srcs)) == 7, "each is its own PNG from the server", srcs)
    check(p.locator("img[src^='blob:']").count() == 0, "no uploaded outfit photograph is shown in the results")
    check(p.locator(".exc .gname").count() == 7 and "Red shirt" in t and "Blue trousers" in t, "item names shown below the images")
    ok = p.evaluate("""async () => { const out = []; for (const i of document.querySelectorAll('.exc img')) { const r = await fetch(i.src); const bm = await createImageBitmap(await r.blob());
        const cv = new OffscreenCanvas(bm.width, bm.height), cx = cv.getContext('2d'); cx.drawImage(bm, 0, 0); const d = cx.getImageData(0, 0, bm.width, bm.height).data; let t = 0, o = 0;
        for (let k = 3; k < d.length; k += 4) { if (d[k] === 0) t++; else if (d[k] > 250) o++; } out.push(t > 0 && o > 0 && r.headers.get('content-type') === 'image/png'); } return out; }""")
    check(len(ok) == 7 and all(ok), "every served file is a PNG with genuinely transparent and opaque pixels", ok)
    check(len(be.requests("POST", "/api/extract")) == 3, "each photo was sent and analysed individually")
    # ---- closet integration
    p.click("a:has-text('Open My Closet')"); ready(p); settle(p)
    check(p.locator(".gal3 .gcard").count() == 8, "all extracted items appear in My Closet next to the existing one", p.locator(".gal3 .gcard").count())
    p.click("#wsearch"); p.fill("#wq", "trousers"); p.keyboard.press("Enter"); ready(p); settle(p)
    check(p.locator(".gal3 .gcard").count() == 2, "extracted items are searchable", p.locator(".gal3 .gcard").count())
    p.goto(base + "/#/wardrobe?category=shoes"); ready(p); settle(p); check(p.locator(".gal3 .gcard").count() == 1, "extracted items are filterable by category", p.locator(".gal3 .gcard").count())
    p.locator(".gal3 .gcard").first.click(); ready(p); settle(p); check(p.locator("h1").first.inner_text().strip().endswith("shoes"), "opens the existing Item Detail screen", p.locator("h1").first.inner_text())
    j = p.evaluate("fetch('/api/looks?occasion=casual').then(r => r.json())")
    check(j.get("looks") and any("Red shirt" in x["name"] or "Blue trousers" in x["name"] for l in j["looks"] for x in l["items"]), "the styling engine uses the extracted items", str(j)[:200])
    # ---- duplicates + persistence
    p.goto(base + "/#/extract"); ready(p); p.set_input_files("#exf", files((["shirt", "pants", "shoe"], 0))); p.click("#exgo"); p.wait_for_selector("#exres", timeout=30000)
    p.wait_for_function("document.querySelector('#exres').innerText.length > 5"); t = p.inner_text("main")
    check("Nothing new was added" in t and "Your outfit has been added" not in t and t.count("Already in closet") == 3, "same photo again: nothing duplicated, and it says so", t[:300])
    p.reload(); ready(p); p.goto(base + "/#/wardrobe"); ready(p); settle(p)
    check(p.locator(".gal3 .gcard").count() == 8, "after a reload the closet still holds every extracted item")
    # ---- network failure is reported, not hidden
    c2 = ctx(b, be); p2 = c2.new_page(); c2.route("**/api/extract", lambda r: r.abort()); p2.goto(base + "/#/extract"); ready(p2)
    p2.set_input_files("#exf", files((["shirt"], 0))); p2.click("#exgo"); p2.wait_for_selector("#exres", timeout=20000); t2 = p2.inner_text("main")
    check("Nothing was added to your closet" in t2 and "Your outfit has been added" not in t2 and "Can’t reach OFTLY" in t2 and "Try the failed photos again" in t2, "a network error is shown as failed, with a retry", t2[:300])
    check(not errs, "no page errors", errs[:3]); b.close()
print(f"{len(passes)} checks passed, {len(fails)} failed")
for f in fails: print(" FAIL:", f)
sys.exit(1 if fails else 0)
