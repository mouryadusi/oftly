"""Real-browser check of the Style Me screen's response handling (Chromium via Playwright, Python).

What this IS: the real, unmodified frontend (frontend/*.js, *.css) loaded in headless Chromium, with the /api/* calls
answered by a mock. The outfit payloads are produced by running the REAL engine (backend/app/engine.py), so their shape
and wording are genuine; only the HTTP layer is simulated.
What this is NOT: an end-to-end test against the running FastAPI backend (tests/frontend/e2e.mjs does that).

Usage:  PLAYWRIGHT_BROWSERS_PATH=/opt/pw-browsers python3 tests/frontend/style_me_ui_mock.py [--shots DIR]
Exit code 0 only if every check passes.
"""
import functools
import http.server
import json
import sys
import threading
from datetime import date
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
from app import engine  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

SHOTS = Path(sys.argv[sys.argv.index("--shots") + 1]) if "--shots" in sys.argv else None
_n = 0
CTX = {"recent_outfits": {}, "prefs": {}, "today": date.today(), "rejected": set(), "affinity": {}}
CATS = [{"id": "shirts", "label": "Shirts", "slot": "top"}, {"id": "pants", "label": "Pants & Trousers", "slot": "bottom"},
        {"id": "shoes", "label": "Shoes & Footwear", "slot": "shoes"}, {"id": "bags", "label": "Bags", "slot": "bag"}]
PREFS = {"preferred_styles": [], "favorite_colors": [], "preferred_categories": [], "preferred_occasions": [], "default_occasion": "",
         "default_season": "", "onboarded": True, "walkthrough_done": True, "preferred_name": "Tester", "gender": "", "city": "",
         "use_weather": False, "fit": "", "disliked_colors": []}


def piece(name, slot, color="", **kw):
    global _n
    _n += 1
    d = {"id": _n, "name": name, "slot": slot, "category": slot, "category_label": slot.title(), "primary_color": color, "secondary_colors": [],
         "pattern": "solid", "formality": 3, "status": "available", "occasions": [], "seasons": [], "style": "", "favorite": False,
         "last_worn": None, "wear_count": 0, "image_url": None, "is_demo": False}
    d.update(kw)
    return d


def payload(items, exclude=()):
    outs, msg = engine.generate(items, CTX, 4, 1, exclude=set(exclude))
    for o in outs:
        o.pop("core_ids", None)
    return {"outfits": outs, "message": msg, "diagnosis": engine.diagnose(items), "destination": None, "weather": None}


def wardrobe():
    return [piece(n, s, c) for n, s, c in (("White shirt", "top", "white"), ("Black tee", "top", "black"), ("Red top", "top", "red"),
            ("Navy chinos", "bottom", "navy"), ("Beige trousers", "bottom", "beige"), ("Brown loafers", "shoes", "brown"),
            ("Black boots", "shoes", "black"), ("Tan tote", "bag", "tan"))]


def scenarios():
    one = [piece("Tee", "top", "white"), piece("Chinos", "bottom", "navy"), piece("Loafers", "shoes", "black")]
    only = payload(one)
    no_shoes = [piece("White shirt", "top", "white"), piece("Navy chinos", "bottom", "navy")]
    laundry = [piece("Shirt", "top", "white", status="laundry"), piece("Chinos", "bottom", "navy", status="laundry"), piece("Loafers", "shoes", status="laundry")]
    legacy = payload(no_shoes)
    legacy.pop("diagnosis")
    return [
        dict(name="missing_shoes", items=no_shoes, resp=payload(no_shoes), want=["Nearly there", "Add shoes", "Add a pair of shoes", "1 top, 1 bottom"], absent=["Dressed for"]),
        dict(name="all_laundry", items=laundry, resp=payload(laundry), want=["Everything is resting", "laundry", "Available now: nothing"], absent=["Add shoes"]),
        dict(name="exhausted", items=one, resp=payload(one, exclude={only["outfits"][0]["signature"]}), want=["seen every outfit", "seen every combination"], absent=["Nearly there", "Available now"]),
        dict(name="legacy_no_diagnosis", items=no_shoes, resp=legacy, want=["No outfit to suggest yet", "Add shoes"], absent=["seen every outfit", "Nearly there"]),
        dict(name="valid", items=wardrobe(), resp=payload(wardrobe()), want=["Dressed for", "Not for me", "Save", "Wear this", "More ways to wear it"], absent=["Nearly there", "No outfit to suggest"]),
        dict(name="server_error", items=wardrobe(), resp=("error", 500, {"detail": "Something went wrong on our side. Please try again."}),
             want=["Couldn’t build your outfits", "Something went wrong on our side"], absent=["Dressed for"]),
    ]


