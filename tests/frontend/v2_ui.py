"""OFTLY 2.0 real-browser journeys (headless Chromium, Playwright for Python) at phone and desktop width.

The real front end runs against MockBackend (real SQLite, engine, styling, inspiration, editorial, request and faceoff modules; the thin HTTP route
code is replicated, so FastAPI routing/auth are NOT exercised here). Covers: five-tab navigation, Today, Discover + search, saving to collections,
collection rename/cover/move/remove, a look matched against an empty and a stocked wardrobe (never claims missing pieces exist), Ask the stylist,
Face-Off, Closet Refresh, Style memory, item detail styling, and the wardrobe filter sheet.
Usage: PLAYWRIGHT_BROWSERS_PATH=/opt/pw-browsers python3 tests/frontend/v2_ui.py"""
import functools
import http.server
import sys
import threading
from pathlib import Path

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).parent))
from mock_backend import MockBackend, valid_wardrobe  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
passes, failures = [], []


def check(cond, label, detail=""):
    (passes if cond else failures).append(label if cond else f"{label} {str(detail)[:200]}".strip())


def serve():
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a, **k): pass
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(ROOT / "frontend")))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def settle(page):
    page.wait_for_function("(() => { const m = document.querySelector('main'); return m && !m.hasAttribute('aria-busy') && !m.querySelector('.skeleton') && m.innerText.trim().length > 15; })()", timeout=10000)
    page.wait_for_timeout(150)


def go(page, base, route):
    page.goto(base + "/#/" + route); page.reload(); settle(page)


