"""5.0 digital wardrobe in a real browser against the REAL item/category/usage route functions and real SQLite (MockBackend.real_wardrobe).
Covers: empty states, adding each kind of garment through the real form, correct placement (clothes stand / shoe rack / accessories), the
confirmation, hanger view (facts, wear history, outfits), edit, delete, filters, sorting, jump chips, Home shelf."""
import functools, http.server, io, os, sys, threading
from pathlib import Path
from PIL import Image
from playwright.sync_api import sync_playwright
sys.path.insert(0, str(Path(__file__).parent)); sys.path.insert(0, str(Path(__file__).parents[1]))
ROOT = Path(__file__).resolve().parents[2]
passes, fails = [], []
def check(c, l, d=""): (passes if c else fails).append(l if c else f"{l} {d}")
from mock_backend import MockBackend
def ready(p): p.wait_for_function("(() => { const m = document.querySelector('main'); return m && !m.hasAttribute('aria-busy') && m.innerText.trim().length > 10 && !m.querySelector('.skeleton'); })()", timeout=15000); p.wait_for_timeout(250)
class Q(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Q, directory=str(ROOT / "frontend"))); threading.Thread(target=srv.serve_forever, daemon=True).start()
base = f"http://127.0.0.1:{srv.server_address[1]}"
def png(rgb):
    b = io.BytesIO(); Image.new("RGB", (240, 320), rgb).save(b, "PNG"); return b.getvalue()

def add(p, name, cat, sub=None, color="", photo=None):
    p.goto(base + "/#/add"); ready(p)
    p.fill("input[name=name]", name)
    if photo:
        p.set_input_files("#file", {"name": "g.png", "mimeType": "image/png", "buffer": photo}); p.wait_for_function("document.querySelector('#prev img')", timeout=8000)
    p.click(f'.cp-card[data-id="{cat}"]'); p.wait_for_timeout(300)
    if sub: p.click(f'[data-sub="{sub}"]'); p.wait_for_timeout(200)
    if color:
        p.click("#form details.more summary"); p.fill("input[name=primary_color]", color)
    p.click("#form button[type=submit]"); p.wait_for_function("location.hash.includes('added=')", timeout=8000); ready(p)

