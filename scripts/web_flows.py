"""Interaction tests for the web frontend in real Chromium with a MOCKED API (see web_shots.py).
Each flow clicks real controls and asserts what the page does. These prove the front-end wiring only; they do not
prove the backend, because every response is invented test data. usage: python3 scripts/web_flows.py [flow ...]"""
import sys
sys.argv = [sys.argv[0], "/tmp/oftly_flow_unused"] + sys.argv[1:]
exec(open(__file__.replace("web_flows.py", "web_shots.py")).read().split("def main():")[0])

RESULTS = []
URLS = []
def check(name, ok, detail=""):
    RESULTS.append((name, bool(ok), detail)); print(("PASS " if ok else "FAIL ") + name + (f"  [{detail}]" if detail and not ok else ""))

LOADED = "[...document.images].filter(i => i.complete && i.naturalWidth > 0).length"

def open_page(b, hash_, signed=True, w=1440, h=900):
    ctx = b.new_context(viewport={"width": w, "height": h}, reduced_motion="reduce", service_workers="block"); pg = ctx.new_page(); errs = []
    calls = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    def handler(r):
        calls.append((r.request.method, re.sub(r"^.*?/api", "", r.request.url).split("?")[0])); URLS.append(r.request.url); api(r, signed)
    pg.route("**/api/**", handler)
    pg.route("**/mock/*.svg", lambda r: r.fulfill(content_type="image/svg+xml", body=svg(*[(x[3], x[4]) for x in ITEMS][int(re.search(r"(\d+)\.svg", r.request.url).group(1))])))
    pg.route("**/media/**", lambda r: r.fulfill(status=404, body=""))
    pg.goto(f"http://127.0.0.1:{port}/index.html{hash_}"); pg.wait_for_timeout(900)
    pg.evaluate("sessionStorage.setItem('oftly.opened','1')")
    return ctx, pg, errs, calls

def flow_home(b):
    ctx, pg, errs, calls = open_page(b, "#/")
    check("home: renders greeting and one outfit", pg.locator(".hm h1").count() == 1 and pg.locator(".st-title").inner_text() == "Quiet confidence")
    check("home: outfit shows 3 item images that actually load", pg.evaluate("[...document.querySelectorAll('.st-pieces img')].filter(i => i.complete && i.naturalWidth > 0).length") == 3)
    pg.click(".st-actions [data-act=save]"); pg.wait_for_timeout(300)
    check("home: Save posts the outfit and pressed state turns on", ("POST", "/outfits") in calls and pg.get_attribute(".st-actions [data-act=save]", "aria-pressed") == "true")
    pg.click(".st-swap >> nth=1"); pg.wait_for_timeout(400)
    check("home: Replace opens the alternatives dialog", pg.locator("dialog[open] [data-pick], .sheet [data-pick], [data-pick]").count() >= 1)
    pg.keyboard.press("Escape"); pg.wait_for_timeout(200)
    pg.click(".st-actions [data-act=plannew]"); pg.wait_for_timeout(300)
    check("home: Add to planner offers 7 days", pg.locator(".at-day").count() == 7)
    pg.locator(".at-day").nth(1).click(); pg.wait_for_timeout(500)
    check("home: choosing a day saves then plans", ("POST", "/calendar") in calls)
    before = len([c for c in calls if c[1] == "/outfits/generate"])
    pg.click("[data-occ=work]"); pg.wait_for_timeout(500)
    check("home: occasion chip regenerates", len([c for c in calls if c[1] == "/outfits/generate"]) > before and pg.get_attribute("[data-occ=work]", "aria-pressed") == "true")
    pg.click(".st-alt >> nth=0"); pg.wait_for_timeout(300)
    check("home: alternative look is promoted to the stage", pg.locator(".st-title").inner_text() == "Soft and sure")
    pg.fill("#askbar", "style my white shirt"); pg.press("#askbar", "Enter"); pg.wait_for_timeout(400)
    check("home: stylist box goes to the Ask page with the query", "#/ask?q=style" in pg.url)
    check("home: no uncaught page errors", not errs, "; ".join(errs[:2]))
    ctx.close()

