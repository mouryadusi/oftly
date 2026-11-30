"""Closet, Item Detail, Face-Off, Refresh, Complete the Look and You (profile) screens in a real browser against the mock API."""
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
    p = c.new_page(); p.on("pageerror", lambda e: errs.append(str(e)))
    def go(h): p.goto(base + "/#/" + h); ready(p)
    # ---- Closet
    go("wardrobe"); t = p.inner_text("main")
    check(p.inner_text("main h1").strip() == "My Closet", "closet title")
    check([x.strip() for x in p.locator(".hchips[aria-label=Categories] .chip").all_inner_texts()][:9] == ["All", "Tops", "Bottoms", "Dresses", "Jackets & coats", "Traditional & other", "Shoes", "Bags", "Accessories"], "closet filters (5.0 added Jackets & coats, Traditional & other)")
    check(p.locator(".gal3 .gcard").count() == len(WARD), "closet gallery shows every item", p.locator(".gal3 .gcard").count())
    cols = p.evaluate("new Set([...document.querySelectorAll('.gal3 .gcard')].map(e => Math.round(e.getBoundingClientRect().left))).size")
    check(cols == 3, "three-column gallery", cols)
    check(p.evaluate("[...document.querySelectorAll('.gal3 .gcard')].every(e => !e.querySelector('img') || e.innerText.trim().length < 12)"), "gallery thumbnails carry no extra text")
    check(p.get_attribute("a[aria-label='Add an item']", "href") == "#/add", "add icon opens the upload screen")
    p.click("#wsearch"); p.fill("#wq", "heels"); p.keyboard.press("Enter"); ready(p)
    check(p.locator(".gal3 .gcard").count() == 2, "closet search narrows the gallery", p.locator(".gal3 .gcard").count())
    go("wardrobe?category=shoes"); check(p.locator(".gal3 .gcard").count() == 3, "Shoes filter shows only shoes", p.locator(".gal3 .gcard").count())
    # ---- Item detail
    go("item/1"); t = p.inner_text("main")
    check(p.locator("h1").first.inner_text().strip() == "Black slip dress", "item name shown")
    check(p.locator("a:has-text('Style This Item')").get_attribute("href").startswith("#/ask?q="), "Style This Item links to styling")
    p.click(".meta-more summary"); check(all(w in p.inner_text(".meta-more").lower() for w in ("worn", "last worn", "colour")), "expandable metadata lists worn count, last worn and colour")
    p.click("#fav2"); p.wait_for_timeout(600)
    check(any(r["body"].get("favorite") is True for r in be.requests("PATCH", "/api/items/1")), "Favourite sends a real update")
    # ---- Face-Off
    go("faceoff"); t = p.inner_text("main")
    check("which look do you" in t.lower() and p.locator(".vs").count() == 1 and "look a" in t.lower() and "look b" in t.lower(), "Face-Off shows two looks and the VS circle")
    check("ai suggests: look" in t.lower() or "too close to call" in t.lower(), "Face-Off shows the engine's suggestion")
    check(all(p.locator(f"[data-pick={k}]").count() >= 1 for k in ("a", "b", "skip")), "Vote A / Vote B / Skip present")
    p.click("[data-pick=b] >> nth=0"); p.wait_for_timeout(600)
    fo = be.requests("POST", "/api/faceoffs"); check(len(fo) == 1 and fo[0]["body"]["choice"] == "b", "Vote B is recorded through the existing endpoint", fo)
    # ---- Refresh + Complete the look
    go("refresh"); t = p.inner_text("main")
    check("your wardrobe has more potential" in t.lower(), "refresh headline", t[:200])
    check(all(h.lower() in t.lower() for h in ("Style Differently", "Underused items", "Missing Pieces")), "three insight sections")
    ins = be.dispatch_get("/api/insights") if hasattr(be, "dispatch_get") else None
    unl = p.locator(".unlock b")
    if unl.count():
        gain = int(__import__("re").search(r"add (\d+)", unl.inner_text()).group(1)); real = p.evaluate("fetch('/api/insights').then(r => r.json()).then(j => j.unlock && j.unlock.gain)")
        check(gain == real, "Missing Pieces number equals the number the API computed", (gain, real))
        p.click("a:has-text('Complete the look')"); ready(p); t = p.inner_text("main")
        check("Complete the Look" in t and "$" not in t and "★" not in t and "Add to Cart" not in t, "Complete the Look shows no invented price, rating or cart")
        check("no product catalogue" in t, "Complete the Look says plainly that there is no product feed")
        href = p.get_attribute("#vp", "href"); check(href.startswith("https://www.google.com/search?tbm=shop&q=") and p.get_attribute("#vp", "rel") == "noopener noreferrer", "shopping link is a real external search link", href)
        p.click("[data-col=navy]"); check("navy" in p.get_attribute("#vp", "href"), "Choose colour updates the search link")
        p.click("#sv"); check("Saved" in p.inner_text("#svm") and "navy" in (p.evaluate("localStorage.getItem('oftly.wishlist')") or ""), "Save for later stores on this device only")
    else:
        check(False, "Missing Pieces unlock text present for the test wardrobe")
    # ---- You
    go("profile"); t = p.inner_text("main")
    check("Edit Profile" in t and "My Style Profile" in t and "Looks you loved" in t, "profile sections")
    check(p.locator("#msp ~ dl dd a").count() == 6, "unsaved fields show Add, nothing invented", p.locator("#msp ~ dl dd a").count())
    p.evaluate("fetch('/api/preferences', {method: 'PUT', headers: {'content-type': 'application/json'}, body: JSON.stringify({body_type: 'Hourglass', clothing_size: 'M / 6', shoe_size: 'EU 38', silhouettes: ['Fitted', 'Flowing'], preferred_styles: ['elegant']})})")
    p.evaluate("fetch('/api/outfits', {method: 'POST', headers: {'content-type': 'application/json'}, body: JSON.stringify({name: 'Loved', item_ids: [1, 2, 3, 4]})})"); p.wait_for_timeout(300)
    p.reload(); ready(p); t = p.inner_text("main")
    check(all(v in t for v in ("Hourglass", "M / 6", "EU 38", "Fitted, Flowing", "Elegant")), "profile shows the saved values", t[:400])
    check(p.inner_text("#lovedn") == "1" and p.locator(".loved").count() == 1, "Looks you loved counts real saved outfits")
    go("settings"); check(all(p.locator(f"[name={n}]").count() for n in ("body_type", "clothing_size", "shoe_size")) and p.locator("[name=silhouettes]").count() == 5, "settings form has the new profile fields")
    check(not errs, "no page errors", errs[:3])
    b.close()
print(f"{len(passes)} checks passed, {len(fails)} failed")
for f in fails: print(" FAIL:", f)
sys.exit(1 if fails else 0)
