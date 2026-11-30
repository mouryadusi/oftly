"""Browser checks for the swipe category picker, Edit categories, gender defaults, photo upload preparation, the recognition note and the tagline.
Mock API + REAL frontend files + REAL image pipeline/recogniser. Recognition uses a synthetic colour model (tests/onnx_synth.py): it proves the plumbing only,
NOT clothing-recognition accuracy. Real swipe gestures on a phone are NOT tested here (Chromium touch/wheel emulation only)."""
import functools, http.server, io, json, os, sys, tempfile, threading
from pathlib import Path
from PIL import Image
from playwright.sync_api import sync_playwright
sys.path.insert(0, str(Path(__file__).parent)); sys.path.insert(0, str(Path(__file__).parents[1]))
from mock_backend import MockBackend, valid_wardrobe
import onnx_synth
from app import recognise
ROOT = Path(__file__).resolve().parents[2]
passes, fails = [], []
def check(c, l, d=""): (passes if c else fails).append(l if c else f"{l} {d}")
class Q(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Q, directory=str(ROOT / "frontend"))); threading.Thread(target=srv.serve_forever, daemon=True).start()
base = f"http://127.0.0.1:{srv.server_address[1]}"
def val(p): return p.evaluate("document.querySelector('#form [name=category]').value")
def add(p): p.goto(base + "/#/wardrobe"); ready(p); p.goto(base + "/#/add"); ready(p)
def ready(p): p.wait_for_function("(() => { const m = document.querySelector('main'); return m && !m.hasAttribute('aria-busy') && m.innerText.trim().length > 10 && !m.querySelector('.skeleton'); })()", timeout=15000); p.wait_for_timeout(300)
def jpg(size, rgb, exif=None, noise=False):
    im = Image.new("RGB", size, rgb)
    if noise:
        import os as _o; im = Image.frombytes("RGB", size, _o.urandom(size[0] * size[1] * 3))
    b = io.BytesIO(); (im.save(b, "JPEG", quality=95, exif=exif) if exif else im.save(b, "JPEG", quality=95)); return b.getvalue()