def flow_wardrobe(b):
    STATE["deleted"].clear(); STATE["patched"].clear()
    ctx, pg, errs, calls = open_page(b, "#/wardrobe")
    check("wardrobe: shows all 8 pieces with names", pg.locator(".wd-item").count() == 8 and "8 pieces" in pg.inner_text("#wd-count"))
    check("wardrobe: all 8 images actually load", pg.evaluate("[...document.querySelectorAll('.wd-ph img')].filter(i => i.complete && i.naturalWidth > 0).length") == 8)
    pg.fill("#wq", "coat"); pg.wait_for_timeout(700)
    check("wardrobe: search filters the grid", pg.locator(".wd-item").count() == 2 and "2 pieces match" in pg.inner_text("#wd-count"))
    pg.fill("#wq", "zzz"); pg.wait_for_timeout(700)
    check("wardrobe: no-match empty state offers clearing", pg.locator("#wd-clear").count() == 1)
    pg.fill("#wq", ""); pg.wait_for_timeout(700)
    pg.click("[data-view=list]"); pg.wait_for_timeout(200)
    check("wardrobe: list view toggles and persists", pg.locator(".wd-grid.list").count() == 1 and pg.evaluate("localStorage.getItem('oftly.wd.view')") == "list")
    pg.click("[data-view=grid]")
    pg.click(".wd-cats a:has-text('Shoes')"); pg.wait_for_timeout(600)
    check("wardrobe: category nav narrows to shoes", pg.locator(".wd-item").count() == 1 and "category=shoes" in pg.url)
    pg.click(".wd-cats a:has-text('All')"); pg.wait_for_timeout(600)
    pg.click(".wd-fav >> nth=1"); pg.wait_for_timeout(400)
    check("wardrobe: favourite toggles via PATCH", STATE["patched"] and STATE["patched"][-1][1] == {"favorite": True} and pg.get_attribute(".wd-fav >> nth=1", "aria-pressed") == "true", str(STATE["patched"]))
    pg.click("#fbtn"); pg.wait_for_timeout(300)
    pg.select_option("#flt [name=favorite]", "true"); pg.click("#flt button[type=submit]"); pg.wait_for_timeout(600)
    check("wardrobe: filter sheet applies and shows a count badge", pg.locator("#fcount").is_visible() and pg.inner_text("#fcount") == "1")
    pg.click("#fbtn"); pg.click("#fclear"); pg.wait_for_timeout(600)
    pg.click(".wd-more >> nth=0"); pg.wait_for_timeout(300)
    check("wardrobe: manage sheet offers open/edit and delete", pg.locator("#wd-open").count() == 1 and pg.locator("#wd-del").count() == 1)
    pg.click("#wd-del"); pg.click("#wd-no")
    check("wardrobe: delete needs an explicit confirmation, can be cancelled", not STATE["deleted"])
    pg.click("#wd-del"); pg.click("#wd-yes"); pg.wait_for_timeout(700)
    check("wardrobe: confirmed delete calls DELETE and the grid updates", len(STATE["deleted"]) == 1 and pg.locator(".wd-item").count() == 7)
    pg.click(".wd-link >> nth=0"); pg.wait_for_timeout(400)
    check("wardrobe: opening a piece goes to its page", "#/item/" in pg.url)
    check("wardrobe: no uncaught page errors", not errs, "; ".join(errs[:2]))
    ctx.close()
    STATE["deleted"].clear()
    ctx, pg, errs, calls = open_page(b, "#/wardrobe", w=390, h=800)
    check("wardrobe(phone): no horizontal scroll", not pg.evaluate("document.documentElement.scrollWidth > document.documentElement.clientWidth"))
    ctx.close()

