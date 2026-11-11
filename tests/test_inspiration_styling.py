"""OFTLY 2.0 backend logic: the looks matcher, item styling, the non-destructive migration, and the story text. Real per-account SQLite, no framework."""
import sqlite3
import uuid

import pytest

from app import config, db, engine, inspiration, service, styling
from app.models import ItemIn


@pytest.fixture
def acct(tmp_path, monkeypatch):
    monkeypatch.setenv("OFTLY_DATA", str(tmp_path))
    monkeypatch.delenv("OFTLY_INTELLIGENCE_URL", raising=False)
    monkeypatch.delenv("OFTLY_INTELLIGENCE", raising=False)
    db._ready.clear()
    tok = config.set_user(uuid.uuid4().hex)
    c = db.connect()
    yield c
    c.close()
    config._uid.reset(tok)


def add(c, name, cat, colour, f=3, **kw):
    return service.insert_item(c, ItemIn(name=name, category=cat, primary_color=colour, formality=f, **kw))


def wardrobe(c):
    for n, cat, col, f in [("White shirt", "shirts", "white", 4), ("Black tee", "tshirts", "black", 2), ("Navy chinos", "pants", "navy", 3), ("Blue jeans", "jeans_shorts", "denim", 2),
                           ("Brown loafers", "shoes", "brown", 4), ("White sneakers", "shoes", "white", 2), ("Tan tote", "bags", "tan", 3)]:
        add(c, n, cat, col, f)
    return service.load_items(c)


# ---------- migration ----------
def test_migration_adds_material_and_keeps_existing_data(tmp_path, monkeypatch):
    monkeypatch.setenv("OFTLY_DATA", str(tmp_path))
    db._ready.clear()
    tok = config.set_user(uuid.uuid4().hex)
    try:
        p = config.db_path()
        p.parent.mkdir(parents=True, exist_ok=True)
        raw = sqlite3.connect(p)
        raw.execute("CREATE TABLE schema_version(version INTEGER)")
        raw.executescript(db.MIGRATIONS[0])
        raw.execute("INSERT INTO schema_version VALUES(1)")
        raw.execute("INSERT INTO categories VALUES('shirts','Shirts','top',0)")
        raw.execute("INSERT INTO items(name,category,primary_color) VALUES('Old shirt','shirts','white')")
        raw.commit(); raw.close()
        c = db.connect()
        row = c.execute("SELECT name, primary_color, material FROM items").fetchone()
        assert (row["name"], row["primary_color"], row["material"]) == ("Old shirt", "white", "")
        assert c.execute("SELECT MAX(version) v FROM schema_version").fetchone()["v"] == len(db.MIGRATIONS)
        c.execute("INSERT INTO collections(name) VALUES('A')"); c.execute("INSERT INTO collection_looks(collection_id, look_id) VALUES(1,'white-denim')")
        c.execute("DELETE FROM collections"); assert c.execute("SELECT COUNT(*) n FROM collection_looks").fetchone()["n"] == 0      # cascade
        db._ready.clear()
        assert db.connect().execute("SELECT COUNT(*) n FROM items").fetchone()["n"] == 1             # re-running migrations is idempotent
    finally:
        config._uid.reset(tok)


# ---------- catalogue ----------
def test_catalogue_is_well_formed_and_covers_every_group():
    ids = [l["id"] for l in inspiration.LOOKS]
    assert len(ids) == len(set(ids)) >= 20 and {l["group"] for l in inspiration.LOOKS} == set(inspiration.GROUPS)
    cats = {c[0] for c in db.DEFAULT_CATEGORIES}
    for l in inspiration.LOOKS:
        assert l["title"] and l["about"] and 1 <= l["formality"] <= 5 and l["pieces"]
        for p in l["pieces"]:
            assert p["slot"] in ("top", "bottom", "dress", "shoes", "bag", "accessory") and set(p["categories"]) <= cats, (l["id"], p)
        slots = {p["slot"] for p in l["pieces"] if p["required"]}
        assert "shoes" in slots and (("top" in slots and "bottom" in slots) or "dress" in slots), l["id"]
    assert all(l["palette"] for l in inspiration.catalogue())


# ---------- matcher ----------
def test_match_builds_from_owned_items_only(acct):
    items = wardrobe(acct)
    m = inspiration.match(inspiration.BY_ID["navy-white-loafers"], items)
    assert m["complete"] and m["missing"] == [] and m["summary"] == "Built from your wardrobe."
    owned = {i["id"]: i["name"] for i in items}
    assert [owned[i] for i in m["item_ids"]][:3] == ["White shirt", "Navy chinos", "Brown loafers"]
    assert all(p["match"] == "exact" for p in m["pieces"] if p["item_id"])
    belt = [p for p in m["pieces"] if p["slot"] == "accessory"][0]
    assert belt["item_id"] is None and belt["match"] == "missing" and m["complete"]          # an optional piece you do not own is reported missing, not invented