def run(browser, base, w):
    tag = f"@{w}px"
    be = MockBackend(items=valid_wardrobe())
    ctx = browser.new_context(viewport={"width": w, "height": 900}, reduced_motion="reduce", has_touch=w < 700)
    ctx.route("**/api/**", be.handle); page = ctx.new_page(); errs = []
    page.on("pageerror", lambda e: errs.append(str(e)))
    page.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
    page.on("dialog", lambda d: d.accept())

    # five-tab navigation
    go(page, base, "")
    tabs = page.eval_on_selector_all("#nav a", "els => els.map(a => a.textContent.trim())")
    check(tabs == ["Style Me", "Closet", "Face-Off", "Refresh", "You"], f"exactly five tabs in order{tag}", tabs)
    for name in ("Closet", "Face-Off", "Refresh", "You", "Style Me"):
        page.click(f"#nav a:has-text('{name}')"); settle(page)
    check(page.get_attribute("#nav a.on", "aria-current") == "page" and page.text_content("#nav a.on").strip() == "Style Me", f"active tab is marked{tag}")

    # Today: story text, no raw score words, actions present, why sheet
    stage = page.text_content(".stage")
    check("Match score" not in stage and "Focal point" not in stage and "/ 100" not in stage, f"Today shows no technical score wording{tag}", stage[:120])
    check(all(page.locator(f".stage [data-act={a}]").count() >= 1 for a in ("wearnew", "save", "more", "swap", "why")), f"Wear / Save / Shuffle / Replace / Why all present{tag}")
    page.click(".stage [data-act=why]"); page.wait_for_selector("dialog.sheet[open]")
    check("Why this works" in page.text_content("dialog.sheet"), f"Why this works opens a sheet{tag}")
    page.keyboard.press("Escape"); page.wait_for_selector("dialog[open]", state="detached")
    check(page.locator("main .mod h2").count() >= 2, f"inspiration modules computed from the wardrobe{tag}")

    # Discover + search
    go(page, base, "discover")
    n_all = page.locator("#feed .lookcard").count()
    check(n_all >= 20, f"Discover shows the look catalogue in a masonry feed{tag}", n_all)
    go(page, base, "discover?group=Minimal")
    check(0 < page.locator("#feed .lookcard").count() < n_all, f"category chip filters the feed{tag}")
    page.fill("#sq", "old money aesthetic"); page.press("#sq", "Enter"); settle(page)
    check(page.locator("#feed .lookcard").count() >= 1 and "does not read pictures" in page.text_content("main"), f"search returns looks and states it matches words, not pictures{tag}")
    go(page, base, "discover?q=zzzz")
    check(page.locator("#feed").count() == 0 and "No looks match" in page.text_content("main"), f"no-match search says so{tag}")

    # save to collection (default collections are created), rename, cover, move, remove
    go(page, base, "discover?group=Everyday")
    page.click("#feed .lookcard [data-save] >> nth=0"); page.wait_for_selector("dialog.sheet[open] [data-col]")
    page.check("dialog.sheet [data-col] >> nth=0"); page.wait_for_timeout(200)
    page.click("dialog.sheet [data-close]"); settle(page)
    cols = be.requests("GET", "/api/collections")
    check(len(be.requests("PUT", "/api/collections/")) == 1, f"saving a look PUTs it into the chosen collection{tag}")
    go(page, base, "collections")
    names = page.eval_on_selector_all(".menu a b", "els => els.map(e => e.textContent)")
    check("Everyday Style" in names and "College Fits" in names, f"default collections exist{tag}", names)
    page.click(".menu a:has-text('Everyday Style')"); settle(page)
    check(page.locator("#clooks .lookcard").count() == 1, f"saved look appears in the collection{tag}")
    page.click("#rencol"); page.fill("#rn", "Weekend Edit"); page.click("#rf button[type=submit]"); settle(page)
    check("Weekend Edit" in page.text_content("h1"), f"collection can be renamed{tag}")
    page.click("[data-cover]"); settle(page)
    check("Cover" in page.text_content("[data-cover]"), f"a saved look can be made the cover{tag}")
    page.click("[data-move]"); page.wait_for_selector("dialog.sheet[open] [data-to]"); page.click("dialog.sheet [data-to] >> nth=0"); settle(page)
    check(page.locator("#clooks .lookcard").count() == 0, f"moving a look removes it from this collection{tag}")
    with be._db() as c:
        check(c.execute("SELECT COUNT(*) FROM collection_looks").fetchone()[0] == 1, f"...and it now lives in exactly one other collection{tag}")

    # a look against a stocked wardrobe, and against an empty one
    go(page, base, "look/white-denim")
    check(page.locator(".pieces-list li").count() == 3 and "Built from your wardrobe" in page.text_content("#lstatus") or "Closest match" in page.text_content("#lstatus"), f"look matches owned pieces{tag}", page.text_content("#lstatus"))
    go(page, base, "look/airport-comfort")
    check(page.locator("#sharelook").count() == 1 and page.locator(".masonry .lookcard").count() >= 1, f"look page has Share and similar looks{tag}")
    # Ask the stylist
    go(page, base, "ask?q=" + "Style my white shirt for work")
    check("rule-based" in page.text_content("main") and "White shirt" in page.text_content("main") and page.locator(".stage").count() == 1, f"stylist request shows what it understood and a real outfit{tag}", page.text_content("main")[:200])
    go(page, base, "")
    page.fill("#askbar", "weekend outfit"); page.press("#askbar", "Enter"); settle(page)
    check(page.url.endswith("ask?q=weekend%20outfit"), f"Today's ask box opens the stylist{tag}", page.url)

    # Face-Off
    go(page, base, "faceoff")
    page.click("[data-pick=a] >> nth=0"); page.wait_for_timeout(600)
    posts = be.requests("POST", "/api/faceoffs")
    check(len(posts) == 1 and posts[0]["body"]["choice"] == "a" and posts[0]["body"]["ai_pick"] in ("a", "b", "tie"), f"Face-Off stores the person's choice separately from the suggestion{tag}", posts)

    # Closet Refresh and Style memory
    go(page, base, "refresh")
    check(all(h in page.text_content("main") for h in ("Underused items", "Style Differently", "Missing Pieces")) and "does not list products or prices it cannot verify" in page.text_content("main"), f"Closet Refresh is real-data and does not invent products{tag}")
    go(page, base, "memory")
    check("1 like" in page.text_content("main"), f"Style memory reflects the Face-Off like{tag}", page.text_content("main")[:300])
    page.click("#forget"); settle(page)
    check("0 likes" in page.text_content("main"), f"Style memory can be cleared{tag}")

    # item detail + wardrobe filter sheet
    go(page, base, "item/1")
    check(all(h in page.text_content("main") for h in ("How to style this", "Your style opportunities")) and page.locator("#edit").count() == 1, f"item page has styling sections and an edit form{tag}")
    go(page, base, "wardrobe")
    n0 = page.locator(".gal3 .gcard").count()
    page.click("#wsearch"); page.click("#fbtn"); page.wait_for_selector("dialog.sheet[open] #flt"); page.select_option("#flt [name=color]", "white"); page.click("#flt button[type=submit]"); settle(page)
    check(0 < page.locator(".gal3 .gcard").count() < n0 and "Filters (1)" in page.text_content("#fcount"), f"filter sheet narrows the wardrobe and shows a count{tag}")
    if page.locator("#wsrow[hidden]").count(): page.click("#wsearch")
    page.click("#fbtn"); page.click("#fclear"); settle(page)
    check(page.locator(".gal3 .gcard").count() == n0, f"clear all restores the wardrobe{tag}")

    check(not errs, f"no console or page errors{tag}", errs[:3])
    # (last: creating another MockBackend switches the shared data directory)
    empty = MockBackend(items=[]); ctx2 = browser.new_context(viewport={"width": w, "height": 900}, reduced_motion="reduce"); ctx2.route("**/api/**", empty.handle); p2 = ctx2.new_page()
    p2.goto(base + "/#/look/white-denim"); settle(p2)
    txt = p2.text_content("main")
    check("Not possible yet" in txt and p2.locator(".pieces-list li.missing").count() == 3 and p2.locator("#wearlook").count() == 0, f"empty wardrobe: all pieces shown as missing, no save-as-outfit{tag}", txt[:150])
    ctx2.close()

    ctx.close()


def onboarding(browser, base):
    be = MockBackend(items=[], prefs={"walkthrough_done": False})
    ctx = browser.new_context(viewport={"width": 390, "height": 844}, reduced_motion="reduce"); ctx.route("**/api/**", be.handle); page = ctx.new_page(); errs = []
    page.on("pageerror", lambda e: errs.append(str(e)))
    page.goto(base + "/#/"); settle(page)
    check("#/start" in page.url, "new account is taken to onboarding")
    dots = page.locator(".dots li").count()
    check(dots == 6, "onboarding has the optional accessibility step plus five steps", dots)
    page.click("#next"); settle(page)                                  # skip the optional accessibility step
    seen = []
    for _ in range(5):
        seen.append(page.text_content("main h1")); nxt = page.locator("#next")
        if nxt.count(): nxt.click(); page.wait_for_timeout(200)
    check(len(set(seen)) == 5 and any("inspiration" in x.lower() for x in seen), "five distinct steps, including inspiration", seen)
    check(not errs, "onboarding runs without errors", errs[:2])
    ctx.close()


def main():
    srv = serve(); base = f"http://127.0.0.1:{srv.server_address[1]}"
    with sync_playwright() as p:
        b = p.chromium.launch()
        for w in (390, 1280):
            run(b, base, w)
        onboarding(b, base)
        b.close()
    print(f"{len(passes)} checks passed, {len(failures)} failed")
    for f in failures: print(" FAIL:", f)
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
