"""5.0 wardrobe sections: clothes stand, shoe rack, accessories. Sections come from the category's slot on the server, so shoes can never be
filed with clothes and accessories never count as clothing."""
import sys
import uuid
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
import handler_harness  # noqa: E402
handler_harness.install()
from app import config, db, engine, service  # noqa: E402
from app import main as M  # noqa: E402
from app.models import ItemIn  # noqa: E402


@pytest.fixture
def data(tmp_path, monkeypatch):
    monkeypatch.setenv("OFTLY_DATA", str(tmp_path)); db._ready.clear()
    tok = config.set_user(uuid.uuid4().hex)
    yield tmp_path
    config._uid.reset(tok)


def add(name, cat, col="black", **kw):
    return M.create_item(ItemIn(name=name, category=cat, primary_color=col, **kw), None)


def listing(section="", **kw):
    return M.list_items(section=section, page=1, page_size=100, unworn_days=0, palette="", min_formality=0, **kw)["items"]


def test_every_default_category_maps_to_exactly_one_section(data):
    for cat in M.categories():
        assert service.SECTION_OF_SLOT[cat["slot"]] in ("clothes", "shoes", "accessories"), cat


def test_items_are_placed_in_the_right_section_and_shoes_never_in_clothes(data):
    add("White shirt", "shirts"); add("Black trousers", "pants"); add("Navy jacket", "jackets", "navy"); add("Camel coat", "coats", "camel")
    add("Cream kurta", "traditional", "cream"); add("White sneakers", "sneakers", "white"); add("Brown boots", "boots", "brown"); add("Black heels", "heels")
    add("Tan loafers", "formal_shoes", "tan"); add("Plain shoes", "shoes", "white"); add("Leather tote", "bags", "tan"); add("Steel watch", "watches", "silver"); add("Brown belt", "belts", "brown")
    clothes, shoes, acc = listing("clothes"), listing("shoes"), listing("accessories")
    assert {i["name"] for i in clothes} == {"White shirt", "Black trousers", "Navy jacket", "Camel coat", "Cream kurta"}
    assert {i["name"] for i in shoes} == {"White sneakers", "Brown boots", "Black heels", "Tan loafers", "Plain shoes"}
    assert {i["name"] for i in acc} == {"Leather tote", "Steel watch", "Brown belt"}
    assert all(i["section"] == "clothes" for i in clothes) and all(i["section"] == "shoes" for i in shoes) and all(i["section"] == "accessories" for i in acc)
    assert not any(i["category"] in ("sneakers", "boots", "heels", "formal_shoes", "shoes") for i in clothes)
    assert len(listing("")) == 13                                      # no section: everything, nothing lost


def test_layers_only_when_asked_for_and_traditional_is_a_one_piece_look(data):
    for n, c in (("White shirt", "shirts"), ("Black trousers", "pants"), ("White sneakers", "sneakers")):
        add(n, c, "white" if "White" in n else "black")
    add("Navy jacket", "jackets", "navy"); add("Cream kurta", "traditional", "cream"); add("Odd thing", "other_clothing", "red")
    def used(**kw):
        out = M.generate(**{"occasion": None, "season": None, "destination": "", "day": 0, "count": 6, "seed": 1, "exclude": "", **kw})["outfits"]
        assert out
        return out, {i["name"] for o in out for i in o["items"]}
    out, names = used()
    assert "Navy jacket" not in names, "no layer without a reason (no season, weather or dressy occasion)"
    assert "Odd thing" not in names, "'Other clothing' is still not combined"
    assert any(o["complete"] for o in out)
    assert any(i["name"] == "Cream kurta" for o in out for i in o["items"]), "traditional clothing is a complete one-piece look"
    assert all(len([i for i in o["items"] if i["slot"] in ("top", "bottom")]) == 0 for o in out if any(i["name"] == "Cream kurta" for i in o["items"]))
    _, names = used(occasion="work")
    assert "Navy jacket" in names, "a dressy occasion asks for a layer"
    _, names = used(season="winter")
    assert "Navy jacket" in names
    _, names = used(season="summer", occasion="work")
    assert "Navy jacket" not in names, "never layered for summer"


