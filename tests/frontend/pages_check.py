"""Real-browser checks for Help & support, Privacy, Terms, Community and Get the app (the real, unmodified front end in
headless Chromium; API = tests/frontend/mock_backend.py, see its docstring for what that does and does not prove).

Covers: every page renders signed in and signed out with no console errors; Help search and section links work; contact is shown only
when a valid one is configured and an unsafe one is never rendered; Privacy/Terms have no unfilled placeholders and every in-app link
resolves; Community has no dead buttons and no invented activity; Get the app shows store buttons only for verified-looking URLs,
shows the install button only when the browser offers it, and opens the guide for the visitor's device.
Usage: PLAYWRIGHT_BROWSERS_PATH=/opt/pw-browsers python3 tests/frontend/pages_check.py [--shots DIR]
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

ROOT = Path(__file__).resolve().parents[2]
SHOTS = Path(sys.argv[sys.argv.index("--shots") + 1]) if "--shots" in sys.argv else None
passes, failures = [], []
ROUTES = {"", "help", "privacy", "terms", "community", "app", "login", "register", "forgot", "settings", "add", "wardrobe", "outfits", "planner"}


def check(cond, label, detail=""):
    (passes if cond else failures).append(label if cond else f"{label} {detail}".strip())


def serve():
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a, **k): pass
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(ROOT / "frontend")))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def open_page(browser, base, route, signed_in=True, contact="", ua=None, width=1280, height=900, items=True):
    kw = {"viewport": {"width": width, "height": height}, "reduced_motion": "reduce"}
    if ua: kw["user_agent"] = ua
    ctx = browser.new_context(**kw)
    be = MockBackend(items=valid_wardrobe() if items else [], signed_in=signed_in, support_contact=contact)
    ctx.route("**/api/**", be.handle)
    page = ctx.new_page()
    page.errs = []
    page.on("pageerror", lambda e: page.errs.append(str(e)))
    # a signed-out visitor legitimately gets 401 from /api/auth/me (the real app does too); every other console error is a failure
    page.on("console", lambda m: page.errs.append(m.text) if m.type == "error" and not (not signed_in and "401" in m.text) else None)
    page.goto(f"{base}/#/{route}")
    page.wait_for_selector("main article.info", timeout=8000)
    return ctx, page


def internal_links(page):
    return sorted({h for h in page.eval_on_selector_all("main a[href^='#/']", "els => els.map(e => e.getAttribute('href'))")})


def run(browser, base):
    titles = {"help": "Help & support", "privacy": "Privacy policy", "terms": "Terms of use", "community": "Community", "app": "Get the app"}

    # ---------------------------------------------------------------- every page, signed in and signed out
    for signed in (True, False):
        for r, t in titles.items():
            ctx, page = open_page(browser, base, r, signed_in=signed)
            tag = f"#/{r} {'signed in' if signed else 'signed out'}"
            check(page.inner_text("main h1").strip().lower() == t.lower(), f"{tag}: shows its heading", page.inner_text("main h1"))
            check(page.locator("main .empty h2").count() == 0 and not page.errs, f"{tag}: no error screen and no console errors", page.errs)
            check(page.evaluate("document.documentElement.scrollWidth - innerWidth") <= 1, f"{tag}: no horizontal overflow")
            check("{{" not in page.inner_text("main") and "undefined" not in page.inner_text("main"), f"{tag}: no unfilled placeholder or 'undefined'")
            if SHOTS and signed and r in ("help", "app"):
                SHOTS.mkdir(parents=True, exist_ok=True); page.screenshot(path=str(SHOTS / f"{r}-1280.png"))
            ctx.close()

    # ---------------------------------------------------------------- Help
    ctx, page = open_page(browser, base, "help")
    n_all = page.locator(".faq").count()
    check(n_all >= 25, "Help: has a substantial set of answers", n_all)
    for need in ("Getting started", "Adding and categorising garments", "Using Style Me", "Understanding recommendations", "Managing preferences",
                 "Weather and destination planning", "Account and privacy", "Troubleshooting", "Contact support"):
        check(need in page.inner_text("main"), f"Help: section '{need}' present")
    page.fill("#hs", "laundry")
    shown = page.locator(".faq:visible").count()
    check(0 < shown < n_all and "found" in page.inner_text("#hs-n"), "Help: search narrows the answers and reports the count", (shown, page.inner_text("#hs-n")))
    check(page.locator(".faq:visible").first.evaluate("e => e.open"), "Help: matching answer opens automatically")
    page.fill("#hs", "zzzzqq")
    check(page.locator(".faq:visible").count() == 0 and "No answers match" in page.inner_text("#hs-n"), "Help: unmatched search says so instead of going blank")
    page.fill("#hs", "")
    check(page.locator(".faq:visible").count() == n_all, "Help: clearing the search restores everything")
    page.click("button[data-goto=weather]")
    page.wait_for_timeout(1800)       # smooth scrolling takes about a second
    check(page.evaluate("document.getElementById('weather').getBoundingClientRect().top") < 300, "Help: section chip scrolls to its section")
    t = page.inner_text("#contact")
    check("No support contact has been set up" in t and "OFTLY_SUPPORT_CONTACT" in t and page.locator("#contact a").count() == 0, "Help: with no contact configured it says so and invents none", t[:160])
    bad = [l for l in internal_links(page) if l.split("?")[0].lstrip("#/").split("/")[0] not in ROUTES]
    check(not bad, "Help: every in-app link points at a real route", bad)
    ctx.close()
    ctx, page = open_page(browser, base, "help", contact="help@example.com")
    check(page.locator("#contact a[href='mailto:help@example.com']").count() == 1, "Help: configured email contact appears as a mailto link")
    ctx.close()
    ctx, page = open_page(browser, base, "help", contact="https://example.com/contact")
    check(page.locator("#contact a[href='https://example.com/contact'][rel~=noopener]").count() == 1, "Help: configured https contact opens safely")
    ctx.close()
    for evil in ("javascript:alert(1)", "http://example.com", "x\" onmouseover=\"y"):
        ctx, page = open_page(browser, base, "help", contact=evil)
        check(page.locator("main a[href^='javascript'], main a[href^='http:'], #contact a").count() == 0 and "No support contact" in page.inner_text("#contact"), f"Help: unsafe contact {evil!r} is never rendered")
        ctx.close()

    # ---------------------------------------------------------------- Privacy and Terms
    for r, must in (("privacy", ["What OFTLY stores", "Open-Meteo", "Security measures", "Deleting your data", "How long data is kept", "Your rights", "Photographs",
                                 "does not encrypt", "no automatic expiry"]),
                    ("terms", ["Acceptable use", "Your content", "Styling recommendations", "Suspension and deletion", "Liability", "Governing law",
                               "have not been specified"])):
        ctx, page = open_page(browser, base, r, contact="help@example.com")
        txt = page.inner_text("main")
        check(all(m.lower() in txt.lower() for m in must), f"{r}: covers the required topics", [m for m in must if m.lower() not in txt.lower()])
        check("not yet been reviewed by a lawyer" in txt, f"{r}: says plainly that it is a draft pending legal review")
        check(page.locator(".legal").count() == 1 and f"Version" in page.inner_text(".legal"), f"{r}: shows version and date")
        check(page.locator("main a[href='mailto:help@example.com']").count() >= 1, f"{r}: shows the configured contact")
        ctx.close()
        ctx, page = open_page(browser, base, r)
        check("no support contact has been set up" in page.inner_text("main"), f"{r}: with no contact configured it says so")
        first = page.locator("button[data-goto]").nth(2)
        target = first.get_attribute("data-goto"); first.click(); page.wait_for_timeout(1800)
        check(page.evaluate(f"document.getElementById('{target}').getBoundingClientRect().top") < 300, f"{r}: section chip scrolls to its section")
        ctx.close()

    # ---------------------------------------------------------------- Community
    ctx, page = open_page(browser, base, "community")
    txt = page.inner_text("main")
    check("Not available yet" in txt and "no community server" in txt, "Community: states plainly that sharing does not exist yet")
    check(page.locator("main button").count() == 0, "Community: contains no buttons at all (so no button that does nothing)")
    check(not re.search(r"\b(likes?|followers?|members?|trending|comments?)\b\s*[:·]?\s*\d|\d+\s+(likes?|followers?|members?|posts?)", txt, re.I), "Community: no fabricated activity or engagement numbers")
    check(re.search(r"11 pieces in your wardrobe", txt) is not None and page.locator(".mine .dot").count() >= 3, "Community: signed-in style summary is computed from the user's real wardrobe (11 pieces)", txt[:300])
    check("Nothing here is shared" in txt, "Community: says the summary is not shared")
    ctx.close()
    ctx, page = open_page(browser, base, "community", signed_in=False)
    check(page.locator("main a[href='#/login']").count() == 1 and "pieces in your wardrobe" not in page.inner_text("main"), "Community: signed out is invited to sign in, sees no personal data")
    ctx.close()
    ctx, page = open_page(browser, base, "community", items=False)
    check("Add some garments" in page.inner_text("main"), "Community: signed in with an empty wardrobe is pointed to Add item")
    ctx.close()

    # ---------------------------------------------------------------- Get the app
    ctx, page = open_page(browser, base, "app")
    txt = page.text_content("main")      # raw text: CSS upper-cases the badges
    check("Planned, not published" in txt and page.locator(".avail").count() == 4, "App: native apps are labelled planned / not published")
    check(page.locator("main a[href*='apps.apple.com'], main a[href*='play.google.com']").count() == 0, "App: no store links invented")
    check(page.locator("#pwa-install").is_hidden(), "App: no Install button when the browser offers no installation")
    check(page.locator("main button:visible").count() == 0, "App: no visible button that could do nothing")
    # real install flow: the browser's beforeinstallprompt event
    page.evaluate("""() => { window.__prompted = 0; const e = new Event('beforeinstallprompt'); e.prompt = () => { window.__prompted++; return Promise.resolve(); };
                            e.userChoice = Promise.resolve({ outcome: 'accepted' }); window.dispatchEvent(e); }""")
    check(page.locator("#pwa-install").is_visible(), "App: Install button appears when the browser offers installation")
    page.click("#pwa-install")
    page.wait_for_timeout(150)
    check(page.evaluate("window.__prompted") == 1 and page.locator("#pwa-install").is_hidden(), "App: Install button calls the browser's install prompt once, then hides")
    # store links: only verified-looking URLs may ever appear
    for key, url, ok in (("ios", "https://apps.apple.com/app/id1234567890", True), ("android", "https://play.google.com/store/apps/details?id=app.oftly", True),
                         ("ios", "https://evil.example/app", False), ("android", "javascript:alert(1)", False), ("ios", "http://apps.apple.com/x", False)):
        page.evaluate("([k,u]) => { OFTLY_CONTENT.app.stores = {ios:'', android:'', [k]:u}; pageApp(); }", [key, url])
        n = page.locator(f"main a.btn.primary[href='{url}']").count()
        check((n == 1) == ok, f"App: store link {url!r} is {'shown' if ok else 'refused'}", n)
    page.evaluate("OFTLY_CONTENT.app.stores = {ios:'', android:''}")
    ctx.close()
    for name, ua, want in (("iPhone", "Mozilla/5.0 (iPhone; CPU iPhone OS 17_5 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.5 Mobile/15E148 Safari/604.1", "iPhone and iPad"),
                           ("Samsung", "Mozilla/5.0 (Linux; Android 14; SM-S918B) AppleWebKit/537.36 (KHTML, like Gecko) SamsungBrowser/25.0 Chrome/121.0.0.0 Mobile Safari/537.36", "Samsung Internet"),
                           ("Android", "Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Mobile Safari/537.36", "Android phones"),
                           ("Desktop", None, "Windows, Mac and Linux")):
        ctx, page = open_page(browser, base, "app", ua=ua, width=390 if ua else 1280)
        opened = page.locator(".faq[open] summary").all_inner_texts()
        check(len(opened) == 1 and want in opened[0] and "this device" in opened[0], f"App: {name} visitor gets their own install guide opened first", opened)
        ctx.close()

    # ---------------------------------------------------------------- every in-app link and the footer resolve, from every info page
    seen = set()
    for r in titles:
        ctx, page = open_page(browser, base, r)
        for href in internal_links(page) + page.eval_on_selector_all("footer a", "els => els.map(e => e.getAttribute('href'))"):
            if href in seen: continue
            seen.add(href)
            page.goto(base + "/" + href); page.wait_for_timeout(250)
            ok = page.locator("main h1, main h2").count() > 0 and page.locator("main .empty h2").count() == 0
            check(ok, f"link {href} opens a working page", page.inner_text("main")[:80])
        ctx.close()
    # sign-up consent links land on the real documents
    ctx = browser.new_context(reduced_motion="reduce"); be = MockBackend(signed_in=False); ctx.route("**/api/**", be.handle); page = ctx.new_page()
    page.goto(f"{base}/#/register"); page.wait_for_selector(".consent a")
    hrefs = page.eval_on_selector_all(".consent a", "els => els.map(e => e.getAttribute('href'))")
    check(hrefs == ["#/privacy", "#/terms"], "Register: consent links point at Privacy and Terms", hrefs)
    page.goto(f"{base}/#/privacy"); page.wait_for_selector("article.info")
    check("What OFTLY stores" in page.inner_text("main"), "Register: the Privacy link now opens the real policy (it used to fail)")
    ctx.close()


def main():
    srv = serve()
    base = f"http://127.0.0.1:{srv.server_address[1]}"
    with sync_playwright() as p:
        browser = p.chromium.launch()
        run(browser, base)
        browser.close()
    srv.shutdown()
    print(f"{len(passes)} checks passed, {len(failures)} failed")
    for f in failures: print(" FAIL:", f)
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