def test_stand_ins_are_labelled_never_hidden(acct):
    add(acct, "Red tee", "tshirts", "red"); add(acct, "Grey chinos", "pants", "grey"); add(acct, "Black boots", "shoes", "black")
    m = inspiration.match(inspiration.BY_ID["white-denim"], service.load_items(acct))
    assert m["complete"] and {p["match"] for p in m["pieces"]} <= {"close", "stand-in"} and m["summary"] == "Closest match from your wardrobe."
    assert any("stands in for" in n for n in m["notes"])


def test_missing_required_pieces_are_named_and_nothing_is_invented(acct):
    add(acct, "White shirt", "shirts", "white"); add(acct, "Navy chinos", "pants", "navy")          # no shoes
    m = inspiration.match(inspiration.BY_ID["crisp-office"], service.load_items(acct))
    assert not m["complete"] and any("shoes" in x for x in m["missing"]) and m["summary"].startswith("Not possible yet")
    assert set(m["item_ids"]) <= {i["id"] for i in service.load_items(acct)}
    assert inspiration.match(inspiration.BY_ID["white-denim"], [])["item_ids"] == []


def test_unavailable_items_and_reuse_are_excluded(acct):
    a = add(acct, "White tee", "tshirts", "white", status="laundry"); add(acct, "Denim", "jeans_shorts", "denim"); add(acct, "White shoes", "shoes", "white")
    m = inspiration.match(inspiration.BY_ID["white-denim"], service.load_items(acct))
    assert not m["complete"] and a not in m["item_ids"] and any("tee" in x for x in m["missing"])
    ids = inspiration.match(inspiration.BY_ID["grey-white"], wardrobe(acct))["item_ids"]
    assert len(ids) == len(set(ids))


def test_dress_looks_do_not_need_a_top(acct):
    add(acct, "Linen dress", "dresses", "beige"); add(acct, "White sneakers", "shoes", "white")
    assert inspiration.match(inspiration.BY_ID["dress-sneakers"], service.load_items(acct))["complete"]


# ---------- item styling ----------
def ctx(c): return service.build_ctx(c, None, None, "", 0)


def test_ways_to_wear_contain_the_item_and_only_owned_pieces(acct):
    items = wardrobe(acct)
    shirt = next(i for i in items if i["name"] == "White shirt")
    r = styling.style_item(shirt, items, ctx(acct))
    assert r["ways"] and len(r["ways"]) <= 3
    owned = {i["id"] for i in items}
    for w in r["ways"]:
        assert shirt["id"] in w["item_ids"] and set(w["item_ids"]) <= owned and w["style"]["story"]
    sigs = [w["signature"] for w in r["ways"]]
    assert len(sigs) == len(set(sigs))
    assert r["intro"].startswith("Your White shirt works with")
    for p in r["partners"]:
        assert p["id"] in owned and p["reason"] and p["slot"] != "top"


def test_partners_rank_by_real_compatibility(acct):
    items = wardrobe(acct)
    shirt = next(i for i in items if i["name"] == "White shirt")
    r = styling.style_item(shirt, items, ctx(acct))
    bottoms = [p["name"] for p in r["partners"] if p["slot"] == "bottom"]
    assert set(bottoms) == {"Navy chinos", "Blue jeans"}


def test_laundry_pieces_are_not_suggested_as_partners(acct):
    items = wardrobe(acct)
    for i in items:
        if i["name"] == "Brown loafers":
            acct.execute("UPDATE items SET status='laundry' WHERE id=?", (i["id"],))
    items = service.load_items(acct)
    r = styling.style_item(next(i for i in items if i["name"] == "White shirt"), items, ctx(acct))
    assert "Brown loafers" not in [p["name"] for p in r["partners"]] and all("Brown loafers" not in [x["name"] for x in w["items"]] for w in r["ways"])


def test_item_with_no_partners_is_honest(acct):
    only = add(acct, "Lone shirt", "shirts", "white")
    r = styling.style_item(service.load_items(acct)[0], service.load_items(acct), ctx(acct))
    assert r["ways"] == [] and r["partners"] == [] and "Add a few more pieces" in r["intro"]


def test_bag_and_accessory_styling_and_care_notes(acct):
    items = wardrobe(acct)
    bag = next(i for i in items if i["name"] == "Tan tote")
    r = styling.style_item(bag, items, ctx(acct))
    assert r["ways"] and all(bag["id"] in w["item_ids"] for w in r["ways"])
    add(acct, "Linen shirt", "shirts", "beige", material="Linen blend")
    shirt = [i for i in service.load_items(acct) if i["name"] == "Linen shirt"][0]
    assert "Linen" in styling.style_item(shirt, service.load_items(acct), ctx(acct))["care"]
    assert styling.style_item(bag, items, ctx(acct))["care"] == ""             # no material recorded: no fabric advice invented


def test_every_category_has_general_tips():
    assert {c[0] for c in db.DEFAULT_CATEGORIES} <= set(styling.TIPS)


