"""Real-browser check of Add Item > "Import from a product link": field mapping, never overwriting what the person typed,
honest per-field feedback, failures that change nothing, and hostile page text staying inert.

The real front end runs in headless Chromium. The API is MockBackend; its /import-url runs the REAL extractor (app/extract.py) on
scripted pages, so mapping is real; network fetching and image download are covered by tests/test_importer_extract.py instead.
Usage: PLAYWRIGHT_BROWSERS_PATH=/opt/pw-browsers python3 tests/frontend/import_ui.py [--shots DIR]
"""
import functools
import http.server
import json
import sys
import threading
from pathlib import Path

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).parent))
from mock_backend import MockBackend, valid_wardrobe  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
SHOTS = Path(sys.argv[sys.argv.index("--shots") + 1]) if "--shots" in sys.argv else None
passes, failures = [], []


def check(cond, label, detail=""):
    (passes if cond else failures).append(label if cond else f"{label} {detail}".strip())


def ld(o): return f'<script type="application/ld+json">{json.dumps(o)}</script>'


PAGES = {
    "https://shop.example/oxford": "<html><head><title>Oxford | Acme</title>" + ld({"@type": "Product", "name": "Slim Fit Oxford Shirt", "brand": {"name": "Acme"}, "color": "Navy / White",
             "offers": {"price": "129.00", "priceCurrency": "USD"}, "material": "Cotton", "description": "A crisp shirt."}) + "</head></html>",
    "https://shop.example/slug-only/mens-navy-linen-shirt-1": "<html><head></head></html>",
    "https://shop.example/blocked": "ERR:The shop refused automatic access (it uses bot protection). OFTLY does not bypass that.",
    "https://shop.example/evil": "<html><head>" + ld({"@type": "Product", "name": "<img src=x onerror=window.__pwned=1> Shirt"}) + "</head></html>",
}


def serve():
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a, **k): pass
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(ROOT / "frontend")))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def open_add(browser, base, width):
    be = MockBackend(items=valid_wardrobe()); be.pages = PAGES
    ctx = browser.new_context(viewport={"width": width, "height": 900}, reduced_motion="reduce")
    ctx.route("**/api/**", be.handle)
    page = ctx.new_page(); page.errs = []
    page.on("pageerror", lambda e: page.errs.append(str(e)))
    page.on("console", lambda m: page.errs.append(m.text) if m.type == "error" else None)
    page.goto(base + "/#/add"); page.wait_for_selector("#imp")
    return be, ctx, page


def fetch(page, url):
    page.fill("#url", url); page.click("#imp")
    page.wait_for_function("document.querySelector('#imp').textContent.includes('Fetch details') && !document.querySelector('#impmsg').textContent.startsWith('Reading')", timeout=8000)