def flow_add(b):
    STATE["created"].clear()
    ctx, pg, errs, calls = open_page(b, "#/add")
    check("add: offers gallery, camera and manual entry", pg.locator(".ad-opt").count() == 3)
    check("add: no technical AI wording on the first screen", not re.search(r"\b(AI|model|recognition|confidence|machine)\b", pg.inner_text(".ad"), re.I))
    import base64, tempfile, os
    png = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==")
    fp = os.path.join(tempfile.gettempdir(), "oftly_test.png"); open(fp, "wb").write(png)
    pg.set_input_files("#ad-file", fp); pg.wait_for_selector("#adform", timeout=6000)
    check("add: upload reaches the review step and posts the photo", ("POST", "/uploads") in calls)
    pg.wait_for_timeout(300); check("add: uploaded image is shown (and loads) in the review step", pg.evaluate("(() => { const i = document.querySelector('#ad-prev img'); return !!i && i.complete && i.naturalWidth > 0; })()"))
    check("add: category suggestion is applied, reversible and plain-spoken", "We think this is a" in pg.inner_text("#ad-note") and pg.get_attribute("[name=category]", "value") == "shirts")
    pg.click("#ad-undo"); check("add: Undo clears the suggested category", pg.get_attribute("[name=category]", "value") in ("", None))
    pg.click("#adform [type=submit]"); pg.wait_for_timeout(200)
    check("add: name is required with a friendly message", "name" in pg.inner_text("#ad-err").lower() and not STATE["created"])
    pg.fill("[name=name]", "My white shirt"); pg.click("#adform [type=submit]"); pg.wait_for_timeout(200)
    check("add: category is required with a friendly message", "category" in pg.inner_text("#ad-err").lower() and not STATE["created"])
    pg.click(".cp-card[data-id=shirts]"); pg.wait_for_timeout(200)
    pg.click("#ad-usec"); pg.check("input[name=occasions][value=work]"); pg.click("#adform [type=submit]"); pg.wait_for_timeout(500)
    c = STATE["created"][-1] if STATE["created"] else {}
    check("add: saves with the real uploaded image, name, category, colour, occasion", c.get("image") == "up_1.jpg" and c.get("name") == "My white shirt" and c.get("category") == "shirts" and c.get("primary_color") == "white" and c.get("occasions") == ["work"], str(c))
    check("add: success screen offers add another / view / wardrobe", pg.locator("#ad-again").count() == 1 and pg.locator(".ad-done a").count() == 2)
    pg.click("#ad-again"); pg.click("#ad-manual"); pg.wait_for_selector("#adform")
    check("add: manual entry works without a photo", pg.locator("#ad-prev .noimg").count() == 1)
    check("add: no uncaught page errors", not errs, "; ".join(errs[:2]))
    ctx.close()
    ctx, pg, errs, calls = open_page(b, "#/add", w=390, h=800)
    check("add(phone): no horizontal scroll", not pg.evaluate("document.documentElement.scrollWidth > document.documentElement.clientWidth"))
    ctx.close()

def flow_stylist(b):
    STATE["stylist"].clear(); URLS.clear()
    ctx, pg, errs, calls = open_page(b, "#/ask")
    check("stylist: studio shows occasion, direction, piece and where/when controls", pg.locator("[data-occ]").count() == 9 and pg.locator("[data-dir]").count() == 3 and pg.locator("[data-anchor]").count() >= 8 and pg.locator("#sd-dest").count() == 1)
    check("stylist: nothing is generated before the person asks", not [u for u in URLS if "/outfits/generate" in u])
    pg.click("[data-occ=work]"); pg.click("#sd-style"); pg.wait_for_selector(".st-title"); 
    g = [u for u in URLS if "/outfits/generate" in u]
    check("stylist: Style me generates for the chosen occasion", g and "occasion=work" in g[-1], str(g[-1:]))
    check("stylist: result shows real item images, why-it-works and actions", pg.evaluate("[...document.querySelectorAll('.st-pieces img')].filter(i=>i.complete&&i.naturalWidth>0).length") == 3 and pg.locator(".st-why li").count() >= 1 and pg.locator("[data-act=save]").count() == 1)
    pg.click(".sd-piece[data-anchor='2']"); pg.click("#sd-style"); pg.wait_for_timeout(600)
    g = [u for u in URLS if "/outfits/generate" in u]
    check("stylist: building around a piece sends that piece as the anchor", "anchor=2" in g[-1], g[-1])
    check("stylist: the anchor is shown and can be cleared", pg.locator(".anchor-bar").count() == 1)
    pg.click(".sd-piece[data-anchor='']"); pg.click("[data-dir='more casual']"); pg.click("#sd-style"); pg.wait_for_timeout(600)
    t = STATE["stylist"][-1]["text"] if STATE["stylist"] else ""
    check("stylist: a direction becomes a request the engine understands", "more casual" in t and "work" in t, t)
    check("stylist: direction note explains the forecast is not used", pg.locator("#sd-dirnote").is_visible())
    first = pg.inner_text(".st-title"); pg.click(".st-sub [data-act=more]"); pg.wait_for_timeout(300)
    check("stylist: Shuffle shows the next look", pg.inner_text(".st-title") != first)
    pg.click(".sd-free summary"); pg.fill("#sd-text", "style my white shirt for work"); pg.click("#sd-textgo"); pg.wait_for_timeout(500)
    check("stylist: free-text request reaches the stylist endpoint", STATE["stylist"][-1]["text"] == "style my white shirt for work")
    check("stylist: understood line is shown honestly", "Understood" in pg.inner_text("#sd-understood"))
    pg.click(".st-actions [data-act=save]"); pg.wait_for_timeout(300)
    check("stylist: Save works from the studio", ("POST", "/outfits") in calls)
    check("stylist: no uncaught page errors", not errs, "; ".join(errs[:2]))
    ctx.close()
    ctx, pg, errs, calls = open_page(b, "#/ask?q=elegant%20dinner")
    pg.wait_for_selector(".st-title", timeout=5000)
    check("stylist: deep link ?q= runs the request", STATE["stylist"][-1]["text"] == "elegant dinner")
    ctx.close()
    ctx, pg, errs, calls = open_page(b, "#/ask", w=390, h=800)
    check("stylist(phone): no horizontal scroll", not pg.evaluate("document.documentElement.scrollWidth > document.documentElement.clientWidth"))
    ctx.close()