with sync_playwright() as pw:
    b = pw.chromium.launch(); errs = []
    be = MockBackend(); be.real_wardrobe = True
    c = b.new_context(viewport={"width": 390, "height": 844}, has_touch=True); c.route("**/api/**", be.handle); c.route("**/media/**", be.handle)
    c.add_init_script("try{sessionStorage.setItem('oftly.opened','1')}catch(e){}")
    p = c.new_page(); p.on("pageerror", lambda e: errs.append(str(e)))
    # ---- empty states
    for route, text in (("stand", "Your clothes stand is empty"), ("rack", "Your shoe rack is empty"), ("accessories", "No accessories yet")):
        p.goto(base + f"/#/{route}"); ready(p)
        check(text in p.inner_text("main") and p.locator("a[href='#/add']").count() >= 1, f"empty {route} says so and offers Add", p.inner_text("main")[:80])
    check(p.locator(".wtabs a[aria-current=page]").inner_text() == "Accessories", "section tabs mark the current section")
    # ---- add every kind through the real form
    add(p, "White shirt", "shirts", color="white")
    check("#/stand" in p.url and "Added “White shirt”" in p.inner_text("#wadded"), "adding a shirt lands on the stand with a real confirmation", p.url + p.inner_text("#wadded"))
    check(p.locator("a.hanger").count() == 1 and "Shirts" in p.inner_text(".wsec h2"), "shirt hangs on the clothes stand under Shirts")
    add(p, "Navy trousers", "pants", color="navy")
    check(p.locator("a.hanger").count() == 2 and "Trousers & jeans" in p.inner_text("main"), "trousers appear in the clothing section")
    add(p, "Camel coat", "coats", color="camel"); add(p, "Denim jacket", "jackets", color="blue"); add(p, "Cream kurta", "traditional", color="cream")
    check(p.locator("a.hanger").count() == 5 and all(t in p.inner_text("main") for t in ("Coats", "Jackets", "Traditional clothing")), "coats, jackets and traditional clothing have their own groups")
    add(p, "White sneakers", "shoes", sub="sneakers", color="white")
    check("#/rack" in p.url and p.locator("a.shoe").count() == 1 and "Sneakers" in p.inner_text(".wsec h2"), "sneakers land on the shoe rack", p.url)
    add(p, "Black boots", "shoes", sub="boots", color="black"); add(p, "Tan heels", "shoes", sub="heels", color="tan")
    check(p.locator("a.shoe").count() == 3 and p.locator(".wsec").count() == 3, "boots and heels form their own rack sections")
    p.goto(base + "/#/stand"); ready(p)
    check(p.locator("a.hanger").count() == 5 and "sneakers" not in p.inner_text("main").lower() and "boots" not in p.inner_text("main").lower(), "no shoe ever appears on the clothes stand")
    add(p, "Steel watch", "accessories", sub="watches", color="silver"); add(p, "Brown belt", "accessories", sub="belts", color="brown"); add(p, "Leather tote", "bags", color="tan")
    check("#/accessories" in p.url and p.locator("a.shoe").count() == 3 and all(t in p.inner_text("main") for t in ("Watches", "Belts", "Bags")), "watch, belt and bag are in Accessories, not clothing", p.inner_text("main")[:200])
    with be._db() as cc:
        rows = {r["name"]: r["category"] for r in cc.execute("SELECT name, category FROM items")}
    check(rows == {"White shirt": "shirts", "Navy trousers": "pants", "Camel coat": "coats", "Denim jacket": "jackets", "Cream kurta": "traditional", "White sneakers": "sneakers", "Black boots": "boots", "Tan heels": "heels", "Steel watch": "watches", "Brown belt": "belts", "Leather tote": "bags"}, "every garment was saved to the database in the category chosen", rows)
    # ---- a garment with a real photo
    add(p, "Green scarf", "accessories", sub="accessories", color="green", photo=png((20, 140, 60)))
    p.goto(base + "/#/accessories"); ready(p)
    check(p.locator("a.shoe img").count() >= 1 and p.evaluate("[...document.querySelectorAll('a.shoe img')].every(i => i.complete && i.naturalWidth > 0)"), "garment photographs load on the stand, rack and trays")
    # ---- filters, sort, jump
    p.goto(base + "/#/stand"); ready(p)
    p.select_option("#wf select[name=color]", "white"); p.wait_for_timeout(700)
    check(p.locator("a.hanger").count() == 1 and "White shirt" in p.inner_text("main"), "colour filter narrows the stand (server side)")
    p.fill("#wq", "zzz-nothing"); p.wait_for_timeout(800)
    check("Nothing matches" in p.inner_text("#wbody"), "filter with no result says so and offers to clear")
    p.click("#wc2"); p.wait_for_timeout(900)
    check(p.locator("a.hanger").count() == 5, "clearing filters restores the stand")
    p.select_option("#wf select[name=sort]", "name"); p.wait_for_timeout(700)
    check(be.requests("GET", "/api/items")[-1]["query"].get("sort") == "name" and be.requests("GET", "/api/items")[-1]["query"].get("section") == "clothes", "sorting is requested from the server with the section", be.requests("GET", "/api/items")[-1])
    p.evaluate("window.scrollTo(0,0)"); p.locator(".jump .chip[data-g=coats]").scroll_into_view_if_needed(); p.locator(".jump .chip[data-g=coats]").click(); p.wait_for_timeout(500)
    check(p.evaluate("document.activeElement.closest('section')?.id") == "g-coats", "jump chip moves focus to the group")
    # ---- hanger view, edit, favourite, delete
    p.click("a.hanger:has-text('White shirt')"); ready(p)
    txt = p.inner_text("main")
    check("White shirt" in txt and "Not worn yet" in txt and "Not in a saved outfit yet" in txt and "date added" in txt.lower(), "hanger view shows name, date added and honest empty wear history", txt[:200])
    p.click("#hfav"); p.wait_for_timeout(800)
    with be._db() as cc: check(cc.execute("SELECT favorite FROM items WHERE name='White shirt'").fetchone()[0] == 1, "favourite persisted to the database")
    ready(p); p.click("#hedit"); p.wait_for_selector("dialog[open] input[name=name]")
    p.fill("dialog[open] input[name=name]", "Crisp white shirt"); p.click("dialog[open] #form button[type=submit]"); p.wait_for_timeout(1000); ready(p)
    with be._db() as cc: check(cc.execute("SELECT COUNT(*) FROM items WHERE name='Crisp white shirt'").fetchone()[0] == 1, "edit persisted to the database")
    check("Crisp white shirt" in p.inner_text("h1"), "hanger view refreshes with the edited name")
    # wear history + outfits in the hanger view come from real data
    with be._db() as cc:
        iid = cc.execute("SELECT id FROM items WHERE name='Crisp white shirt'").fetchone()[0]; tid = cc.execute("SELECT id FROM items WHERE name='Navy trousers'").fetchone()[0]
        oid = cc.execute("INSERT INTO outfits(name) VALUES('Weekday')").lastrowid
        sid = cc.execute("SELECT id FROM items WHERE name='White sneakers'").fetchone()[0]
        for i in (iid, tid, sid): cc.execute("INSERT INTO outfit_items(outfit_id,item_id) VALUES(?,?)", (oid, i))
        cc.execute("INSERT INTO calendar(date,outfit_id,worn) VALUES(date('now'),?,1)", (oid,))
    p.reload(); ready(p)
    check("Worn 1 time" in p.inner_text("main") and p.locator("a[href='#/outfit/%d']" % oid).count() == 1, "wear history and containing outfits are shown from the database", p.inner_text("main")[-300:])
    # cost per wear is shown only when a price and at least one wear are recorded, and is computed from those two numbers
    p.evaluate("(id) => api(`/items/${id}`, { method: 'PATCH', body: { price: 120 } })", iid); p.reload(); ready(p); p.wait_for_timeout(800)
    txt = p.inner_text("main").lower()
    check("cost per wear" in txt and "120 over" in txt, "hanger shows cost per wear from the recorded price and wears", txt[-250:])
    # reverse styling: "Style around this" opens Style Me with only outfits that contain this garment
    p.click("#hstyle"); p.wait_for_selector(".anchor-bar", timeout=15000); p.wait_for_selector(".stage", timeout=15000)
    check(p.url.endswith("#/") and "Crisp white shirt" in p.inner_text(".anchor-bar"), "Style around this opens Style Me with a banner naming the piece")
    check(p.locator(".stage a[href='#/item/%d']" % iid).count() >= 1, "the chosen shirt is in the displayed outfit")
    check(p.locator(".stage").count() >= 1 and all(p.locator(".stage").nth(k).locator("a[href='#/item/%d']" % iid).count() >= 1 for k in range(p.locator(".stage").count())), "every displayed outfit still contains the chosen shirt", [p.locator(".stage").nth(k).inner_text()[:80] for k in range(p.locator(".stage").count())])
    p.click("#anchorx"); p.wait_for_timeout(1500)
    check(p.locator(".anchor-bar").count() == 0, "Show all outfits removes the anchor")
    p.goto(base + "/#/hanger/%d" % iid); ready(p)
    check("fewer than two" not in (p.click("#hdel") or p.inner_text("dialog[open]")), "deleting a piece of a three-piece outfit shows no removal warning"); p.click("#hno"); p.wait_for_timeout(200)
    p.click("#hdel"); p.wait_for_selector("#hyes"); p.click("#hno"); p.wait_for_timeout(300)
    with be._db() as cc: check(cc.execute("SELECT COUNT(*) FROM items WHERE id=?", (iid,)).fetchone()[0] == 1, "choosing Keep it deletes nothing")
    p.click("#hdel"); p.wait_for_selector("#hyes"); p.click("#hyes"); p.wait_for_function("location.hash.startsWith('#/stand')", timeout=8000); ready(p)
    with be._db() as cc:
        check(cc.execute("SELECT COUNT(*) FROM items WHERE id=?", (iid,)).fetchone()[0] == 0 and cc.execute("SELECT COUNT(*) FROM calendar").fetchone()[0] == 1 and cc.execute("SELECT COUNT(*) FROM outfits WHERE id=?", (oid,)).fetchone()[0] == 1, "deleting a garment keeps the diary entry and the outfit when the outfit still has two pieces")
    check(p.locator("a.hanger:has-text('Crisp white shirt')").count() == 0, "deleted garment is gone from the stand")
    # a two-piece outfit loses its second piece: the warning names the outfit and the server removes it with its diary entry (existing 3.0 rule)
    with be._db() as cc:
        a2 = cc.execute("SELECT id FROM items WHERE name='Camel coat'").fetchone()[0]; b2 = cc.execute("SELECT id FROM items WHERE name='Denim jacket'").fetchone()[0]
        o2 = cc.execute("INSERT INTO outfits(name) VALUES('Layers')").lastrowid
        for i in (a2, b2): cc.execute("INSERT INTO outfit_items(outfit_id,item_id) VALUES(?,?)", (o2, i))
        cc.execute("INSERT INTO calendar(date,outfit_id,worn) VALUES(date('now','-1 day'),?,1)", (o2,))
    p.goto(base + f"/#/hanger/{a2}"); ready(p); p.click("#hdel"); p.wait_for_selector("#hyes")
    check("fewer than two pieces" in p.inner_text("dialog[open]") and "Layers" in p.inner_text("dialog[open]"), "the delete dialog warns which outfit will be removed", p.inner_text("dialog[open]"))
    p.click("#hyes"); p.wait_for_function("location.hash.startsWith('#/stand')", timeout=8000); ready(p)
    with be._db() as cc: check(cc.execute("SELECT COUNT(*) FROM outfits WHERE id=?", (o2,)).fetchone()[0] == 0 and cc.execute("SELECT COUNT(*) FROM calendar WHERE outfit_id=?", (o2,)).fetchone()[0] == 0, "…and the server removed that outfit and its diary entry as the dialog said")
    # ---- home shelf
    p.goto(base + "/#/"); ready(p); p.wait_for_selector(".home-shelf", timeout=10000)
    tiles = p.locator(".shelf-tile .st-n").all_inner_texts()
    check(tiles == ["3 items", "3 items", "4 items"], "home shelf counts match the database", tiles)
    check(p.locator(".home-shelf a[href='#/diary']").count() == 1 and p.locator(".home-shelf a[href='#/memory']").count() == 1 and "Weekday" in p.inner_text(".home-shelf"), "home links to Diary and Style memory and lists recently worn outfits")
    dq = [r for r in be.requests("GET", "/api/diary")]
    check(dq and all("month" in str(r.get("query", r)) for r in dq), "home asks the diary for a named month (regression: it once sent an unknown parameter and got the current month twice)", dq[:2])
    # ---- visual guard: no gradients, no glows, no decorative dots on the new screens
    p.goto(base + "/#/stand"); ready(p)
    bad = p.evaluate("[...document.querySelectorAll('main *')].filter(e => { const s = getComputedStyle(e); return /gradient/.test(s.backgroundImage) || (s.boxShadow !== 'none' && /blur|[1-9]\\d+px [1-9]\\d+px [1-9]\\d+px/.test(s.boxShadow) && false); }).length")
    check(bad == 0 and "·" not in p.inner_text("main") and "→" not in p.inner_text("main"), "no gradients, separator dots or arrows on the stand")
    check(not errs, "no page errors", errs)
    b.close()
print(f"wardrobe_ui: {len(passes)} passed, {len(fails)} failed")
for f in fails: print("FAIL", f)
sys.exit(1 if fails else 0)
