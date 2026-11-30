"""Real-browser check of the Style Me ACTIONS: Save, Not for me, Swap (replace one garment), Wear today, weather unavailable.

The real, unmodified front end runs in headless Chromium. The API is the stateful MockBackend (tests/frontend/mock_backend.py):
real SQLite + real engine + real pydantic request models, so every click changes real state that the next request reads.
NOT an end-to-end test of FastAPI/auth (see that file's docstring). Exit code 0 only if every check passes.

Usage: PLAYWRIGHT_BROWSERS_PATH=/opt/pw-browsers python3 tests/frontend/style_me_actions.py [--shots DIR]
"""
import functools
import http.server
import re
import sys
import threading
from pathlib import Path

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).parent))
from mock_backend import MockBackend, valid_wardrobe  # noqa: E402

from app import service  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
SHOTS = Path(sys.argv[sys.argv.index("--shots") + 1]) if "--shots" in sys.argv else None
failures, passes = [], []


def check(cond, label, detail=""):
    (passes if cond else failures).append(label if cond else f"{label} {detail}".strip())


def serve():
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a, **k): pass
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(ROOT / "frontend")))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def new_page(browser, backend, base, width, height=844):
    ctx = browser.new_context(viewport={"width": width, "height": height}, reduced_motion="reduce")
    page = ctx.new_page()
    page.errors, page.console_errors = [], []
    page.on("pageerror", lambda e: page.errors.append(str(e)))
    page.on("console", lambda m: page.console_errors.append(m.text) if m.type == "error" else None)
    ctx.route("**/api/**", backend.handle)
    page.goto(base + "/#/")
    page.wait_for_function("(() => { const g = document.querySelector('#gen'); return g && !g.hasAttribute('aria-busy') && g.innerText.trim().length > 20; })()", timeout=10000)
    return ctx, page


def stage_names(page):
    return page.eval_on_selector_all(".stage figure.piece b", "els => els.map(e => e.textContent)")


def stage_ref(page):
    return page.get_attribute(".stage .look-panel", "data-ref")


