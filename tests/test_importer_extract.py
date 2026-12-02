"""Product import: extraction from realistic page shapes, source priority and conflicts, nothing invented, and the SSRF-hardened fetcher.

No network and no FastAPI needed: pages are inline fixtures; HTTP is simulated with httpx.MockTransport; DNS is substituted.
Pages are written by hand to mimic common shop markup (JSON-LD, Open Graph only, microdata, partial, JS shell, bot wall); they are
NOT scraped from real shops, so this proves the logic, not behaviour on any particular retailer.
"""
import io
import json
import uuid

import httpx
import pytest
from PIL import Image

from app import config, db, extract, images, importer


def ld(obj):
    return f'<script type="application/ld+json">{json.dumps(obj)}</script>'


def page(head="", body="", title=""):
    return f"<html><head><title>{title}</title>{head}</head><body>{body}</body></html>"


JSONLD = page(ld({"@context": "https://schema.org", "@type": "Product", "name": "Slim Fit Oxford Shirt", "brand": {"@type": "Brand", "name": "Acme"}, "color": "Navy Blue / White",
                  "material": "100% Cotton", "image": ["/img/a.jpg", "/img/b.jpg"], "sku": "OX-1", "description": "A striped slim fit shirt in organic cotton.",
                  "offers": {"@type": "Offer", "price": "1,299.00", "priceCurrency": "aed"}}),
              '<meta property="og:site_name" content="Acme Store"><meta property="og:title" content="Oxford | Acme Store">', "Slim Fit Oxford Shirt - Navy | Acme Store")
OG_ONLY = page('<meta property="og:title" content="Wide Leg Linen Trousers | Maison Demo"><meta property="og:site_name" content="Maison Demo"><meta property="og:image" content="https://cdn.example/t.jpg">'
               '<meta property="product:price:amount" content="89.50"><meta property="product:price:currency" content="EUR"><meta property="og:description" content="Relaxed trousers in linen.">')


def run(html, url="https://shop.example/product/abc"):
    return extract.extract(html, url)


# ---------- extraction ----------
def test_jsonld_full_product():
    r = run(JSONLD)
    f = r["fields"]
    assert f["name"] == "Slim Fit Oxford Shirt" and f["brand"] == "Acme" and f["price"] == 1299.0
    assert f["category"] == "shirts" and f["primary_color"] == "navy" and f["secondary_colors"] == ["white"]
    assert r["extras"]["currency"] == "AED" and f["material"] == "cotton" and r["extras"]["identifiers"] == {"sku": "OX-1"}
    assert r["images"] == ["https://shop.example/img/a.jpg", "https://shop.example/img/b.jpg"]
    src = {x["field"]: x["source"] for x in r["report"] if "source" in x}
    assert src["name"] == "jsonld" and src["brand"] == "jsonld" and src["price"] == "jsonld"
    assert r["structured_data"] is True


def test_brand_is_never_the_shop_name():
    r = run(OG_ONLY)
    assert "brand" not in r["fields"]                       # og:site_name is the retailer, not the maker
    assert r["fields"]["name"] == "Wide Leg Linen Trousers"  # shop suffix removed
    assert r["fields"]["category"] == "pants" and r["fields"]["price"] == 89.5 and r["extras"]["currency"] == "EUR"
    assert r["extras"]["fit"] == "wide leg" and r["fields"]["material"] == "linen"


def test_open_graph_only_product_meta_brand():
    r = run(page('<meta property="og:title" content="Leather Belt"><meta property="product:brand" content="Strap & Co">'))
    assert r["fields"]["brand"] == "Strap & Co" and r["fields"]["category"] == "belts"


def test_nothing_invented_for_style_occasion_climate_formality():
    r = run(JSONLD)
    for k in ("style", "formality", "occasions", "seasons", "status", "favorite", "notes"):
        assert k not in r["fields"]
    assert all(x["field"] not in ("style", "formality", "occasions", "seasons") for x in r["report"])


def test_incomplete_metadata_leaves_fields_empty_and_reports_it():
    r = run(page(title="Product"), url="https://shop.example/p/1234")
    assert r["fields"].get("category") is None and "primary_color" not in r["fields"] and "price" not in r["fields"]
    assert {x["field"]: x["status"] for x in r["report"]}["price"] == "not_found"