def test_old_database_gets_the_new_categories_and_keeps_custom_ones(data):
    with db._raw_conn() as c:                                          # a database as 4.0 left it: migrations 1-7 and a custom category
        c.execute("CREATE TABLE IF NOT EXISTS schema_version(version INTEGER)")
        for n, stmt in enumerate(db.MIGRATIONS[:7], 1):
            c.executescript(stmt); c.execute("INSERT INTO schema_version VALUES(?)", (n,))
        c.executemany("INSERT INTO categories(id,label,slot,sort,parent) VALUES(?,?,?,?,?)", [("shirts", "Shirts", "top", 0, ""), ("shoes", "Shoes & Footwear", "shoes", 7, ""), ("mine", "My thing", "accessory", 20, "")])
        c.execute("INSERT INTO items(name,category) VALUES('Old shoe','shoes')")
    db.init_db()
    ids = {c["id"]: c for c in M.categories()}
    assert {"jackets", "coats", "traditional", "other_clothing", "sneakers", "formal_shoes", "boots", "sandals", "heels", "flats", "other_shoes", "mine"} <= set(ids)
    assert ids["sneakers"]["parent"] == "shoes" and ids["jackets"]["slot"] == "outer" and ids["traditional"]["slot"] == "dress"   # migration 9
    assert [i["name"] for i in listing("shoes")] == ["Old shoe"]
    db.init_db()                                                       # idempotent
    assert len([c for c in M.categories() if c["id"] == "jackets"]) == 1


def test_migration_list_and_default_list_agree(data):
    import re
    sql = db.MIGRATIONS[7]
    migrated = set(re.findall(r"SELECT '([a-z_]+)','", sql))
    assert migrated == {c[0] for c in db.NEW_CATEGORIES}


def test_garment_usage_lists_outfits_and_wear_days_and_deleting_a_diary_entry_keeps_garments(data):
    a, b, s = add("Shirt", "shirts"), add("Trousers", "pants"), add("Sneakers", "sneakers")
    o = M.create_outfit(M.OutfitIn(name="Weekday", item_ids=[a["id"], b["id"], s["id"]]), None)
    u0 = M.item_usage(a["id"]); assert [x["name"] for x in u0["outfits"]] == ["Weekday"] and u0["outfits"][0]["pieces"] == 3 and u0["wears"] == []
    M.wear(o["id"], M.WearIn(date=None)); M.wear(o["id"], M.WearIn(date=None))          # twice the same day stays one entry
    u1 = M.item_usage(s["id"]); assert len(u1["wears"]) == 1
    M.delete_calendar(u1["wears"][0]["calendar_id"])
    assert M.item_usage(a["id"])["wears"] == [] and M.read_item(a["id"])["name"] == "Shirt" and M.read_outfit(o["id"])["id"] == o["id"]


def test_edit_and_delete_a_garment_keep_its_section_consistent(data):
    g = add("Trainers", "sneakers", "white")
    M.update_item(g["id"], {"name": "Trainers v2", "primary_color": "grey"})
    got = M.read_item(g["id"]); assert (got["name"], got["primary_color"], got["section"]) == ("Trainers v2", "grey", "shoes")
    M.update_item(g["id"], {"category": "boots"}); assert M.read_item(g["id"])["section"] == "shoes"
    M.update_item(g["id"], {"category": "shirts"}); assert M.read_item(g["id"])["section"] == "clothes"     # moving it is an explicit edit
    M.delete_item(g["id"])
    assert listing("") == []


def test_purge_user_dir_removes_everything_and_refuses_other_paths(tmp_path, monkeypatch):
    monkeypatch.setenv("OFTLY_DATA", str(tmp_path))
    uid = "a" * 32
    d = tmp_path / "users" / uid
    (d / "media").mkdir(parents=True); (d / "private").mkdir()
    (d / "media" / "x.jpg").write_bytes(b"1"); (d / "private" / "o.jpg").write_bytes(b"2"); (d / "wardrobe.db").write_bytes(b"3")
    other = tmp_path / "users" / ("b" * 32); other.mkdir(); (other / "keep.txt").write_text("k")
    assert config.purge_user_dir(uid) is True and not d.exists()
    assert (other / "keep.txt").exists()                       # a neighbour is untouched
    assert config.purge_user_dir(uid) is True                  # already gone is fine
    for bad in ("../users", "..", "x/../../etc"):
        with pytest.raises(ValueError):
            config.purge_user_dir(bad)


def test_clients_send_the_persons_own_calendar_day_when_wearing():
    """The server clock is UTC. A client that sends no date records 'today' on the wrong day for people far from UTC (found in the 5.0 review)."""
    root = Path(__file__).resolve().parent.parent
    for f in list((root / "frontend").glob("*.js")):
        t = f.read_text()
        assert '/wear`, { method: "POST", body: {} }' not in t, f.name
    for f in (root / "ios" / "OFTLY").rglob("*.swift"):
        assert "WearBody(date: nil)" not in f.read_text(), f.name


