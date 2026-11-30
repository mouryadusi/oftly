"""Style Me home + Looks screen + five-tab navigation, in a real browser against the mock API (real engine, real fallback)."""
import functools, http.server, sys, threading
from pathlib import Path
from playwright.sync_api import sync_playwright
sys.path.insert(0, str(Path(__file__).parent)); sys.path.insert(0, str(Path(__file__).parents[1]))
from mock_backend import MockBackend
ROOT = Path(__file__).resolve().parents[2]
passes, fails = [], []
def check(c, l, d=""): (passes if c else fails).append(l if c else f"{l} {d}")
class Q(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Q, directory=str(ROOT / "frontend"))); threading.Thread(target=srv.serve_forever, daemon=True).start()
base = f"http://127.0.0.1:{srv.server_address[1]}"
def it(n, c, col, f=3): return dict(name=n, category=c, primary_color=col, formality=f)
WARD = [it("Black slip dress", "dresses", "black", 4), it("Gold hoop earrings", "jewelry", "gold"), it("Black quilted handbag", "bags", "black", 4), it("Black strappy heels", "shoes", "black", 4),
        it("Cream satin wrap top", "shirts", "cream", 4), it("Burgundy maxi skirt", "skirts", "burgundy", 4), it("Nude heels", "shoes", "beige", 4), it("Beige clutch", "bags", "beige", 4),
        it("White tee", "tshirts", "white", 2), it("Blue jeans", "jeans_shorts", "denim", 2), it("White sneakers", "shoes", "white", 2), it("Gold earrings", "jewelry", "gold")]