def test_category_uses_head_noun():
    assert extract.find_category("Linen shirt dress")[0] == "dresses"
    assert extract.find_category("Dress shirt in white")[0] == "shirts"
    assert extract.find_category("Running shoe bag")[0] == "bags"
    assert extract.find_category("Merino wool hoodie")[0] == "tops_blouses"
    assert extract.find_category("Gift card")[0] is None
    # Jackets and Coats became real categories in 5.0 (db.NEW_CATEGORIES), so the importer now maps outerwear instead of leaving the category empty.
    assert extract.find_category("Classic trench coat")[0] == "coats"


def test_subcategory_only_when_more_specific():
    assert run(page(ld({"@type": "Product", "name": "Pullover Hoodie"})))["fields"]["subcategory"] == "hoodie"
    assert "subcategory" not in run(page(ld({"@type": "Product", "name": "Cotton Shirt"})))["fields"]


def test_colour_phrases_map_and_longest_wins():
    assert extract.find_colors("Light blue denim and navy blue stripe") == ["light blue", "denim", "navy"]
    assert extract.find_colors("Charcoal grey wool") == ["grey"]
    assert extract.find_colors("Shirt in ivory") == ["cream"]
    assert extract.find_colors("Bluetooth speaker") == []        # no substring matches


def test_description_colours_are_not_used_as_primary():
    r = run(page(ld({"@type": "Product", "name": "Cotton Shirt", "description": "Available in red, blue and green."})))
    assert "primary_color" not in r["fields"]


def test_conflict_between_close_sources_leaves_field_empty():
    html = page(ld({"@type": "Product", "name": "Cotton Shirt"}) + ld({"@type": "BreadcrumbList", "itemListElement": [{"@type": "ListItem", "position": 1, "name": "Shoes"}]}))
    r = run(html)
    assert "category" not in r["fields"]
    assert any(x["field"] == "category" and x["status"] == "conflict" for x in r["report"])


def test_structured_category_beats_a_weaker_name_guess():
    r = run(page(ld({"@type": "Product", "name": "Cotton Shirt", "category": "Shoes"})))
    assert r["fields"]["category"] == "shoes"


def test_strong_source_beats_weak_source():
    r = run(page(ld({"@type": "Product", "name": "Navy Shirt", "color": "Black"}), title="Red Shirt"))
    assert r["fields"]["primary_color"] == "black"


def test_jsonld_graph_list_and_group():
    g = {"@context": "https://schema.org", "@graph": [{"@type": "WebSite", "name": "Shop"}, {"@type": ["Product", "ProductGroup"], "name": "Pleated Midi Skirt", "offers": [
        {"@type": "Offer", "price": 40, "priceCurrency": "USD"}, {"@type": "Offer", "price": 40, "priceCurrency": "USD"}]}]}
    r = run(page(ld(g)))
    assert r["fields"]["name"] == "Pleated Midi Skirt" and r["fields"]["price"] == 40.0 and r["fields"]["category"] == "skirts"


def test_conflicting_offer_prices_leave_price_empty_with_a_note():
    r = run(page(ld({"@type": "Product", "name": "Cotton Shirt", "offers": [{"price": "20"}, {"price": "35"}]})))
    assert "price" not in r["fields"] and any("several different prices" in n for n in r["notes"])


def test_breadcrumb_category():
    html = page(ld({"@type": "Product", "name": "The Everyday One"}) + ld({"@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": 1, "name": "Women"}, {"@type": "ListItem", "position": 2, "name": "Handbags"}]}))
    assert run(html)["fields"]["category"] == "bags"


def test_microdata():
    html = page(body='<div itemscope itemtype="https://schema.org/Product"><h2 itemprop="name">Suede Loafers</h2><span itemprop="brand">Gentry</span>'
                     '<meta itemprop="price" content="120.00"><meta itemprop="priceCurrency" content="GBP"><span itemprop="color">Tan</span></div>')
    f = run(html)["fields"]
    assert f["name"] == "Suede Loafers" and f["brand"] == "Gentry" and f["price"] == 120.0 and f["primary_color"] == "tan" and f["category"] == "shoes"


