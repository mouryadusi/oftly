"""Today page insight tile "Worth a look": wardrobe gaps and possible duplicates, shown from real data, absent when there is nothing to say."""
import functools, http.server, sys, threading
from pathlib import Path
from playwright.sync_api import sync_playwright
sys.path.insert(0, str(Path(__file__).parent))
from mock_backend import MockBackend, valid_wardrobe  # noqa: E402
ROOT = Path(__file__).resolve().parents[2]
passes, failures = [], []
def check(c, l, d=""): (passes if c else failures).append(l if c else f"{l} {d}".strip())
class Q(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Q, directory=str(ROOT / "frontend")))
threading.Thread(target=srv.serve_forever, daemon=True).start()
base = f"http://127.0.0.1:{srv.server_address[1]}"

def today(browser, items, width=390):
    be = MockBackend(items=items)
    ctx = browser.new_context(viewport={"width": width, "height": 900}, reduced_motion="reduce"); ctx.route("**/api/**", be.handle)
    page = ctx.new_page(); errs = []
    page.on("pageerror", lambda e: errs.append(str(e))); page.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
    page.goto(base + "/#/"); page.wait_for_selector(".tiles", timeout=10000)
    return page, errs, ctx

with sync_playwright() as p:
    b = p.chromium.launch()
    for w in (390, 1280):
        no_shoes = [i for i in valid_wardrobe() if i["category"] != "shoes"] + [dict(name="White shirt", category="shirts", primary_color="white", formality=4)]
        page, errs, ctx = today(b, no_shoes, w)
        t = page.text_content(".tiles")
        check("Worth a look" in t and "no shoes" in t.lower() and "Possible duplicates" in t and "the same name, category and colour" in t, f"gaps and duplicates are shown @{w}px", t[-300:])
        check(page.locator(".gaps a[href^='#/item/']").count() == 2 and not errs, f"duplicate links point at the two items, no errors @{w}px", errs)
        ctx.close()
        page, errs, ctx = today(b, valid_wardrobe(), w)
        t = page.text_content(".tiles")
        check("Possible duplicates" not in t and "no shoes" not in t.lower() and not errs, f"a healthy wardrobe shows no false duplicate or shoe warning @{w}px", t[-200:])
        ctx.close()
    b.close()
print(f"{len(passes)} checks passed, {len(failures)} failed")
for f in failures: print(" FAIL:", f)
sys.exit(1 if failures else 0)