def flow_outfits(b):
    for k in ("opatch", "odel", "wear"): STATE[k].clear()
    URLS.clear()
    ctx, pg, errs, calls = open_page(b, "#/outfits")
    check("outfits: list shows saved looks with names and piece counts", pg.locator(".of-card").count() == 2 and "3 pieces" in pg.inner_text(".of-card"))
    pg.click(".of-card >> nth=0"); pg.wait_for_selector(".od", timeout=4000); pg.wait_for_timeout(500)
    check("outfit: detail shows real item images that load", pg.evaluate("[...document.querySelectorAll('.od .st-pieces img')].filter(i=>i.complete&&i.naturalWidth>0).length") == 3)
    check("outfit: colour coordination and 'why it works' are shown", pg.locator(".od .swatches i").count() >= 2 and pg.locator("#od-why li").count() >= 1)
    pg.click("#od-fav"); pg.wait_for_timeout(400)
    check("outfit: favourite toggles via PATCH", STATE["opatch"] and STATE["opatch"][-1] == {"favorite": True} and pg.get_attribute("#od-fav", "aria-pressed") == "true", str(STATE["opatch"]))
    pg.click(".st-swap >> nth=1"); pg.wait_for_timeout(500)
    check("outfit: tap-to-replace opens real alternatives", pg.locator("[data-pick]").count() >= 1)
    pg.keyboard.press("Escape"); pg.wait_for_timeout(200)
    pg.click("#od-plan"); pg.wait_for_timeout(200); pg.locator(".at-day").nth(2).click(); pg.wait_for_timeout(500)
    check("outfit: Add to planner posts a calendar entry", ("POST", "/calendar") in calls)
    pg.click("#od-wear"); pg.wait_for_timeout(200); pg.locator(".at-day").nth(0).click(); pg.wait_for_timeout(500)
    check("outfit: Wear this logs a wear for the chosen day", len(STATE["wear"]) == 1 and len(STATE["wear"][-1].get("date", "")) == 10, str(STATE["wear"]))
    pg.click("#od-edit"); pg.fill("#od-form [name=name]", "Renamed look"); pg.click("#od-form [type=submit]"); pg.wait_for_timeout(500)
    check("outfit: edit name saves via PATCH", any(p.get("name") == "Renamed look" for p in STATE["opatch"]))
    pg.click("#od-del"); pg.click("[data-close]"); 
    check("outfit: delete is confirmed first and can be cancelled", not STATE["odel"])
    pg.click("#od-del"); pg.click("#od-yes"); pg.wait_for_timeout(600)
    check("outfit: confirmed delete calls DELETE and returns to the list", STATE["odel"] == [1] and pg.url.endswith("#/outfits"), pg.url)
    check("outfit: no uncaught page errors", not errs, "; ".join(errs[:2]))
    ctx.close()
    ctx, pg, errs, calls = open_page(b, "#/outfit/2", w=390, h=800); pg.wait_for_selector(".od")
    check("outfit(phone): no horizontal scroll", not pg.evaluate("document.documentElement.scrollWidth > document.documentElement.clientWidth"))
    ctx.close()