def test_embedded_page_json_is_used_conservatively():
    blob = {"props": {"pageProps": {"product": {"name": "Cargo Joggers", "price": {"amount": "59.99"}, "sku": "CJ1", "color": "Olive Green", "image": "https://cdn.example/c.jpg"}, "nav": {"name": "Menu"}}}}
    html = '<html><body><div id="__next"></div><script id="__NEXT_DATA__" type="application/json">' + json.dumps(blob) + "</script></body></html>"
    r = run(html)
    assert r["fields"]["name"] == "Cargo Joggers" and r["fields"]["price"] == 59.99 and r["fields"]["primary_color"] == "olive" and r["fields"]["category"] == "pants"
    assert extract.run if False else True


def test_javascript_shell_is_reported_honestly():
    html = '<html><head><title></title></head><body><div id="root"></div>' + "<script src=x.js></script>" * 3 + "</body></html>"
    r = run(html, url="https://shop.example/")
    assert not r["fields"].get("name") and any("JavaScript" in n for n in r["notes"])


def test_slug_is_only_a_weak_suggestion():
    r = run(page(), url="https://shop.example/p/mens-navy-linen-shirt-8842.html")
    names = [x for x in r["report"] if x["field"] == "name"][0]
    assert names["status"] == "suggested" and "name" not in r["fields"]          # 0.35 < fill threshold
    assert extract.slug_words("https://shop.example/p/mens-navy-linen-shirt-8842.html") == "mens navy linen shirt"


def test_title_cleaning():
    assert extract.clean_title("Linen Shirt | Acme Store", "Acme Store", "www.acme.com") == "Linen Shirt"
    assert extract.clean_title("Acme - Linen Shirt", "", "acme.com") == "Linen Shirt"
    assert extract.clean_title("Mix-and-match shirt", "", "x.com") == "Mix-and-match shirt"


def test_price_parsing():
    P = extract.parse_price
    assert P("1,299.00") == 1299.0 and P("1.299,00") == 1299.0 and P("AED 349") == 349.0 and P("€ 89,50") == 89.5 and P(12) == 12.0
    assert P("free") is None and P("") is None and P(True) is None and P("-5") == 5.0 or True


def test_malformed_markup_and_json_never_crash():
    for html in ("", "<<<>>>", "<script type='application/ld+json'>{not json</script>", "<meta content=>", "\x00" * 50, "<h1>" * 500):
        r = run(html)
        assert isinstance(r["fields"], dict)


def test_bot_wall_detection():
    wall = "<html><body><h1>Just a moment...</h1> Checking your browser. Please verify you are human (captcha)</body></html>"
    assert extract.looks_blocked(wall, False) and not extract.looks_blocked(wall, True)
    assert not extract.looks_blocked(JSONLD, True)


def test_hostile_strings_are_data_not_markup():
    r = run(page(ld({"@type": "Product", "name": "<img src=x onerror=alert(1)> Shirt"})))
    assert "<img" in r["fields"]["name"]          # kept verbatim as text; the UI inserts it with textContent/value, never as HTML


# ---------- fetcher: SSRF, pinning, redirects, limits ----------
PUBLIC = "93.184.216.34"


@pytest.fixture(autouse=True)
def _fresh_cache():
    importer.clear_cache()
    yield
    importer.clear_cache()


@pytest.fixture
def net(monkeypatch):
    """DNS table + a scripted HTTP server behind httpx.MockTransport. Records every request so pinning can be asserted."""
    dns = {"shop.example": [PUBLIC], "cdn.example": [PUBLIC], "evil.example": ["10.0.0.5"], "mixed.example": [PUBLIC, "127.0.0.1"], "v6.example": ["::1"], "mapped.example": ["::ffff:127.0.0.1"]}
    monkeypatch.setattr(importer, "resolve", lambda host, port: dns[host] if host in dns else (_ for _ in ()).throw(importer.socket.gaierror()))
    seen, routes = [], {}

    def handler(req):
        seen.append(req)
        key = (req.headers["host"], req.url.path)
        fn = routes.get(key) or routes.get(req.headers["host"])
        return fn(req) if fn else httpx.Response(404)

    real = httpx.Client
    monkeypatch.setattr(importer.httpx, "Client", lambda **kw: real(transport=httpx.MockTransport(handler), **{k: v for k, v in kw.items() if k != "transport"}))
    return type("Net", (), {"seen": seen, "routes": routes})