def run_width(browser, base, width):
    tag = f"@{width}"
    # ---------------------------------------------------------------- Save, Wear today, Not for me, Swap on a valid wardrobe
    be = MockBackend(items=valid_wardrobe())
    ctx, page = new_page(browser, be, base, width)
    ref0, names0 = stage_ref(page), stage_names(page)
    check(len(names0) >= 3 and "Dressed for" in page.inner_text("#gen"), f"valid wardrobe shows an outfit{tag}", names0)

    # Save
    page.click(".stage [data-act=save]")
    page.wait_for_function("document.querySelector('#toast').textContent.includes('Saved to Outfits')", timeout=5000)
    posts = be.requests("POST", "/api/outfits")
    check(any(r["path"] == "/api/outfits" and r["body"]["item_ids"] and r["body"]["name"] for r in posts), f"Save sends POST /api/outfits with items and a name{tag}")
    check(any(r["path"] == "/api/feedback" and r["body"]["action"] == "like" for r in be.requests("POST", "/api/feedback")), f"Save records a 'like'{tag}")
    with be._db() as c:
        saved = c.execute("SELECT COUNT(*) FROM outfits").fetchone()[0]
        like = c.execute("SELECT COUNT(*) FROM feedback WHERE action='like' AND signature=?", (ref0,)).fetchone()[0]
    check(saved == 1 and like == 1, f"Save persisted one outfit and a like in the database{tag}", (saved, like))
    page.goto(base + "/#/outfits")
    page.wait_for_selector("main a.card[href^='#/outfit/']", timeout=5000)
    card = page.inner_text("main a.card")
    check("Saved outfits" in page.inner_text("main h1") and "pieces" in card and page.locator("main a.card").count() == 1, f"saved outfit appears on the Saved outfits page{tag}", card)
    page.click("main a.card")
    page.wait_for_selector("main .outfit", timeout=5000)
    check(all(n in page.inner_text("main .outfit") for n in names0), f"opening the saved outfit shows all of its garments{tag}")
    page.goto(base + "/#/")
    page.wait_for_function("(() => { const g = document.querySelector('#gen'); return g && !g.hasAttribute('aria-busy') && g.innerText.trim().length > 20; })()", timeout=10000)

    # Wear today
    ref1 = stage_ref(page)
    page.click(".stage [data-act=wearnew]")
    page.wait_for_function("document.querySelector('#toast').textContent.includes('Logged as worn today')", timeout=5000)
    check(any(r["path"].endswith("/wear") for r in be.requests("POST")), f"Wear today sends POST /api/outfits/{{id}}/wear{tag}")
    with be._db() as c:
        worn = c.execute("SELECT COUNT(*) FROM calendar WHERE worn=1").fetchone()[0]
        wear_fb = c.execute("SELECT COUNT(*) FROM feedback WHERE action='wear' AND signature=?", (ref1,)).fetchone()[0]
    check(worn == 1 and wear_fb == 1, f"Wear today persisted a worn entry and wear feedback{tag}", (worn, wear_fb))

    # Not for me: the UI removes it AND the real engine never returns that combination again
    page.goto(base + "/#/")
    page.wait_for_function("(() => { const g = document.querySelector('#gen'); return g && !g.hasAttribute('aria-busy') && g.innerText.trim().length > 20; })()", timeout=10000)
    ref2, ids2 = stage_ref(page), None
    page.click(".stage [data-act=reject]")
    page.wait_for_function(f"!document.querySelector('.stage') || document.querySelector('.stage .look-panel').dataset.ref !== '{ref2}'", timeout=5000)
    rej = [r for r in be.requests("POST", "/api/feedback") if r["body"]["action"] == "reject"]
    check(len(rej) == 1 and sorted(rej[0]["body"]["item_ids"]) == sorted(int(x) for x in ref2.split("-")), f"Not for me sends a reject for exactly the shown pieces{tag}", rej)
    check(ref2 not in page.inner_text("#gen"), f"rejected outfit disappears from the screen{tag}")
    with be._db() as c:
        for seed in range(12):
            r = service.style_me(c, count=8, seed=seed)
            if ref2 in {o["signature"] for o in r["outfits"]}:
                check(False, f"rejected combination is never suggested again{tag}", f"seed {seed}")
                break
        else:
            check(True, f"rejected combination is never suggested again (12 seeds){tag}")

    # Swap (replace one garment)
    page.goto(base + "/#/")
    page.wait_for_function("(() => { const g = document.querySelector('#gen'); return g && !g.hasAttribute('aria-busy') && g.innerText.trim().length > 20; })()", timeout=10000)
    before = stage_names(page)
    swap_btn = page.locator(".stage [data-act=swap]").first
    swapped_name = before[0]
    swap_btn.click()
    page.wait_for_selector("#dlg[open] .alts button", timeout=5000)
    alts = be.requests("POST", "/api/outfits/alternatives")
    check(len(alts) == 1 and alts[0]["body"]["replace_id"] in alts[0]["body"]["item_ids"], f"Swap asks for alternatives of one piece in the outfit{tag}")
    modal_text = page.inner_text("#dlg")
    check("rest of the outfit stays the same" in modal_text and swapped_name in modal_text, f"swap dialog names the piece and promises the rest stays{tag}")
    if width <= 430 and SHOTS:
        page.screenshot(path=str(SHOTS / f"style-me-swap-dialog-{width}.png"))
    page.click("#dlg .alts button")
    page.wait_for_function("!document.querySelector('#dlg[open]')", timeout=5000)
    page.wait_for_function(f"!Array.from(document.querySelectorAll('.stage figure.piece b')).some(e => e.textContent === {swapped_name!r})", timeout=5000)
    after = stage_names(page)
    check(len(after) == len(before) and sum(a != b for a, b in zip(sorted(before), sorted(after))) >= 1 and set(before) - set(after) == {swapped_name}, f"Swap replaces exactly the chosen garment and keeps the rest{tag}", (before, after))
    check(any(r["path"] == "/api/outfits/evaluate" for r in be.requests("POST")), f"Swap re-scores the new combination{tag}")

    # honesty + cleanliness
    bad = [r for r in be.log if r["path"].startswith("/api/") and r["path"] not in {"/api/auth/config", "/api/auth/me"} and False]
    check(not page.errors and not page.console_errors, f"no JavaScript or console errors during all actions{tag}", page.errors + page.console_errors)
    overflow = page.evaluate("document.documentElement.scrollWidth - window.innerWidth")
    check(overflow <= 1, f"no horizontal overflow{tag}", overflow)
    ctx.close()

    # ---------------------------------------------------------------- weather unavailable (opted in, service down)
    be = MockBackend(items=valid_wardrobe(), prefs={"use_weather": True, "city": "Oslo"})
    ctx, page = new_page(browser, be, base, width)
    text = page.inner_text("main")
    check("Dressed for" in text and len(stage_names(page)) >= 3, f"weather unavailable: outfits still shown{tag}")
    wx = page.inner_text("#wxcard")
    check("No forecast right now" in wx and "won’t guess" in wx and not re.search(r"\d\s*°", wx), f"weather unavailable: says so and invents no temperature{tag}", wx[:200])
    check("No weather was used" in page.inner_text(".stage"), f"weather unavailable: outfit explanation says no weather was used{tag}")
    check(not page.errors and not page.console_errors, f"weather unavailable: no console errors{tag}", page.errors + page.console_errors)
    if SHOTS and width in (390, 1280):
        page.screenshot(path=str(SHOTS / f"style-me-weather-unavailable-{width}.png"), full_page=False)
    ctx.close()

    # ---------------------------------------------------------------- last outfit rejected until none remain -> diagnosis, not blank
    be = MockBackend(items=[dict(name="Tee", category="tshirts", primary_color="white"), dict(name="Chinos", category="pants", primary_color="navy"),
                            dict(name="Loafers", category="shoes", primary_color="black")])
    ctx, page = new_page(browser, be, base, width)
    page.click(".stage [data-act=reject]")
    page.wait_for_function("!document.querySelector('#gen .stage') && document.querySelector('#gen').innerText.toLowerCase().includes('rejected every combination')", timeout=8000)
    t = page.inner_text("#gen")
    check("rejected every combination" in t.lower() and not page.locator("#gen .stage").count(), f"rejecting the only possible outfit never brings it back and says every combination was rejected{tag}", t[:200])
    check(not page.errors and not page.console_errors, f"empty state after rejection: no console errors{tag}", page.errors + page.console_errors)
    ctx.close()


def main():
    srv = serve()
    base = f"http://127.0.0.1:{srv.server_address[1]}"
    if SHOTS:
        SHOTS.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch()
        for width in (390, 768, 1280):
            run_width(browser, base, width)
        browser.close()
    srv.shutdown()
    print(f"{len(passes)} checks passed, {len(failures)} failed")
    for f in failures:
        print(" FAIL:", f)
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