def ready(p): p.wait_for_function("(() => { const m = document.querySelector('main'); return m && !m.hasAttribute('aria-busy') && m.innerText.trim().length > 10 && !m.querySelector('.skeleton'); })()", timeout=15000); p.wait_for_timeout(400)
with sync_playwright() as pw:
    b = pw.chromium.launch(); be = MockBackend(items=WARD, signed_in=True); errs = []
    c = b.new_context(viewport={"width": 390, "height": 844}, has_touch=True, color_scheme="light", accept_downloads=True); c.route("**/api/**", be.handle); c.route("**/media/**", lambda r: r.fulfill(status=404))
    c.add_init_script("try{sessionStorage.setItem('oftly.opened','1')}catch(e){}")
    p = c.new_page(); p.on("pageerror", lambda e: errs.append(str(e))); p.goto(base + "/#/"); ready(p)
    # ---- navigation
    labels = p.locator("#nav a span").all_inner_texts(); check(labels == ["Style Me", "Closet", "Face-Off", "Refresh", "You"], "five tabs with the requested names", labels)
    for href, h1 in (("#/stand", None), ("#/faceoff", "prefer"), ("#/refresh", None), ("#/profile", None), ("#/", None)):
        p.click(f'#nav a[href="{href}"]'); ready(p); on = p.locator("#nav a.on").get_attribute("href")
        check(on == href and ("prefer" in p.inner_text("main") if h1 else True), f"tab {href} opens its screen and is marked active", on)
    check(p.locator("footer a[href='#/discover']").count() == 1 and p.locator("footer a[href='#/planner']").count() == 1, "Discover and Planner remain reachable")
    # ---- home
    t = p.inner_text("main")
    check("What are you dressing for?" in t and "Let’s style something amazing from your closet." in t, "home headline and supporting text")
    check(p.get_attribute("#occq", "placeholder") == "e.g. Date night, Work, Wedding", "occasion search placeholder")
    check(p.locator(".sm-card").evaluate_all("e => e.map(x => x.textContent.trim())") == ["Date Night", "Work", "Brunch", "Wedding", "Travel", "Party"], "six occasion cards in order")
    check(p.evaluate("(() => { const r = [...document.querySelectorAll('.sm-card')].map(e => e.getBoundingClientRect()); return new Set(r.map(x => Math.round(x.left))).size === 2 && new Set(r.map(x => Math.round(x.top))).size === 3; })()"), "cards form two columns by three rows")
    check(p.evaluate("getComputedStyle(document.body).backgroundColor") == "rgb(248, 245, 240)", "light theme uses Warm Ivory")
    p.wait_for_load_state("networkidle"); p.wait_for_timeout(600)      # home content (wardrobe shelf) arrives after the first paint; measure the settled page
    check(p.evaluate("document.documentElement.scrollWidth <= innerWidth"), "no horizontal overflow on home")
    # ---- occasion card -> six looks
    p.click(".sm-card.c-date"); p.wait_for_selector(".lk", timeout=10000); ready(p)
    n = p.locator(".lk").count(); check(n == 6, "six looks for an occasion when the wardrobe supports it", n)
    check("Look 01 of 06" in p.inner_text("#lk-count") and p.inner_text("h1").strip() == "Date Night", "title and look counter")
    first = p.locator(".lk").first
    check(first.locator(".fl-t.hero").count() == 1 and first.locator(".fl-side .fl-t").count() >= 2, "flat-lay has a hero piece and supporting pieces")
    hb = first.locator(".fl-t.hero").bounding_box(); fb = first.locator(".flatlay").bounding_box()
    check(.5 <= (hb["width"] / fb["width"]) <= .62, "hero occupies roughly 50-60% of the composition width", hb["width"] / fb["width"])
    check("All from your closet" in first.inner_text(), "wardrobe confirmation shown for fully owned looks")
    check(first.locator(".lk-thumbs li").count() >= 3 and first.locator(".lk-thumbs a").first.get_attribute("href").startswith("#/item/"), "thumbnails link to item details")
    first.locator("summary").click(); check(len(first.locator(".lk-why p").inner_text()) > 40, "Why this works expands with an explanation")
    # next control + swipe
    p.click("[data-lk=next]"); p.wait_for_timeout(700); check("Look 02 of 06" in p.inner_text("#lk-count"), "next-look control moves to look 02")
    p.evaluate("document.getElementById('lk-track').scrollTo({left: 0})"); p.wait_for_timeout(700); check("Look 01 of 06" in p.inner_text("#lk-count"), "scrolling the track updates the counter")
    # filters
    base_sig = p.evaluate("document.querySelector('.lk .lk-name').textContent")
    p.click("[data-lk=f-casual]"); p.wait_for_timeout(900)
    check(p.get_attribute("[data-lk=f-casual]", "aria-pressed") == "true" and p.locator(".lk").count() >= 3, "More Casual updates the alternatives")
    p.click("[data-lk=f-elegant]"); p.wait_for_timeout(900); check(p.get_attribute("[data-lk=f-elegant]", "aria-pressed") == "true" and p.get_attribute("[data-lk=f-casual]", "aria-pressed") == "false", "More Elegant replaces More Casual")
    p.click("[data-lk=f-colors]"); p.wait_for_timeout(900); check(p.get_attribute("[data-lk=f-colors]", "aria-pressed") == "true", "Different Colors toggles")
    check("Not feeling this?" in p.inner_text("main") and "alternatives from your closet" in p.inner_text("main"), "alternatives heading and text")
    # actions
    n_fb = len(be.requests("POST", "/api/feedback")); p.click("[data-lk=heart]"); p.wait_for_timeout(500)
    check(p.get_attribute("#lk-heart", "aria-pressed") == "true" and len(be.requests("POST", "/api/feedback")) == n_fb + 1, "heart saves the look and records a like")
    p.click("[data-lk=wear]"); p.wait_for_timeout(600); check(bool(be.requests("POST", "/api/outfits")) and any("/wear" in r["path"] for r in be.log), "Wear This records wear history")
    with p.expect_download(timeout=8000) as d: p.click("[data-lk=share]")
    check(d.value.suggested_filename.endswith(".png"), "Share produces a PNG of the look")
    nl = p.locator(".lk").count(); p.click("[data-lk=change]"); p.wait_for_timeout(900)
    check(any(r["body"] and r["body"].get("action") == "reject" for r in be.requests("POST", "/api/feedback")) and p.locator(".lk").count() in (nl - 1, 6), "Change rejects the look and shows another")
    p.click("[data-lk=more]"); check(p.locator("#dlg[open]").count() == 1, "more-options opens"); p.keyboard.press("Escape")
    check(p.evaluate("document.documentElement.scrollWidth <= innerWidth"), "no horizontal overflow on looks")
    # ---- custom occasion
    p.goto(base + "/#/"); ready(p); p.fill("#occq", "dinner date, more casual"); p.press("#occq", "Enter"); p.wait_for_selector(".lk", timeout=10000)
    check("occasion=date" in p.evaluate("location.hash") and "direction=-1" in p.evaluate("location.hash"), "custom text is read into occasion and direction", p.evaluate("location.hash"))
    p.goto(base + "/#/"); ready(p); p.fill("#occq", "gallery opening"); p.press("#occq", "Enter"); p.wait_for_selector(".lk", timeout=10000)
    check("no special rule" in p.inner_text("main") and "Gallery opening" in p.inner_text("h1"), "an unknown custom occasion is accepted and honestly labelled")
    check(not errs, "no page errors", errs[:2])
    # small wardrobe: partial looks are labelled
    be2 = MockBackend(items=[it("White shirt", "shirts", "white"), it("Blue jeans", "jeans_shorts", "denim")], signed_in=True)
    c2 = b.new_context(viewport={"width": 390, "height": 844}); c2.route("**/api/**", be2.handle); c2.route("**/media/**", lambda r: r.fulfill(status=404))
    c2.add_init_script("try{sessionStorage.setItem('oftly.opened','1')}catch(e){}")
    q = c2.new_page(); q.goto(base + "/#/looks?occasion=work"); q.wait_for_selector(".lk", timeout=10000)
    check("not owned" in q.inner_text("main") and "All from your closet" not in q.inner_text("main"), "an incomplete look is not called 'All from your closet' and marks suggestions as not owned")
    b.close()
print(f"{len(passes)} checks passed, {len(fails)} failed")
for f in fails: print(" FAIL:", f)
sys.exit(1 if fails else 0)
