"""Today must never be blank: small, lopsided and empty wardrobes, failure + retry, refresh after adding an item. Mock API + real service/engine/fallback + real frontend."""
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
def run(b, items, fn, fail_generate=False, notfound=()):
    be = MockBackend(items=items, signed_in=True); c = b.new_context(viewport={"width": 390, "height": 800}); errs = []
    c.add_init_script("try{sessionStorage.setItem('oftly.opening','1');localStorage.setItem('oftly.opening','1')}catch(e){}")
    state = {"fail": fail_generate}
    def h(route, req):
        if state["fail"] and "/outfits/generate" in req.url: return route.fulfill(status=500, content_type="application/json", body='{"detail":"The styling service had a problem."}')
        if any(n in req.url for n in notfound): return route.fulfill(status=404, content_type="text/plain", body="Not Found")      # what a shadowed route looks like
        return be.handle(route, req)
    c.route("**/api/**", h); c.route("**/media/**", lambda r: r.fulfill(status=404)); p = c.new_page(); p.on("pageerror", lambda e: errs.append(str(e)))
    p.goto(base + "/#/"); p.wait_for_timeout(2500); fn(p, be, state); check(not errs, "no page errors", errs[:2]); c.close()
with sync_playwright() as pw:
    b = pw.chromium.launch()
    def empty(p, be, st):
        t = p.inner_text("main")
        check(p.locator(".idea").count() >= 4 and "nothing below is in your wardrobe" in t, "empty wardrobe shows sample ideas, marked as not owned", t[:200])
        check("Add your first item" in t, "empty wardrobe still offers Add item")
    run(b, [], empty)
    def two(p, be, st):
        p.wait_for_selector(".stage", timeout=10000); t = p.inner_text("main")
        check(p.locator(".stage .piece").count() == 3 and p.locator(".piece.sug").count() == 1, "shirt + jeans, no shoes: outfit with 2 owned pieces and 1 dashed suggestion")
        check("Suggested, not in your wardrobe" in t and "Missing: shoes" in t, "the suggestion is labelled as not owned")
        check(p.locator("[data-act=wearnew]").count() >= 1 and p.locator("[data-act=save]").count() >= 1, "wear / save actions are present")
        # add shoes -> suggestions refresh
        p.evaluate("api('/items', {method: 'POST', body: {name: 'White sneakers', category: 'shoes', primary_color: 'white', formality: 2}})"); p.goto(base + "/#/wardrobe"); p.wait_for_timeout(500); p.goto(base + "/#/"); p.wait_for_selector(".stage", timeout=10000); p.wait_for_timeout(500)
        check(p.locator(".piece.sug").count() == 0 and p.locator(".stage .piece").count() >= 3, "adding shoes updates Today to a complete outfit without a reload")
    run(b, [it("White shirt", "shirts", "white"), it("Blue jeans", "jeans_shorts", "denim")], two)
    def one(p, be, st):
        p.wait_for_selector(".stage", timeout=10000)
        check(p.locator(".stage .piece:not(.sug)").count() == 1 and p.locator(".piece.sug").count() >= 1, "a single garment still gets an outfit with labelled partner ideas")
    run(b, [it("Navy tee", "tshirts", "navy", 2)], one)
    def bag(p, be, st):
        check(p.locator(".idea").count() >= 4, "only a bag: sample ideas shown instead of a blank screen")
    run(b, [it("Tote", "bags", "black")], bag)
    def fail(p, be, st):
        check("Couldn’t build your outfits" in p.inner_text("main") and p.locator("button:has-text('Try again')").count() == 1, "a styling failure shows a clear message and Try again")
        st["fail"] = False; p.click("button:has-text('Try again')"); p.wait_for_selector(".stage", timeout=10000)
        check(p.locator(".stage").count() == 1, "Try again recovers")
    run(b, [it("White shirt", "shirts", "white"), it("Blue jeans", "jeans_shorts", "denim")], fail, fail_generate=True)
    def full(p, be, st):
        p.wait_for_selector(".stage", timeout=10000)
        check(p.locator(".piece.sug").count() == 0 and "Missing:" not in p.inner_text("main"), "a complete wardrobe shows no suggested additions")
        p.click("[data-act=more]"); p.wait_for_timeout(800); check(p.locator(".stage").count() == 1, "Shuffle gives another outfit")
    run(b, [it("White shirt", "shirts", "white"), it("Black trousers", "pants", "black"), it("White sneakers", "shoes", "white")], full)
    SIX = [it("Beige tailored-fit pullover", "tops_blouses", "beige"), it("Grey mesh sneakers", "shoes", "grey", 2), it("Silver trousers", "pants", "silver"),
           it("Ice-blue baggy jeans", "jeans_shorts", "ice blue", 2), it("Solid button-down casual shirt", "shirts", "white"), it("Brule regular-fit T-shirt", "tshirts", "Brule", 2)]
    def six(p, be, st):
        p.wait_for_selector(".stage", timeout=10000)
        t = p.inner_text("main")
        check("That didn’t load" not in t and "Not Found" not in t, "Today does not show 'That didn't load / Not Found'", t[:120])
        check(p.locator(".alts .card, .alt, [data-act=pick]").count() >= 2 or t.lower().count("option 0") >= 2, "several alternative outfits are listed", t.lower().count("option 0"))
        check(p.locator(".stage .piece:not(.sug)").count() == 3 and p.locator(".piece.sug").count() == 0, "featured outfit is three owned pieces, nothing pretended")
        p.reload(); p.wait_for_selector(".stage", timeout=10000); check(p.locator(".stage .piece").count() == 3, "reload keeps Today working")
        p.click("[data-act=more]"); p.wait_for_timeout(700); check(p.locator(".stage").count() == 1, "regenerate works")
    run(b, SIX, six, notfound=("/api/editorial", "/api/insights"))
    def six_nf_all(p, be, st):
        pass
    b.close()
print(f"{len(passes)} checks passed, {len(fails)} failed")
for f in fails: print(" FAIL:", f)
sys.exit(1 if fails else 0)