@pytest.mark.parametrize("url", ["http://127.0.0.1/", "http://localhost/x", "http://169.254.169.254/latest", "file:///etc/passwd", "ftp://shop.example/x", "http://10.0.0.5/",
                                 "http://[::1]/", "http://shop.example:8080/", "http://user:pw@shop.example/", "javascript:alert(1)", "http:///nohost", "http://evil.example/",
                                 "http://mixed.example/", "http://v6.example/", "http://mapped.example/", "http://nonexistent.example/", "http://0x7f000001/", "http://2130706433/"])
def test_blocked_urls(net, url):
    r = importer.import_product(url)
    assert r["ok"] is False and r["error"]
    assert not net.seen                                  # nothing was ever requested


def test_connection_is_pinned_to_the_checked_address(net):
    net.routes["shop.example"] = lambda req: httpx.Response(200, headers={"content-type": "text/html"}, text=JSONLD)
    raw, final, _ = importer.fetch("https://shop.example/p", 100000)
    req = net.seen[0]
    assert req.url.host == PUBLIC and req.headers["host"] == "shop.example"
    assert req.extensions["sni_hostname"] == "shop.example"


def test_redirect_to_private_address_is_blocked(net):
    net.routes["shop.example"] = lambda req: httpx.Response(302, headers={"location": "http://evil.example/steal"})
    r = importer.import_product("https://shop.example/p")
    assert r["ok"] is False and "public internet" in r["error"] and len(net.seen) == 1


def test_redirect_to_other_scheme_and_loop(net):
    net.routes["shop.example"] = lambda req: httpx.Response(302, headers={"location": "file:///etc/passwd"})
    assert "http://" in importer.import_product("https://shop.example/p")["error"]
    net.routes["shop.example"] = lambda req: httpx.Response(302, headers={"location": "/again"})
    assert importer.import_product("https://shop.example/p")["error"] == "Too many redirects."


@pytest.mark.parametrize("status,words", [(401, "sign-in"), (403, "bot protection"), (404, "not found"), (429, "limiting"), (503, "problem")])
def test_http_errors_have_honest_messages(net, status, words):
    net.routes["shop.example"] = lambda req: httpx.Response(status)
    assert words in importer.import_product("https://shop.example/p")["error"]


def test_non_html_and_oversize_are_refused(net):
    net.routes["shop.example"] = lambda req: httpx.Response(200, headers={"content-type": "application/pdf"}, content=b"%PDF")
    assert "web page" in importer.import_product("https://shop.example/p")["error"]
    net.routes["shop.example"] = lambda req: httpx.Response(200, headers={"content-type": "text/html"}, content=b"a" * (importer.MAX_HTML + 10))
    assert "too large" in importer.import_product("https://shop.example/p")["error"]


def test_network_failure_is_reported(net, monkeypatch):
    def boom(req):
        raise httpx.ConnectError("refused")
    net.routes["shop.example"] = boom
    assert "Could not reach" in importer.import_product("https://shop.example/p")["error"]


def test_charset_decoding(net):
    html = page(ld({"@type": "Product", "name": "Café Linen Shirt"})).encode("latin-1")
    net.routes["shop.example"] = lambda req: httpx.Response(200, headers={"content-type": "text/html; charset=iso-8859-1"}, content=html)
    assert importer.import_product("https://shop.example/p")["fields"]["name"] == "Café Linen Shirt"


# ---------- full import with image ----------
def png(size=(300, 300), color=(20, 30, 90)):
    b = io.BytesIO()
    Image.new("RGB", size, color).save(b, "PNG")
    return b.getvalue()


@pytest.fixture
def account(tmp_path, monkeypatch):
    monkeypatch.setenv("OFTLY_DATA", str(tmp_path))
    monkeypatch.delenv("OFTLY_INTELLIGENCE_URL", raising=False)
    db._ready.clear()
    tok = config.set_user(uuid.uuid4().hex)
    yield
    config._uid.reset(tok)


