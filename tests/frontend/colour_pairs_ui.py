"""Style Memory colour pairings in a real browser against the REAL style_memory / put_prefs route functions and real SQLite."""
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
    be = MockBackend(); be.real_memory = True
    c = ctx(b, be); p = c.new_page(); p.on("pageerror", lambda e: errs.append(str(e)))
    from app import engine
    with be._db() as cc:
        ids = {}
        for nm, cat, col in (("Blue shirt", "shirts", "blue"), ("Grey pants", "pants", "grey"), ("Black shoes", "shoes", "black")):
            cur = cc.execute("INSERT INTO items(name,category,primary_color) VALUES(?,?,?)", (nm, cat, col)); ids[nm] = cur.lastrowid
        sig = engine.signature(list(ids.values()))
        for _ in range(4): cc.execute("INSERT INTO feedback(signature,action) VALUES(?, 'wear')", (sig,))
    p.goto(base + "/#/memory"); ready(p)
    t = p.inner_text("main")
    check("Colours you pair" in t and "blue" in t and "grey" in t and "often chosen" in t, "pairings learned from wears are shown in plain words", t[:300])
    check("at least 3 observations" in t and p.locator("#cplearn").is_checked(), "evidence threshold explained; learning switch is on")
    n = p.locator(".cpforget").count(); check(n == 3, "one forget button per pairing", n)
    p.locator(".cpforget").first.click(); settle(p)
    check(p.locator(".cpforget[aria-pressed='true']").count() == 1 and "forgotten" in p.inner_text("main"), "forgetting a pairing is recorded and can be undone")
    p.locator(".cpforget[aria-pressed='true']").click(); settle(p)
    check(p.locator(".cpforget[aria-pressed='true']").count() == 0, "use again restores it")
    p.uncheck("#cplearn"); settle(p)
    check(not p.locator("#cplearn").is_checked(), "switching learning off persists after reload")
    p.keyboard.press("Tab")
    check(not errs, "no page errors", errs[:3])
    c.close(); b.close()
print(f"{len(passes)} passed, {len(fails)} failed")
for f in fails: print("FAIL:", f)
sys.exit(1 if fails else 0)
