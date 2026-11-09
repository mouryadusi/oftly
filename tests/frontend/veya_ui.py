"""Style Me in Chromium with the REAL veya_intelligence package behind the provider, and without it.
Needs veya_intelligence importable (PYTHONPATH=<checkout of veya-intelligence>); exits 0 with a SKIP line if it is not.
Usage: PYTHONPATH=/path/to/veya-intelligence PLAYWRIGHT_BROWSERS_PATH=/opt/pw-browsers python3 tests/frontend/veya_ui.py"""
import functools, http.server, os, sys, threading
from pathlib import Path
from playwright.sync_api import sync_playwright
sys.path.insert(0, str(Path(__file__).parent))
from mock_backend import MockBackend, valid_wardrobe  # noqa: E402
from app import intelligence  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
passes, failures = [], []
def check(c, l, d=""): (passes if c else failures).append(l if c else f"{l} {d}".strip())

try:
    import veya_intelligence  # noqa: F401
except Exception:
    print("SKIP: veya_intelligence is not installed"); sys.exit(0)


def run(browser, base, mode):
    if mode: os.environ["OFTLY_INTELLIGENCE"] = mode
    else: os.environ.pop("OFTLY_INTELLIGENCE", None)
    intelligence.reset()
    be = MockBackend(items=valid_wardrobe())
    ctx = browser.new_context(viewport={"width": 1280, "height": 900}, reduced_motion="reduce")
    ctx.route("**/api/**", be.handle)
    page = ctx.new_page(); errs = []
    page.on("pageerror", lambda e: errs.append(str(e))); page.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
    page.goto(base + "/#/")
    page.wait_for_selector(".stage", timeout=10000)
    return page, be, errs, ctx


class Q(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass

srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Q, directory=str(ROOT / "frontend")))
threading.Thread(target=srv.serve_forever, daemon=True).start()
base = f"http://127.0.0.1:{srv.server_address[1]}"
with sync_playwright() as p:
    b = p.chromium.launch()
    page, be, errs, ctx = run(b, base, "veya")
    seen = 0
    for _ in range(4):                                   # a few reshuffles: at least one shown look must carry VEYA's note
        seen += page.locator(".stage .vey").count()
        if seen: break
        page.reload(); page.wait_for_selector(".stage")
    txt = page.text_content(".stage .vey") if page.locator(".stage .vey").count() else ""
    check(seen > 0 and "VEYA" in txt and "Second opinion" in txt and "optional intelligence service" in txt, "with VEYA: a look shows its second opinion, labelled", txt)
    check(page.locator(".stage").count() == 1 and not errs, "with VEYA: Style Me renders with no console errors", errs)
    ctx.close()
    page, be, errs, ctx = run(b, base, "")
    check(page.locator(".vey").count() == 0 and page.locator(".stage").count() == 1 and not errs, "without VEYA: identical screen, no second-opinion line, no errors", errs)
    ctx.close(); b.close()
os.environ.pop("OFTLY_INTELLIGENCE", None); intelligence.reset()
print(f"{len(passes)} checks passed, {len(failures)} failed")
for f in failures: print(" FAIL:", f)
sys.exit(1 if failures else 0)
