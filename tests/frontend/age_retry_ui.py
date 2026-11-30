"""Age option at sign-up, one-time age confirmation, and bounded retry with Idempotency-Key in a real browser (mock API)."""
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
    # ---- sign-up asks for an age group
    be = MockBackend(signed_in=False); c = ctx(b, be); p = c.new_page(); p.on("pageerror", lambda e: errs.append(str(e)))
    p.goto(base + "/#/register"); ready(p)
    check(p.locator("input[name=age_band]").count() == 3 and "never your date of birth" in p.inner_text("main"), "sign-up offers three age groups and says no birth date is kept")
    check(p.locator("input[type=date]").count() == 0, "no date-of-birth field exists")
    p.fill("input[name=email]", "a@example.com"); p.fill("input[name=password]", "correct horse battery 91"); p.check("input[name=agree]")
    p.click("button[type=submit]"); settle(p)
    check("choose your age group" in p.inner_text("#auth-err"), "submitting without an age group is refused with a clear message")
    p.check("input[value='under_13']"); p.click("button[type=submit]"); settle(p)
    check("aged 13 and over" in p.inner_text("#auth-err") and not getattr(be, "registered", None), "under 13 is stopped and no request creates an account")
    p.check("input[value='13_17']"); p.click("button[type=submit]"); settle(p); settle(p)
    check(getattr(be, "registered", {}).get("age_band") == "13_17", "the chosen band (and only a band) is sent to the server", getattr(be, "registered", None))
    c.close()
    # ---- existing account without a confirmed age is asked once
    be = MockBackend(); be.age_needed = True; c = ctx(b, be); p = c.new_page(); p.on("pageerror", lambda e: errs.append(str(e)))
    p.goto(base + "/"); ready(p); settle(p)
    check("#/age" in p.url and "How old are you" in p.inner_text("main"), "an account with no age on file is sent to a one-time age question")
    p.check("input[value='18_plus']"); p.click("button[type=submit]"); settle(p); settle(p)
    check(getattr(be, "age_set", None) == "18_plus" and "#/age" not in p.url, "answering continues into the app")
    c.close()
    # ---- bounded retries and idempotency keys
    be = MockBackend(); c = ctx(b, be); p = c.new_page(); p.on("pageerror", lambda e: errs.append(str(e)))
    p.goto(base + "/#/"); ready(p)
    hits = {"get": 0, "post": 0, "keys": set()}
    def flaky_get(route, req):
        hits["get"] += 1
        return route.fulfill(status=503, body='{"detail":"busy"}', content_type="application/json") if hits["get"] < 3 else route.fallback()
    p.route("**/api/categories", flaky_get)
    r = p.evaluate("api('/categories').then(x => ({ok: Array.isArray(x)}), e => ({err: e.message}))")
    check(r.get("ok") and hits["get"] == 3, "a GET is retried after 503s (exponential backoff) and succeeds on the 3rd attempt", (r, hits))
    p.unroute("**/api/categories")
    always = lambda route, req: (hits.__setitem__("get", hits["get"] + 1), route.fulfill(status=503, body='{"detail":"busy"}', content_type="application/json"))
    hits["get"] = 0; p.route("**/api/categories", always)
    r = p.evaluate("api('/categories').then(x => ({ok: 1}), e => ({err: e.message}))")
    check("err" in r and hits["get"] == 3, "retries are bounded: gives up after 3 attempts and shows the error", (r, hits))
    p.unroute("**/api/categories")
    def flaky_post(route, req):
        hits["post"] += 1; hits["keys"].add(req.headers.get("idempotency-key"))
        return route.abort("connectionreset") if hits["post"] == 1 else route.fallback()
    p.route("**/api/items", lambda route, req: flaky_post(route, req) if req.method == "POST" else route.fallback())
    r = p.evaluate("api('/items', {method:'POST', body:{name:'Tee', category:'tshirts', primary_color:'white'}}).then(x => ({id: x.id}), e => ({err: e.message}))")
    check(hits["post"] == 2 and len(hits["keys"]) == 1 and None not in hits["keys"], "a dropped create is retried with the SAME Idempotency-Key", (r, hits))
    hits["post"] = 0
    p.unroute("**/api/items")
    seen = []
    p.route("**/api/outfits/*/wear", lambda route, req: (seen.append(1), route.abort("connectionreset")))
    r = p.evaluate("api('/outfits/1/wear', {method:'POST', body:{}}).then(x => ({ok:1}), e => ({err: e.message}))")
    check(len(seen) == 1 and "reach OFTLY" in r.get("err", ""), "writes that are not idempotent are never auto-retried", (r, seen))
    check(not errs, "no page errors", errs[:3])
    c.close(); b.close()
print(f"{len(passes)} passed, {len(fails)} failed")
for f in fails: print("FAIL:", f)
sys.exit(1 if fails else 0)
