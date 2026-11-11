"""Browser checks for the replaceable photo system and the motion module (mock API, real frontend files)."""
import functools, http.server, io, sys, threading
from pathlib import Path
from PIL import Image
from playwright.sync_api import sync_playwright
sys.path.insert(0, str(Path(__file__).parent))
from mock_backend import MockBackend, valid_wardrobe
ROOT = Path(__file__).resolve().parents[2]
passes, fails = [], []
def check(c, l, d=""): (passes if c else fails).append(l if c else f"{l} {d}")
class Q(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Q, directory=str(ROOT / "frontend"))); threading.Thread(target=srv.serve_forever, daemon=True).start()
base = f"http://127.0.0.1:{srv.server_address[1]}"
buf = io.BytesIO(); Image.new("RGB", (800, 1000), (120, 90, 160)).save(buf, "JPEG"); JPG = buf.getvalue()
def ready(p):
    p.wait_for_function("(() => { const m = document.querySelector('main'); return m && !m.hasAttribute('aria-busy') && m.innerText.trim().length > 15 && !m.querySelector('.skeleton'); })()", timeout=10000)
with sync_playwright() as pw:
    b = pw.chromium.launch(); be = MockBackend(items=valid_wardrobe(), signed_in=True, support_contact="")
    # 1. no photos shipped -> original compositions, no <img> in tiles
    c = b.new_context(viewport={"width": 390, "height": 844}); c.route("**/api/**", be.handle); p = c.new_page(); errs = []
    p.on("pageerror", lambda e: errs.append(str(e)))
    p.goto(base + "/#/discover"); ready(p)
    check(p.locator(".lookcard .lookvis").count() >= 8 and p.locator(".lookcard .photo-fill").count() == 0, "without a photo manifest Discover shows palette compositions")
    check(len({p.locator(".lookcard .lookvis").nth(i).get_attribute("class") for i in range(4)}) == 4, "four different compositions rotate")
    check(p.locator(".lookcard .tile-no").count() >= 8, "tiles carry a numeral index")
    # 2. with a manifest entry -> photo used
    first = p.locator(".lookcard").first.get_attribute("data-look")
    c2 = b.new_context(viewport={"width": 390, "height": 844}); c2.route("**/api/**", be.handle)
    c2.route("**/photos/**", lambda r: r.fulfill(status=200, body=JPG, content_type="image/jpeg"))
    c2.add_init_script(f"window.OFTLY_PHOTOS={{'{first}':{{src:'/photos/a.jpg',alt:'Test photo',credit:'Test credit',w:800,h:1000}}}};")
    q = c2.new_page(); q.goto(base + "/#/discover"); ready(q); q.wait_for_timeout(500)
    check(q.locator(f".lookcard[data-look='{first}'] img.photo-fill").count() == 1, "a manifest entry renders the photo")
    check(q.locator(f".lookcard[data-look='{first}'] .swatchbar i").count() >= 2 and "Test credit" in q.inner_text(f".lookcard[data-look='{first}']"), "photo keeps palette swatches and shows its credit")
    loaded = q.evaluate(f"(() => {{ const i = document.querySelector(\".lookcard[data-look='{first}'] img.photo-fill\"); return i.complete && i.naturalWidth > 0; }})()")
    check(loaded, "the photo actually loads")
    c2.close()
    # 3. motion: below-fold content is hidden then revealed; reduced motion shows everything
    c3 = b.new_context(viewport={"width": 390, "height": 700}, reduced_motion="no-preference"); c3.route("**/api/**", be.handle); m = c3.new_page()
    m.goto(base + "/#/discover"); ready(m); m.wait_for_timeout(300)
    n = m.evaluate("document.querySelectorAll('.mo-r').length")
    below = m.evaluate("[...document.querySelectorAll('.mo-r')].filter(e => e.getBoundingClientRect().top > innerHeight + 50 && !e.classList.contains('mo-in')).length")
    check(n > 5 and below > 0, "reveal targets attached and below-fold ones start hidden", (n, below))
    vis_now = m.evaluate("[...document.querySelectorAll('.mo-r')].filter(e => e.getBoundingClientRect().top < innerHeight * .9 && e.getBoundingClientRect().bottom > 0).every(e => e.classList.contains('mo-in'))")
    check(vis_now, "content already in view is never hidden")
    m.evaluate("window.scrollTo({top: 1200, behavior: 'instant'})"); m.wait_for_timeout(1500)
    check(m.evaluate("[...document.querySelectorAll('.mo-r')].filter(e => { const r = e.getBoundingClientRect(); return r.top > 0 && r.bottom < innerHeight * .9; }).every(e => e.classList.contains('mo-in'))"), "scrolling reveals content")
    check(m.evaluate("document.querySelectorAll('.mo-r.mo-top:not(.mo-in)').length") > 0, "content scrolled past the top is re-armed (bidirectional)")
    m.evaluate("window.scrollTo({top: 0, behavior: 'instant'})"); m.wait_for_timeout(1500)
    check(m.evaluate("[...document.querySelectorAll('.mo-r')].filter(e => { const r = e.getBoundingClientRect(); return r.top >= 0 && r.bottom < innerHeight * .9; }).every(e => e.classList.contains('mo-in'))"), "scrolling back up reveals it again")
    m.evaluate("document.documentElement.dataset.motion='none'"); m.wait_for_timeout(100)
    check(m.evaluate("[...document.querySelectorAll('.mo-r')].every(e => getComputedStyle(e).opacity === '1')"), "in-app Animation=Off shows everything")
    c3.close()
    c4 = b.new_context(viewport={"width": 390, "height": 700}, reduced_motion="reduce"); c4.route("**/api/**", be.handle); r = c4.new_page()
    r.goto(base + "/#/discover"); ready(r)
    check(r.evaluate("document.querySelectorAll('.mo-r').length") == 0 and r.evaluate("[...document.querySelectorAll('.lookcard')].every(e => getComputedStyle(e).opacity === '1')"), "prefers-reduced-motion: no reveal hiding at all")
    check(not errs, "no page errors", errs[:2])
    b.close()
print(f"{len(passes)} checks passed, {len(fails)} failed")
for f in fails: print(" FAIL:", f)
sys.exit(1 if fails else 0)
