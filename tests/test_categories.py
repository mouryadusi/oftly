"""2.0 category model: ten user-facing categories, Accessories contains watches/glasses/jewelry/belts, 'Other Accessories' is gone; data migration for existing wardrobes;
gender personalisation never restricts; hidden categories validated."""
import sqlite3
import sys
import uuid
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
import handler_harness  # noqa: E402
handler_harness.install()
from app import config, db  # noqa: E402
from app import main as M  # noqa: E402
from app.models import ItemIn  # noqa: E402


@pytest.fixture
def acct(tmp_path, monkeypatch):
    monkeypatch.setenv("OFTLY_DATA", str(tmp_path)); db._ready.clear()
    tok = config.set_user(uuid.uuid4().hex)
    yield tmp_path
    config._uid.reset(tok)


def test_fresh_database_has_the_default_categories_and_accessory_children(acct):
    cats = M.categories()
    top = [c["id"] for c in cats if not c["parent"]]
    assert top == ["shirts", "tshirts", "tops_blouses", "pants", "jeans_shorts", "skirts", "dresses", "shoes", "bags", "accessories", "jackets", "coats", "traditional", "other_clothing"]   # 5.0 added the last four
    assert {c["id"] for c in cats if c["parent"] == "shoes"} == {"sneakers", "formal_shoes", "boots", "sandals", "heels", "flats", "other_shoes"}
    assert {c["id"]: c["slot"] for c in cats}["jackets"] == "outer" and {c["id"]: c["slot"] for c in cats}["sneakers"] == "shoes"
    assert {c["id"] for c in cats if c["parent"] == "accessories"} == {"watches", "sunglasses", "jewelry", "belts"}
    assert "other_accessories" not in {c["id"] for c in cats}


def test_existing_wardrobe_is_migrated_without_losing_items(acct):
    # build a version-3 database exactly as 2.0.0 shipped it, with the old categories and an 'Other accessories' item
    path = db.db_path(); path.parent.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(path); c.execute("CREATE TABLE schema_version(version INTEGER)")
    for n, sql in enumerate(db.MIGRATIONS[:3], 1):
        c.executescript(sql); c.execute("INSERT INTO schema_version VALUES(?)", (n,))
    old = [("shirts", "Shirts", "top"), ("watches", "Watches", "accessory"), ("sunglasses", "Glasses & Sunglasses", "accessory"), ("jewelry", "Jewelry", "accessory"),
           ("belts", "Belts", "accessory"), ("other_accessories", "Other Accessories", "accessory")]
    c.executemany("INSERT INTO categories(id,label,slot,sort) VALUES(?,?,?,?)", [(i, l, s, n) for n, (i, l, s) in enumerate(old)])
    for name, cat in (("Silver watch", "watches"), ("Odd scarf", "other_accessories"), ("White shirt", "shirts")):
        c.execute("INSERT INTO items(name,category) VALUES(?,?)", (name, cat))
    c.commit(); c.close()
    db._ready.clear()
    with db.conn() as cx:
        rows = {r["name"]: r["category"] for r in cx.execute("SELECT name,category FROM items")}
        cats = {r["id"]: r["parent"] for r in cx.execute("SELECT id,parent FROM categories")}
    assert rows == {"Silver watch": "watches", "Odd scarf": "accessories", "White shirt": "shirts"}
    assert "other_accessories" not in cats and cats["accessories"] == "" and cats["watches"] == "accessories"


def test_accessories_filter_includes_its_children(acct):
    with db.conn() as c:
        pass
    for n, cat in (("Silver watch", "watches"), ("Brown belt", "belts"), ("Scarf", "accessories"), ("White shirt", "shirts")):
        M.create_item(ItemIn(name=n, category=cat))
    names = {i["name"] for i in M.list_items(category="accessories")["items"]}
    assert names == {"Silver watch", "Brown belt", "Scarf"}
    assert {i["name"] for i in M.list_items(category="watches")["items"]} == {"Silver watch"}


def test_gender_personalisation_is_a_default_not_a_restriction(acct):
    assert M.categories_personalise(gender="male")["hidden_categories"] == ["skirts", "dresses"]
    assert M.categories_personalise(gender="female")["hidden_categories"] == [] and M.categories_personalise(gender="other")["hidden_categories"] == []
    M.put_prefs({"gender": "male", "hidden_categories": ["skirts", "dresses"]})
    M.create_item(ItemIn(name="Black dress", category="dresses"))          # hidden categories can still be used
    assert M.list_items(category="dresses")["total"] == 1
    M.put_prefs({"hidden_categories": []})                                 # and restored at any time
    assert M.get_prefs()["hidden_categories"] == []


def test_hidden_categories_validation(acct):
    with pytest.raises(Exception) as e:
        M.put_prefs({"hidden_categories": ["watches"]})                    # children can't be hidden alone
    assert "main categories" in str(e.value.detail)
    every = [c["id"] for c in M.categories() if not c["parent"]]
    with pytest.raises(Exception) as e:
        M.put_prefs({"hidden_categories": every})
    assert "at least one" in str(e.value.detail)
    with pytest.raises(Exception):
        M.put_prefs({"gender": "robot"})
    for g in ("male", "female", "other"):
        assert M.put_prefs({"gender": g})["gender"] == g



def test_custom_category_creation_still_works_with_the_parent_column(acct):
    from app.models import CategoryIn
    M.add_category(CategoryIn(id="hats", label="Hats", slot="accessory"))
    row = [c for c in M.categories() if c["id"] == "hats"][0]
    assert row["parent"] == "" and row["label"] == "Hats"