def flow_planner(b):
    import datetime as dt
    today = dt.date.today().isoformat()
    STATE["cal"] = [{"id": 1, "date": today, "outfit_id": 1, "worn": False, "notes": "Dinner", "outfit": SAVED[0]}]
    ctx, pg, errs, calls = open_page(b, "#/planner")
    check("planner: week view shows 7 days, today highlighted", pg.locator(".pl-grid.week .pl-day").count() == 7 and pg.locator(".pl-day.today").count() == 1)
    check("planner: planned look shows photos and its label", pg.locator(".pl-entry").count() == 1 and "Dinner" in pg.inner_text(".pl-entry") and pg.evaluate("[...document.querySelectorAll('.pl-entry img')].filter(i=>i.complete&&i.naturalWidth>0).length") == 3)
    pg.click(".pl-entry"); pg.wait_for_timeout(300)
    check("planner: tapping an entry opens the day sheet with Mark worn / Remove", pg.locator("[data-worn]").count() == 1 and pg.locator("[data-rm]").count() == 1)
    pg.click("[data-worn]"); pg.wait_for_timeout(600)
    check("planner: Mark worn updates the entry", STATE["cal"][0]["worn"] is True and pg.locator(".pl-entry.worn").count() == 1)
    pg.click(".pl-entry"); pg.click("[data-rm]"); pg.click("#pl-no")
    check("planner: removal asks first and can be cancelled", len(STATE["cal"]) == 1)
    pg.click("[data-rm]"); pg.click("#pl-yes"); pg.wait_for_timeout(600)
    check("planner: confirmed removal deletes the entry", len(STATE["cal"]) == 0 and pg.locator(".pl-entry").count() == 0)
    pg.locator(".pl-add").nth(2).click(); pg.wait_for_timeout(300)
    check("planner: bottom sheet offers saved looks to plan", pg.locator(".pl-pick [data-pick]").count() == 2)
    pg.fill("#pl-label", "Gallery opening"); pg.click(".pl-pick [data-pick='2']"); pg.wait_for_timeout(700)
    check("planner: planning saves the look with its label and shows it", len(STATE["cal"]) == 1 and STATE["cal"][0]["notes"] == "Gallery opening" and pg.locator(".pl-entry").count() == 1)
    pg.click("a.pl-vt:has-text('Month')"); pg.wait_for_selector(".pl-grid.month")
    check("planner: month view renders a full calendar grid", pg.locator(".pl-grid.month .pl-day").count() in (35, 42))
    pg.click(".pl-day.today .pl-dh"); pg.wait_for_timeout(300)
    check("planner: month day opens the same sheet", pg.locator(".pl-h3").count() == 1)
    pg.keyboard.press("Escape"); pg.wait_for_timeout(200)
    pg.click(".pl-nav a[aria-label='Next month']"); pg.wait_for_timeout(500)
    check("planner: next month navigates", "view=month&m=" in pg.url)
    check("planner: no uncaught page errors", not errs, "; ".join(errs[:2]))
    ctx.close()
    ctx, pg, errs, calls = open_page(b, "#/planner", w=390, h=800)
    check("planner(phone): week fits the screen", not pg.evaluate("document.documentElement.scrollWidth > document.documentElement.clientWidth"))
    ctx.close()
    ctx, pg, errs, calls = open_page(b, "#/planner?view=month", w=390, h=800)
    check("planner(phone): month fits the screen", not pg.evaluate("document.documentElement.scrollWidth > document.documentElement.clientWidth"))
    ctx.close(); STATE["cal"] = []

FLOWS = {"home": flow_home, "wardrobe": flow_wardrobe, "add": flow_add, "stylist": flow_stylist, "outfits": flow_outfits, "planner": flow_planner}
def main():
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        for n, f in FLOWS.items():
            if WANT and n not in WANT: continue
            try: f(b)
            except Exception as e: check(f"{n}: flow ran to the end", False, repr(e)[:200])
        b.close()
    bad = [r for r in RESULTS if not r[1]]
    print(f"\n{len(RESULTS) - len(bad)} passed, {len(bad)} failed (mock API; front-end wiring only)")
    sys.exit(1 if bad else 0)
main()