# ---------- story ----------
def test_story_is_plain_language_grounded_and_has_no_score_jargon(acct):
    items = wardrobe(acct)
    outs, _ = engine.generate(items, ctx(acct), 3, 1)
    for o in outs:
        s = o["style"]["story"]
        assert 40 < len(s) <= 900 and "/100" not in s and "score" not in s.lower() and "Focal point" not in s
        names = {i["name"] for i in o["items"]}
        assert any(n in s for n in names), s


# ---------- editorial modules ----------
def test_editorial_uses_only_owned_items_and_is_honest_when_empty(acct):
    from app import editorial
    ctx = service.build_ctx(acct, None, None, "", 0)
    empty = editorial.editorial([], ctx)
    assert empty == {"versatile": [], "colours_to_try": [], "one_piece_ways": None, "week_edit": []}
    items = wardrobe(acct)
    e = editorial.editorial(items, service.build_ctx(acct, None, None, "", 0))
    ids = {i["id"] for i in items}
    assert e["versatile"] and all(v["id"] in ids and v["pairs_with"] > 0 for v in e["versatile"])
    owned = {i["primary_color"] for i in items}
    assert all(c["colour"] not in owned for c in e["colours_to_try"])          # only colours they do NOT own
    assert e["week_edit"] and all(set(o["item_ids"]) <= ids for o in e["week_edit"])
    if e["one_piece_ways"]:
        assert 2 <= len(e["one_piece_ways"]["ways"]) <= 3 and all(e["one_piece_ways"]["item"]["id"] in w["item_ids"] for w in e["one_piece_ways"]["ways"])


# ---------- search, stylist request, face-off ----------
def test_search_finds_example_queries_and_is_honest_about_no_match():
    ids = lambda q: [l["id"] for l in inspiration.search(q)]
    assert "airport-comfort" in ids("casual airport outfits")
    assert "old-money" in ids("old money aesthetic")
    assert "wedding-guest" in ids("wedding guest inspiration")
    assert "elegant-office" in ids("elegant office outfits")
    assert "dinner-date-dress" in ids("date night outfits") or "navy-white-loafers" in ids("date night outfits")
    assert "little-black-dress" in ids("black dress styling")
    assert "neutral-capsule" in ids("neutral capsule wardrobe")
    assert inspiration.search("zzzz qqqq") == [] and inspiration.search("outfits") == [] and inspiration.search("") == []


def test_request_reads_occasion_and_owned_item_and_reports_what_it_understood(acct):
    from app import request as rq
    items = wardrobe(acct)
    ctx = service.build_ctx(acct, None, None, "", 0)
    r = rq.run(items, ctx, "Style my white shirt for work")
    assert r["mode"] == "rule-based" and any("White shirt" in u for u in r["understood"]) and any("work" in u for u in r["understood"])
    assert r["outfits"] and all(any(i["name"] == "White shirt" for i in o["items"]) for o in r["outfits"])
    r2 = rq.run(items, ctx, "xyzzy plugh")
    assert r2["not_understood"] and r2["outfits"]                       # says it did not understand, still shows general looks
    add(acct, "Beige blazer", "tops_blouses", "beige", 4, status="laundry")
    items = service.load_items(acct)
    assert "not available" in rq.run(items, ctx, "style my beige blazer")["message"]
    assert rq.run([], ctx, "anything")["outfits"] == []


def test_faceoff_pick_is_a_recommendation_with_a_reason(acct):
    from app import faceoff
    items = {i["name"]: i for i in wardrobe(acct)}
    a = [items["White shirt"], items["Navy chinos"], items["Brown loafers"]]
    b = [items["Black tee"], items["Blue jeans"], items["White sneakers"]]
    ctx = service.build_ctx(acct, None, None, "", 0)
    r = faceoff.compare(a, b, ctx)
    assert r["ai_pick"] in ("a", "b", "tie") and r["reason"]
    assert faceoff.compare(a, a, ctx)["ai_pick"] == "tie"


def test_migration_3_adds_cover_and_faceoffs_without_touching_collections(acct):
    acct.execute("INSERT INTO collections(name) VALUES('x')")
    assert acct.execute("SELECT cover_look_id FROM collections").fetchone()[0] == ""
    acct.execute("INSERT INTO faceoffs(a,b,ai_pick,choice) VALUES('1-2','3-4','a','skip')")
    assert acct.execute("SELECT COUNT(*) FROM faceoffs").fetchone()[0] == 1


def test_cache_policy_never_lets_private_data_be_shared_cached():
    from app import security
    cp = security.cache_policy
    assert cp("/api/items") == "no-store" and cp("/api/export/backup") == "no-store" and cp("/api/x.js") == "no-store"
    assert cp("/") == "no-store" and cp("/index.html") == "no-store"
    assert cp("/app.js") == "no-cache" and cp("/fonts/Fraunces.woff2") == "no-cache" and cp("/icons/icon-192.png") == "no-cache"
    assert cp("/media/a.jpg", "private, max-age=3600") == "private, max-age=3600" and "public" not in cp("/media/a.jpg")