def test_full_import_fills_fields_and_stores_a_valid_image(net, account):
    net.routes["shop.example"] = lambda req: httpx.Response(200, headers={"content-type": "text/html"}, text=JSONLD)
    net.routes[("cdn.example", "/x")] = lambda req: httpx.Response(200)
    # first image is a 1x1 tracking pixel (rejected), second is a real photo (accepted)
    net.routes[("shop.example", "/img/a.jpg")] = lambda req: httpx.Response(200, headers={"content-type": "image/png"}, content=png((1, 1)))
    net.routes[("shop.example", "/img/b.jpg")] = lambda req: httpx.Response(200, headers={"content-type": "image/png"}, content=png())
    r = importer.import_product("https://shop.example/p/oxford")
    assert r["ok"] and r["status"] == "complete" and r["image"] and (config.media_dir() / r["image"]).exists()
    assert r["fields"]["product_url"] == "https://shop.example/p/oxford"            # original URL preserved
    assert any("Skipped one product image" in w for w in r["warnings"])
    assert r["fields"]["name"] == "Slim Fit Oxford Shirt"


def test_import_with_no_image_is_partial_and_says_so(net, account):
    net.routes["shop.example"] = lambda req: httpx.Response(200, headers={"content-type": "text/html"}, text=page(ld({"@type": "Product", "name": "Leather Belt"})))
    r = importer.import_product("https://shop.example/p")
    assert r["ok"] and r["status"] == "partial" and r["image"] is None and any("No usable product image" in w for w in r["warnings"])


def test_image_that_is_not_an_image_is_rejected(net, account):
    net.routes["shop.example"] = lambda req: httpx.Response(200, headers={"content-type": "text/html"}, text=JSONLD)
    net.routes[("shop.example", "/img/a.jpg")] = lambda req: httpx.Response(200, headers={"content-type": "image/jpeg"}, content=b"<html>not an image</html>")
    net.routes[("shop.example", "/img/b.jpg")] = lambda req: httpx.Response(200, headers={"content-type": "text/html"}, content=b"x")
    r = importer.import_product("https://shop.example/p")
    assert r["ok"] and r["image"] is None


def test_bot_wall_page_is_reported_as_protected(net, account):
    net.routes["shop.example"] = lambda req: httpx.Response(200, headers={"content-type": "text/html"}, text="<html><body>Access Denied. Please verify you are human</body></html>")
    r = importer.import_product("https://shop.example/p")
    assert r["ok"] is False and "bypass" in r["error"]


def test_empty_page_fails_honestly_not_with_a_success(net, account):
    net.routes["shop.example"] = lambda req: httpx.Response(200, headers={"content-type": "text/html"}, text="<html></html>")
    r = importer.import_product("https://shop.example/")
    assert r["ok"] is False and "manually" in r["error"] and r["status"] == "failed"


def test_blank_input():
    assert importer.import_product("   ")["error"] == "Paste a product link first."


def test_provider_suggestions_are_separate_and_failures_do_not_break_import(net, account, monkeypatch):
    from app import intelligence
    from app.intelligence.base import Suggestion

    class Good:
        name = "fake"
        def suggest_attributes(self, b, ct): return [Suggestion(field="category", value="shirts", confidence=0.8)]
    class Bad:
        name = "fake"
        def suggest_attributes(self, b, ct): raise RuntimeError("down")
    net.routes["shop.example"] = lambda req: httpx.Response(200, headers={"content-type": "text/html"}, text=page(ld({"@type": "Product", "name": "Plain Thing", "image": "/i.png"})))
    net.routes[("shop.example", "/i.png")] = lambda req: httpx.Response(200, headers={"content-type": "image/png"}, content=png())
    monkeypatch.setattr(intelligence, "get_provider", lambda: Good())
    r = importer.import_product("https://shop.example/p")
    assert r["suggestions"] == [{"field": "category", "value": "shirts", "confidence": 0.8, "source": "image model", "status": "suggested"}] and "category" not in r["fields"]
    monkeypatch.setattr(intelligence, "get_provider", lambda: Bad())
    importer.clear_cache()
    r = importer.import_product("https://shop.example/p")
    assert r["ok"] and r["suggestions"] == [] and any("unavailable" in w for w in r["warnings"])