def main():
    srv = serve(); base = f"http://127.0.0.1:{srv.server_address[1]}"
    with sync_playwright() as p:
        browser = p.chromium.launch()
        for width in (390, 1280):
            be, ctx, page = open_add(browser, base, width)
            v = lambda n: page.input_value(f'#form [name="{n}"]')
            tag = f"@{width}px"

            fetch(page, "https://shop.example/oxford")
            check(v("name") == "Slim Fit Oxford Shirt" and v("brand") == "Acme" and v("price") == "129" and v("category") == "shirts" and v("primary_color") == "navy", f"JSON-LD page fills name, brand, price, category, colour {tag}",
                  [v("name"), v("brand"), v("price"), v("category"), v("primary_color")])
            check(v("secondary_colors") == "white" and v("product_url") == "https://shop.example/oxford", f"secondary colour filled and product URL preserved {tag}")
            check(v("description") == "A crisp shirt.", f"description goes to Description, not Notes {tag}", v("description"))
            check(v("notes") == "" and v("style") == "" and v("formality") == "3", f"notes, style and formality untouched; nothing invented {tag}", [v("notes"), v("style"), v("formality")])
            check(page.eval_on_selector_all("[name=occasions]:checked,[name=seasons]:checked", "e => e.length") == 0, f"no occasion or climate boxes ticked {tag}")
            res = page.text_content("#impres")
            check("Filled in:" in res and "Name" in res and "Fabric" in res and "Also on the page (not stored):" in res and "fit slim fit" in res, f"feedback lists filled fields and extras {tag}", res)
            check("Not found on the page:" in res, f"feedback lists what was not found {tag}", res)
            check("Partly imported" in page.text_content("#impmsg"), f"status is honest: partial (no photo) {tag}", page.text_content("#impmsg"))
            if SHOTS and width == 390:
                SHOTS.mkdir(parents=True, exist_ok=True); page.screenshot(path=str(SHOTS / "import-partial-390.png"), full_page=True)

            # save what was imported: the posted item carries the mapped values
            page.click("button[type=submit]"); page.wait_for_timeout(600)
            posted = [x for x in be.log if x["method"] == "POST" and x["path"] == "/api/items"]
            b = posted[-1]["body"] if posted else {}
            check(b.get("brand") == "Acme" and b.get("category") == "shirts" and b.get("primary_color") == "navy" and b.get("price") == 129 and b.get("product_url") == "https://shop.example/oxford", f"saved item carries the imported values {tag}", b)
            ctx.close()

            # typed values are never overwritten
            be, ctx, page = open_add(browser, base, width)
            page.fill('#form [name="name"]', "My own name"); page.click('#form .cp-card[data-id="pants"]'); page.click("#form details.more summary"); page.fill('#form [name="brand"]', "Mine")
            fetch(page, "https://shop.example/oxford")
            v = lambda n: page.input_value(f'#form [name="{n}"]')
            check(v("name") == "My own name" and v("category") == "pants" and v("brand") == "Mine", f"typed name, category and brand are kept {tag}", [v("name"), v("category"), v("brand")])
            check(v("price") == "129" and v("primary_color") == "navy", f"empty fields are still filled {tag}")
            check("Kept what you typed:" in page.text_content("#impres"), f"feedback says which fields were kept {tag}", page.text_content("#impres"))
            ctx.close()

            # weak (URL-slug) evidence is suggested, not filled
            be, ctx, page = open_add(browser, base, width)
            fetch(page, "https://shop.example/slug-only/mens-navy-linen-shirt-1")
            v = lambda n: page.input_value(f'#form [name="{n}"]')
            check(v("name") == "" and v("primary_color") == "", f"low-confidence guesses are not written into the form {tag}", [v("name"), v("primary_color")])
            ctx.close()

            # failure: honest message, form untouched
            be, ctx, page = open_add(browser, base, width)
            page.fill('#form [name="name"]', "Keep me")
            fetch(page, "https://shop.example/blocked")
            check("bot protection" in page.text_content("#impmsg") and "Nothing was changed" in page.text_content("#impmsg"), f"blocked shop: honest failure message {tag}", page.text_content("#impmsg"))
            check(page.input_value('#form [name="name"]') == "Keep me" and page.input_value('#form [name="category"]') == "" and page.text_content("#impres").strip() == "", f"failure changes nothing and shows no fake success {tag}")
            fetch(page, "https://unknown.example/x")
            check("Could not find" in page.text_content("#impmsg"), f"unreachable site message {tag}")
            page.fill("#url", ""); page.click("#imp"); page.wait_for_timeout(200)
            n = len([x for x in be.log if x["path"] == "/api/import-url"])
            check("Paste a product link" in page.text_content("#impmsg") and n == 2, f"empty link: asks for a link and makes no request {tag}", n)
            ctx.close()

            # an item the person already owns is flagged
            be, ctx, page = open_add(browser, base, width)
            with be._db() as c:
                from app import service as _s; from app.models import ItemIn
                _s.insert_item(c, ItemIn(name="Old oxford", category="shirts", primary_color="navy", product_url="https://shop.example/oxford"))
            fetch(page, "https://shop.example/oxford")
            check("You may already own this:" in page.text_content("#impres") and "Old oxford" in page.text_content("#impres"), f"import warns when the same product link is already in the wardrobe {tag}", page.text_content("#impres"))
            ctx.close()

            # hostile page text stays text
            be, ctx, page = open_add(browser, base, width)
            fetch(page, "https://shop.example/evil")
            check(page.evaluate("window.__pwned") is None and page.locator("#form img[src='x'], #impres img").count() == 0, f"markup in a page title is not executed or rendered {tag}")
            check("<img" in page.input_value('#form [name="name"]'), f"it is kept as literal text in the field {tag}")
            check(not page.errs, f"no console or page errors {tag}", page.errs)
            ctx.close()
        browser.close()
    srv.shutdown()
    print(f"{len(passes)} checks passed, {len(failures)} failed")
    for f in failures: print(" FAIL:", f)
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