def test_reverse_styling_anchor(data):
    shirt, shirt2 = add("White shirt", "shirts", "white"), add("Blue shirt", "shirts", "blue")
    pants, pants2 = add("Navy trousers", "pants", "navy"), add("Grey trousers", "pants", "grey")
    shoes, watch, coat = add("Brown loafers", "formal_shoes", "brown"), add("Steel watch", "watches", "silver"), add("Camel coat", "coats", "camel")
    for anchor in (shirt, pants, shoes):
        r = M.generate(occasion=None, season=None, destination="", day=0, count=4, seed=3, exclude="", anchor=anchor["id"])
        assert r["outfits"] and r["anchor"] == anchor["id"]
        assert all(anchor["id"] in o["item_ids"] for o in r["outfits"]), "every outfit must contain the chosen piece"
        owned = {i["id"] for i in (shirt, shirt2, pants, pants2, shoes, watch)}
        assert all(set(o["item_ids"]) <= owned for o in r["outfits"]), "only owned garments"
    r = M.generate(occasion=None, season=None, destination="", day=0, count=4, seed=3, exclude="", anchor=watch["id"])
    assert r["outfits"] and all(watch["id"] in o["item_ids"] for o in r["outfits"])
    r = M.generate(occasion=None, season=None, destination="", day=0, count=4, seed=3, exclude="", anchor=coat["id"])   # a coat anchor always brings the coat
    assert r["outfits"] and all(coat["id"] in o["item_ids"] for o in r["outfits"])
    assert "outer layer" in r["outfits"][0]["style"]["advice"]
    odd = add("Odd thing", "other_clothing", "red")
    r = M.generate(occasion=None, season=None, destination="", day=0, count=4, seed=3, exclude="", anchor=odd["id"])
    assert r["outfits"] == [] and r["mode"] == "anchor" and "does not combine" in r["message"]
    with pytest.raises(Exception):
        M.generate(occasion=None, season=None, destination="", day=0, count=4, seed=3, exclude="", anchor=99999)
    with db.conn() as c:
        c.execute("UPDATE items SET status='laundry' WHERE id=?", (shirt["id"],))
    r = M.generate(occasion=None, season=None, destination="", day=0, count=4, seed=3, exclude="", anchor=shirt["id"])
    assert r["outfits"] == [] and "laundry" in r["message"]


def test_advice_is_grounded_and_anchor_led(data):
    shirt = add("Navy shirt", "shirts", "navy")
    add("Cream trousers", "pants", "cream"); add("Brown loafers", "formal_shoes", "brown")
    r = M.generate(occasion="work", season=None, destination="", day=0, count=1, seed=1, exclude="", anchor=shirt["id"])
    st = r["outfits"][0]["style"]
    assert st["story"].startswith("Built around your Navy shirt.")
    adv = st["advice"]
    assert "cream" in adv and "navy" in adv and "contrast" in adv            # light trousers against a deep shirt
    assert "Brown formal shoes" in adv or "Brown" in adv
    assert "Tuck your Navy shirt in" in adv
    assert "fabric" not in adv and "fit" not in adv.lower().replace("fits", "")   # never claims what it cannot know
    from app.engine import NEUTRAL
    assert "charcoal" in NEUTRAL and "camel" in NEUTRAL


def test_advice_mentions_pattern_only_when_recorded(data):
    m = M.create_item(__import__("app.models", fromlist=["ItemIn"]).ItemIn(name="Striped shirt", category="shirts", primary_color="white", pattern="striped", formality=3), None)
    add("Navy trousers", "pants", "navy"); add("Brown loafers", "formal_shoes", "brown")
    adv = M.generate(occasion=None, season=None, destination="", day=0, count=1, seed=1, exclude="", anchor=m["id"])["outfits"][0]["style"]["advice"]
    assert "striped" in adv and "focal point" in adv
    plain = M.generate(occasion=None, season=None, destination="", day=0, count=1, seed=1, exclude="", anchor=add("Plain tee", "tshirts", "grey")["id"])["outfits"]
    assert plain and "focal point" not in plain[0]["style"]["advice"]


def test_real_http_check_script_targets_routes_that_exist():
    """The real-server script has never run (no FastAPI here). This at least stops it drifting from the actual route table."""
    root = Path(__file__).resolve().parent.parent
    routes = (root / "backend/app/main.py").read_text() + (root / "backend/app/auth.py").read_text()
    for path in ("/api/uploads", "/api/items", "/api/outfits/generate", "/api/outfits", "/api/calendar", "/api/export", "/api/auth/forgot", "/api/auth/reset",
                 "/api/auth/logout", "/api/auth/account", "/api/auth/register", "/api/auth/login", "/api/health"):
        assert f'"{path}' in routes or f'"{path.replace("/api/auth", "")}' in routes, path
    assert "wear" in routes and "/usage" in routes