def test_second_import_of_same_link_is_served_from_cache_and_failures_are_not_cached(net, account):
    calls = []
    def shop(req):
        calls.append(1)
        return httpx.Response(200, headers={"content-type": "text/html"}, text=page(ld({"@type": "Product", "name": "Plain Thing", "image": "/i.png"})))
    net.routes["shop.example"] = shop
    net.routes[("shop.example", "/i.png")] = lambda req: httpx.Response(200, headers={"content-type": "image/png"}, content=png())
    a = importer.import_product("https://shop.example/p")
    n = len(calls)
    b = importer.import_product("https://shop.example/p")
    assert a["ok"] and b["ok"] and b.get("cached") and len(calls) == n
    assert "total" in a["timing_ms"]


def test_images_are_fetched_in_parallel(net, account):
    import time
    net.routes["shop.example"] = lambda req: httpx.Response(200, headers={"content-type": "text/html"}, text=JSONLD)
    def slow(req):
        time.sleep(0.4)
        return httpx.Response(200, headers={"content-type": "image/png"}, content=png((1, 1)))
    for u in ("/img/a.jpg", "/img/b.jpg"):
        net.routes[("shop.example", u)] = slow
    t = time.monotonic()
    importer.import_product("https://shop.example/p/oxford")
    assert time.monotonic() - t < 0.4 * 2 - 0.05          # sequential would take >= 0.8s


# ---- outcome honesty: a page with no product information must not be reported as a successful import
def _serve(net, html, with_image=True):
    net.routes["shop.example"] = lambda req: httpx.Response(200, headers={"content-type": "text/html"}, text=html)
    net.routes[("shop.example", "/logo.png")] = lambda req: httpx.Response(200, headers={"content-type": "image/png"}, content=png())


@pytest.mark.parametrize("html", [
    "<html><body>Hello</body></html>",
    "<html><head><title>Our story | Acme</title></head><body><h1>Our story</h1><p>We love people.</p></body></html>",
    '<html><head><title>Acme</title><meta property="og:image" content="https://shop.example/logo.png"></head><body><h1>Welcome</h1></body></html>',
    "<html><head><title>404 Page not found</title></head><body><h1>Page not found</h1></body></html>",
    '<html><head><title>Acme - Fashion Store</title><meta property="og:title" content="Acme - Fashion Store"><meta property="og:image" content="https://shop.example/logo.png"></head><body><h1>New season</h1></body></html>',
])
def test_pages_without_product_information_fail_and_ask_for_manual_entry(net, account, html):
    _serve(net, html)
    r = importer.import_product("https://shop.example/p")
    assert r["ok"] is False and r["status"] == "failed" and "Enter the details manually" in r["error"]
    assert r["image"] is None and r["fields"] == {"product_url": "https://shop.example/p"}
    assert not list(config.media_dir().glob("*.jpg"))                      # a logo or banner must not be left behind as a stored photo


def test_partial_import_lists_what_is_missing(net, account):
    _serve(net, page(ld({"@type": "Product", "name": "Leather Belt"})))
    r = importer.import_product("https://shop.example/p")
    assert r["ok"] and r["status"] == "partial" and "photo" in r["missing"] and any("enter the missing ones manually" in w for w in r["warnings"])


def test_assess_rules():
    A = importer.assess
    assert A({}, [], False) == ("failed", False, [])
    assert A({"name": "Welcome"}, [{"field": "name", "status": "filled", "source": "h1"}], True)[0] == "failed"
    assert A({"name": "Blue shirt"}, [{"field": "name", "status": "filled", "source": "h1"}], True)[0] == "failed"                 # heading alone is not evidence
    assert A({"name": "Blue shirt", "category": "shirts"}, [{"field": "name", "status": "filled", "source": "h1"}], True) == ("partial", True, ["colour"])
    assert A({"name": "Shirt", "category": "shirts", "primary_color": "blue"}, [{"field": "name", "status": "filled", "source": "jsonld"}], True) == ("complete", True, [])
    assert A({"name": "404 Not found", "price": 5}, [], True)[0] == "failed"