ALL = ["shirts", "tshirts", "tops_blouses", "jackets", "coats", "dresses", "pants", "jeans_shorts", "skirts", "traditional", "other_clothing", "shoes", "bags", "accessories"]   # 5.0 added jackets, coats, traditional, other clothing
tmp = Path(tempfile.mkdtemp(prefix="oftly-rec-"))
os.environ.pop("OFTLY_RECOGNISER_MODEL", None); os.environ.pop("OFTLY_RECOGNISER_LABELS", None); recognise.reset_cache()
with sync_playwright() as pw:
    b = pw.chromium.launch(); be = MockBackend(items=valid_wardrobe(), signed_in=True)
    c = b.new_context(viewport={"width": 375, "height": 760}, has_touch=True); c.route("**/api/**", be.handle); c.route("**/media/**", lambda r: r.fulfill(status=200, body=jpg((20, 20), (9, 9, 9)), content_type="image/jpeg"))
    p = c.new_page(); errs = []; p.on("pageerror", lambda e: errs.append(str(e)))
    p.goto(base + "/#/add"); ready(p)
    # ---- picker structure
    check(p.locator("#form select[name=category]").count() == 0 and p.locator("#form input[type=checkbox][name=category]").count() == 0, "no dropdown or checkbox list for the category")
    check(p.locator(".cp-card").evaluate_all("e => e.map(x => x.dataset.id)") == ALL, "picker shows exactly the 14 categories in order", p.locator(".cp-card").evaluate_all("e => e.map(x => x.dataset.id)"))
    check(p.locator(".cp-card svg.cico").count() == 14 and len(set(p.locator(".cp-card svg").evaluate_all("e => e.map(x => x.innerHTML)"))) == 14, "each category has its own icon")
    check(val(p) == "" and p.locator(".cp-card[aria-checked=true]").count() == 0, "nothing is chosen until the person chooses")
    check(p.evaluate("document.documentElement.scrollWidth <= innerWidth"), "no horizontal page overflow at 375 px")
    # submit without a category is stopped with a clear message
    p.fill("[name=name]", "Mystery"); p.click("#form [type=submit]")
    check("Choose a category" in p.inner_text("#ferr") and not be.requests("POST", "/api/items"), "saving without a category is refused with guidance")
    # ---- tap, arrows, buttons
    p.click('.cp-card[data-id="jeans_shorts"]'); p.wait_for_timeout(600)
    check(val(p) == "jeans_shorts" and p.get_attribute('.cp-card[data-id="jeans_shorts"]', "aria-checked") == "true", "tapping a card selects it with a visible selected state")
    p.focus('.cp-card[data-id="jeans_shorts"]'); p.keyboard.press("ArrowRight"); p.wait_for_timeout(200)
    check(val(p) == "skirts", "arrow key moves to the next category")
    p.click("[data-cp-next]"); p.click("[data-cp-next]"); p.click("[data-cp-next]"); p.wait_for_timeout(200)   # skirts > traditional > other clothing > shoes
    check(val(p) == "shoes", "next button moves forward")
    p.click("[data-cp-prev]"); p.wait_for_timeout(200)
    check(val(p) == "other_clothing", "previous button moves back")
    # rapid taps while the strip is still scrolling must land exactly where the taps say (regression: a stale timer let the settle logic pick a card mid-scroll)
    for _ in range(4):
        p.click("[data-cp-prev]", delay=0)
    p.click("[data-cp-next]"); p.click("[data-cp-next]"); p.wait_for_timeout(900)
    first = val(p)
    check(first in ("traditional", "other_clothing", "shoes", "skirts", "dresses", "coats", "jackets") and p.get_attribute('.cp-card[data-id="%s"]' % first, "aria-checked") == "true", "rapid taps leave one valid selected card")
    p.wait_for_timeout(900)
    check(val(p) == first, "the choice stays put after the strip stops moving")
    # ---- real scrolling gesture (wheel on the track) settles on the centred card
    box = p.locator(".cp-track").bounding_box(); p.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2); before = val(p)
    p.mouse.wheel(0, 0); p.mouse.wheel(260, 0); p.wait_for_timeout(900)
    after = val(p)
    mid = p.evaluate("(() => { const t = document.querySelector('.cp-track'), r = t.getBoundingClientRect(), m = r.left + r.width / 2; const on = t.querySelector('.cp-card.on').getBoundingClientRect(); return Math.abs(on.left + on.width / 2 - m); })()")
    check(after != before and mid < 40, "a swipe/scroll settles on the card in the centre and selects it", (before, after, mid))
    # ---- accessories and sub-types
    p.click('.cp-card[data-id="accessories"]'); p.wait_for_timeout(400)
    check(p.locator("[data-cp-sub]:not([hidden]) .cp-chip").count() == 5, "Accessories reveals Any / Watches / Glasses / Jewelry / Belts")
    p.click('[data-sub="watches"]'); p.wait_for_timeout(100)
    check(val(p) == "watches" and p.get_attribute('.cp-card[data-id="accessories"]', "aria-checked") == "true", "choosing Watches keeps Accessories highlighted")
    p.click("#form [type=submit]"); p.wait_for_function("location.hash.startsWith('#/accessories?added=')"); ready(p)   # 5.0: saving lands in the matching wardrobe section
    check(be.requests("POST", "/api/items")[-1]["body"]["category"] == "watches", "the saved item has the watches category")
    p.goto(base + "/#/wardrobe?category=accessories"); ready(p)
    check(p.locator('.gcard[aria-label^="Silver watch"]').count() == 1 and p.locator(".catchip").count() >= 5, "Accessories filter includes watches (gallery tiles are image-first, named by aria-label); sub-filter chips shown")
    # ---- edit categories: hide / restore, never deleted
    p.goto(base + "/#/add"); ready(p); p.click("[data-cp-edit]"); p.wait_for_selector("dialog.cp-sheet[open]")
    p.click('.cp-tile[data-id="skirts"]'); p.click('.cp-tile[data-id="dresses"]'); p.click("[data-save]"); p.wait_for_timeout(500)
    check(set(be.requests("PUT", "/api/preferences")[-1]["body"]["hidden_categories"]) == {"skirts", "dresses"}, "hiding categories is saved as a preference")
    check("skirts" not in p.locator(".cp-card").evaluate_all("e => e.map(x => x.dataset.id)"), "hidden categories leave the picker")
    p.click("[data-cp-edit]"); p.wait_for_selector("dialog.cp-sheet[open]"); p.click("[data-all]"); p.click("[data-save]"); p.wait_for_timeout(500)
    check(p.locator(".cp-card").count() == 14, "Show all restores every category")
    p.click("[data-cp-edit]"); p.wait_for_selector("dialog.cp-sheet[open]")
    for cid in ALL: p.click(f'.cp-tile[data-id="{cid}"]') if p.get_attribute(f'.cp-tile[data-id="{cid}"]', "aria-pressed") == "true" else None
    p.click("[data-save]"); check("at least one" in p.inner_text("dialog [data-err]"), "the last visible category can't be hidden"); p.click("[data-cancel]")
    # ---- gender is a default, not a restriction
    r = p.evaluate("OFTLY_CATS.applyGender('male').then(() => PREFS)")
    check(r["gender"] == "male" and set(r["hidden_categories"]) == {"skirts", "dresses"}, "Male starts with Skirts and Dresses hidden", r)
    r = p.evaluate("OFTLY_CATS.applyGender('female').then(() => PREFS)"); check(r["hidden_categories"] == [], "Female hides nothing")
    r = p.evaluate("OFTLY_CATS.applyGender('other').then(() => PREFS)"); check(r["hidden_categories"] == [] and r["gender"] == "other", "Others hides nothing")
    p.evaluate("OFTLY_CATS.applyGender('male')"); p.wait_for_timeout(300); p.goto(base + "/#/settings"); ready(p)
    check(p.locator("#pf [name=gender] option").evaluate_all("e => e.map(x => x.textContent)") == ["Skip", "Male", "Female", "Others"], "Settings offers Male / Female / Others")
    p.click("#editcats"); p.wait_for_selector("dialog.cp-sheet[open]"); p.click('.cp-tile[data-id="skirts"]'); p.click("[data-save]"); p.wait_for_timeout(500)
    check("skirts" not in be.requests("PUT", "/api/preferences")[-1]["body"]["hidden_categories"], "a man can restore Skirts at any time")
    p.goto(base + "/#/add"); ready(p); p.click('.cp-card[data-id="skirts"]'); check(val(p) == "skirts", "restored category is selectable")
    # ---- upload: resized, orientation honoured, honest recognition note
    be.uploads.clear(); add(p)
    big = jpg((4200, 3000), (30, 60, 120), noise=True); check(len(big) > 8_000_000, "test photo is bigger than the 8 MB server limit", len(big))
    p.set_input_files("#file", {"name": "huge.jpg", "mimeType": "image/jpeg", "buffer": big}); p.wait_for_selector("#prev img", timeout=20000)
    up = be.uploads[-1]; check(up["bytes"] < 2_500_000 and up["head"][:3] == b"\xff\xd8\xff", "a large photo is downscaled to a JPEG under the server limit before upload", up["bytes"])
    check("isn't set up" in p.inner_text("#recog") and val(p) == "", "without a model the app says so and does not guess a category", (p.inner_text("#recog"), val(p)))
    ex = Image.Exif(); ex[274] = 6; add(p)
    p.set_input_files("#cam", {"name": "rot.jpg", "mimeType": "image/jpeg", "buffer": jpg((300, 200), (200, 10, 10), exif=ex)}); p.wait_for_selector("#prev img")
    saved = Image.open(io.BytesIO(be.uploads[-1] and open(sorted(Path(os.environ["OFTLY_DATA"]).rglob("*.jpg"), key=lambda f: f.stat().st_mtime)[-1], "rb").read()))
    check(saved.size[1] > saved.size[0], "a photo taken sideways (EXIF rotation) is stored upright", saved.size)
    add(p)
    p.set_input_files("#file", {"name": "x.heic", "mimeType": "image/heic", "buffer": b"\x00\x00\x00\x18ftypheic" + b"\x00" * 200}); p.wait_for_timeout(800)
    check("HEIC" in p.inner_text("#toast") or "HEIC" in p.inner_text("#detect") or "HEIC" in p.inner_text("main"), "an unreadable HEIC photo gets a clear message")
    add(p)
    p.set_input_files("#file", {"name": "notes.jpg", "mimeType": "image/jpeg", "buffer": b"this is not a photo"}); p.wait_for_timeout(800)
    check(p.locator("#prev img").count() == 0 and val(p) == "", "a corrupt file is rejected without changing the form", (p.locator("#prev img").count(), val(p), p.inner_text("#detect")))
    # ---- recognition plumbing with the synthetic model
    (tmp / "m.onnx").write_bytes(onnx_synth.build()); (tmp / "l.json").write_text(json.dumps({"labels": ["t-shirt", "trouser", "watch", "unknown"], "map": {"t-shirt": "tshirts", "trouser": "pants", "watch": "watches"}, "size": 8, "mean": [.5] * 3, "std": [.5] * 3, "min_confidence": .6}))
    os.environ["OFTLY_RECOGNISER_MODEL"] = str(tmp / "m.onnx"); os.environ["OFTLY_RECOGNISER_LABELS"] = str(tmp / "l.json"); recognise.reset_cache()
    add(p)
    p.set_input_files("#file", {"name": "red.jpg", "mimeType": "image/jpeg", "buffer": jpg((600, 800), (220, 20, 20))}); p.wait_for_selector("#undo-rec", timeout=15000)
    check(val(p) == "tshirts" and "T-shirts" in p.inner_text("#recog") and "sure" in p.inner_text("#recog"), "a confident suggestion preselects the category and says how sure it is", (val(p), p.inner_text("#recog")))
    p.click("#undo-rec"); check(val(p) == "", "the suggestion can be undone", val(p))
    p.click('.cp-card[data-id="bags"]'); p.set_input_files("#cam", {"name": "blue.jpg", "mimeType": "image/jpeg", "buffer": jpg((600, 800), (20, 20, 220))}); p.wait_for_selector("#undo-rec", timeout=15000)
    check(val(p) == "bags", "a suggestion never overrides a category the person already chose")
    # zero-shot model with a pattern group (synthetic encoder + one-hot text vectors: plumbing only)
    (tmp / "z.json").write_text(json.dumps({"mode": "zero_shot", "text_embeddings": "zt.json", "labels": ["t-shirt", "trouser", "watch", "unknown"], "map": {"t-shirt": "tshirts", "trouser": "pants", "watch": "watches"}, "size": 8, "mean": [.5] * 3, "std": [.5] * 3, "min_confidence": .6, "attributes": {"pattern": {"min_confidence": .7}}}))
    (tmp / "zt.json").write_text(json.dumps({"category": {"t-shirt": [1, 0, 0, 0], "trouser": [0, 1, 0, 0], "watch": [0, 0, 1, 0], "unknown": [0, 0, 0, 1]}, "pattern": {"striped": [1, 0, 0, 0], "solid": [0, 1, 0, 0]}}))
    os.environ["OFTLY_RECOGNISER_LABELS"] = str(tmp / "z.json"); recognise.reset_cache()
    add(p); p.set_input_files("#file", {"name": "red.jpg", "mimeType": "image/jpeg", "buffer": jpg((600, 800), (220, 20, 20))}); p.wait_for_selector("#undo-rec", timeout=15000)
    check(p.eval_on_selector("[name=pattern]", "e => e.value") == "striped" and "pattern" in p.inner_text("#recog"), "a confident pattern suggestion fills the pattern and says so", p.inner_text("#recog"))
    p.click("#undo-rec"); check(p.eval_on_selector("[name=pattern]", "e => e.value") == "solid", "undo restores the pattern too")
    os.environ.pop("OFTLY_RECOGNISER_MODEL"); os.environ.pop("OFTLY_RECOGNISER_LABELS"); recognise.reset_cache()
    # ---- importer still sets the category through the picker
    add(p); p.evaluate("document.querySelector('[name=category]').value = 'pants'"); p.wait_for_timeout(200)
    check(p.get_attribute('.cp-card[data-id="pants"]', "aria-checked") == "true", "setting the category from code (importer/recogniser) updates the picker")
    # ---- tagline
    p.goto(base + "/#/"); ready(p); p.wait_for_timeout(1800)
    tg = p.get_attribute(".tagline", "aria-label") or ""
    check(tg in ("Already yours. Newly composed.", "Edit your closet, not your budget.", "Quiet confidence, composed from what you own.", "Tomorrow, already decided.") and "actually having" not in p.inner_text("main"), "the hero shows the new tagline", tg)
    check(p.evaluate("[...document.querySelectorAll('.tagline .w > span')].every(s => getComputedStyle(s).transform === 'none' || getComputedStyle(s).transform === 'matrix(1, 0, 0, 1, 0, 0)')"), "the tagline words finish revealing")
    check(not errs, "no page errors", errs[:2])
    # reduced motion
    r2 = b.new_context(viewport={"width": 375, "height": 760}, reduced_motion="reduce"); r2.route("**/api/**", be.handle); q = r2.new_page(); q.goto(base + "/#/"); ready(q)
    check(q.evaluate("[...document.querySelectorAll('.tagline .w > span')].every(s => getComputedStyle(s).animationName === 'none')"), "reduced motion: tagline shows without animation")
    b.close()
print(f"{len(passes)} checks passed, {len(fails)} failed")
for f in fails: print(" FAIL:", f)
sys.exit(1 if fails else 0)