def serve():
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a, **k): pass
    h = functools.partial(Quiet, directory=str(ROOT / "frontend"))
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), h)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def run():
    srv = serve()
    base = f"http://127.0.0.1:{srv.server_address[1]}"
    failures, report = [], []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        for sc in scenarios():
            for width, height in ((390, 844), (1280, 800)):
                ctx = browser.new_context(viewport={"width": width, "height": height}, device_scale_factor=1, reduced_motion="reduce")   # skips the one-off preloader overlay
                page, errors, unmocked = ctx.new_page(), [], []
                page.on("pageerror", lambda e: errors.append(str(e)))

                def make_handler(sc, unmocked):
                  def handle(route, _request=None):
                    path = urlparse(route.request.url).path
                    j = lambda body, status=200: route.fulfill(status=status, content_type="application/json", body=json.dumps(body, default=str))
                    if path == "/api/auth/config": return j({"demo_enabled": False, "invite_required": False, "recovery_available": False})
                    if path == "/api/auth/me": return j({"display_name": "Tester", "email": "t@example.com"})
                    if path == "/api/categories": return j(CATS)
                    if path == "/api/preferences": return j(PREFS)
                    if path == "/api/summary": return j({"total": len(sc["items"]), "available": len(sc["items"]), "laundry": 0, "favorites": 0, "demo": 0, "saved_outfits": 0, "by_category": {}})
                    if path == "/api/items": return j({"items": [], "total": 0, "page": 1, "pages": 1})
                    if path == "/api/outfits": return j([])
                    if path == "/api/diary": return j({"month": "", "today": "2026-01-01", "days": [], "weekday_of_first": 0})
                    if path == "/api/editorial": return j({"versatile": [], "colours_to_try": [], "one_piece_ways": None, "week_edit": []})
                    if path == "/api/insights":
                        return j({"total": len(sc["items"]), "worn_30d": 0, "never_worn": len(sc["items"]), "dormant_60d": len(sc["items"]), "colours": [["white", 1]],
                                  "neutral_share": 1.0, "wears_by_week": [0] * 8, "cost_per_wear": [],
                                  "sites": [{"id": i["id"], "name": i["name"], "colour": i["primary_color"], "formality": i["formality"],
                                             "category": i["category"], "slot": i["slot"], "wears": 0} for i in sc["items"]]})
                    if path == "/api/outfits/generate":
                        r = sc["resp"]
                        return j(r[2], r[1]) if isinstance(r, tuple) else j(r)
                    unmocked.append(path)
                    return j({"detail": "not mocked"}, 404)
                  return handle
                ctx.route("**/api/**", make_handler(sc, unmocked))
                page.goto(base + "/#/")
                try:
                    page.wait_for_function("(() => { const g = document.querySelector('#gen'); const m = document.querySelector('main');"
                                           " return (g && !g.hasAttribute('aria-busy') && g.innerText.trim().length > 20) || (m && m.innerText.includes('build your outfits')); })()", timeout=8000)
                except Exception as e:  # noqa: BLE001
                    failures.append(f"{sc['name']}@{width}: screen never settled ({e.__class__.__name__})")
                text = page.inner_text("main")
                label = f"{sc['name']}@{width}"
                for w in sc["want"]:
                    if w not in text: failures.append(f"{label}: expected text not shown: {w!r} (page showed: {' '.join(text.split())[:240]!r})")
                for a in sc["absent"]:
                    if a in text: failures.append(f"{label}: unexpected text shown: {a!r}")
                if errors: failures.append(f"{label}: JS errors: {errors}")
                if unmocked: failures.append(f"{label}: unmocked API calls: {unmocked}")
                overflow = page.evaluate("document.documentElement.scrollWidth - window.innerWidth")
                if overflow > 1: failures.append(f"{label}: horizontal overflow of {overflow}px")
                if SHOTS:
                    SHOTS.mkdir(parents=True, exist_ok=True)
                    target = page.locator("#gen") if page.locator("#gen").count() else page.locator("main")
                    target.screenshot(path=str(SHOTS / f"style-me-{sc['name']}-{width}.png"))      # the Style Me panel itself
                report.append(f"{label}: {'FAIL' if any(f.startswith(label) for f in failures) else 'ok'}")
                ctx.close()
        browser.close()
    srv.shutdown()
    print("\n".join(report))
    print("\nFAILURES:" if failures else "\nAll checks passed.")
    for f in failures: print(" -", f)
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(run())
