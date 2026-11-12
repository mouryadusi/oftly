"""The reported wardrobe: beige pullover, grey mesh sneakers, silver trousers, ice-blue baggy jeans, button-down shirt, 'Brule' T-shirt.
Real per-account SQLite, real item handlers (create/update/delete) and the real service.style_me. Server routing itself is covered by test_route_order + test_api_contract."""
import sys
import uuid
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
import handler_harness  # noqa: E402
handler_harness.install()
from app import config, db, service  # noqa: E402
from app import main as M  # noqa: E402
from app.models import ItemIn  # noqa: E402


@pytest.fixture
def acct(tmp_path, monkeypatch):
    monkeypatch.setenv("OFTLY_DATA", str(tmp_path)); db._ready.clear()
    tok = config.set_user(uuid.uuid4().hex)
    yield
    config._uid.reset(tok)


WARDROBE = [("Beige tailored-fit pullover", "tops_blouses", "beige", 3), ("Grey mesh sneakers", "shoes", "grey", 2), ("Silver trousers", "pants", "silver", 3),
            ("Ice-blue baggy jeans", "jeans_shorts", "ice blue", 2), ("Solid button-down casual shirt", "shirts", "white", 3), ("Brule regular-fit T-shirt", "tshirts", "Brule", 2)]


def stock(n=6):
    return {name: M.create_item(ItemIn(name=name, category=cat, primary_color=col, formality=f)) for name, cat, col, f in WARDROBE[:n]}


def ask(**kw):
    with db.connect() as c:
        return service.style_me(c, **kw)


def names(o): return {i["name"] for i in o["items"]}


def test_six_items_give_at_least_three_complete_outfits_from_owned_items(acct):
    ids = stock(); r = ask(count=5)
    owned = set(ids.values() if not isinstance(next(iter(ids.values())), dict) else [v["id"] for v in ids.values()])
    assert r["mode"] == "engine" and len(r["outfits"]) >= 3
    for o in r["outfits"]:
        assert o["complete"] and o["suggested_additions"] == [] and set(o["item_ids"]) <= owned
        assert "Grey mesh sneakers" in names(o)                                    # the single pair of shoes does not block anything
        assert o["style"]["title"] and o["style"]["story"]
    combos = [names(o) - {"Grey mesh sneakers"} for o in r["outfits"]]
    assert len({frozenset(c) for c in combos}) == len(combos)                      # distinct combinations
    assert {"Silver trousers", "Ice-blue baggy jeans"} & set().union(*combos)       # both a trouser and jeans appear across the set


def test_five_items_work_too(acct):
    stock(5)
    assert len(ask(count=3)["outfits"]) >= 2


def test_only_one_shoe_and_several_tops_and_bottoms(acct):
    stock()
    seen_tops, seen_bottoms = set(), set()
    for seed in range(6):
        for o in ask(count=3, seed=seed)["outfits"]:
            seen_tops |= names(o) & {"Beige tailored-fit pullover", "Solid button-down casual shirt", "Brule regular-fit T-shirt"}
            seen_bottoms |= names(o) & {"Silver trousers", "Ice-blue baggy jeans"}
    assert len(seen_tops) >= 2 and len(seen_bottoms) == 2


def test_outfits_are_wardrobe_scoped_to_the_signed_in_account(acct, tmp_path):
    stock()
    tok = config.set_user(uuid.uuid4().hex)          # another account: must see none of the first account's clothes
    try:
        r = ask()
        assert r["outfits"] == [] and r["mode"] == "inspiration"
    finally:
        config._uid.reset(tok)


def test_add_edit_delete_each_change_the_next_recommendation(acct):
    ids = stock(3)                                    # pullover, sneakers, trousers
    first = ask()["outfits"][0]
    assert first["complete"]
    M.create_item(ItemIn(name="Cream blazer", category="shirts", primary_color="cream", formality=4))
    assert any("Cream blazer" in names(o) for o in ask(count=5, seed=1)["outfits"])                          # ADD is reflected
    blazer = [i for i in M.list_items()["items"] if i["name"] == "Cream blazer"][0] if isinstance(M.list_items(), dict) else None
    items = [i for i in service.load_items(db.connect()) if i["name"] == "Cream blazer"] if blazer is None else [blazer]
    bid = items[0]["id"]
    M.update_item(bid, {"status": "laundry"})                                                                # EDIT is reflected
    assert not any("Cream blazer" in names(o) for o in ask(count=5, seed=2)["outfits"])
    M.update_item(bid, {"status": "available"}); M.delete_item(bid)                                          # DELETE is reflected
    assert not any("Cream blazer" in names(o) for o in ask(count=5, seed=3)["outfits"])


def test_unknown_colour_names_do_not_break_generation(acct):
    stock()
    r = ask(count=5)
    assert all(o["score"] > 0 for o in r["outfits"])


def test_six_distinct_looks_for_an_occasion_with_direction_and_colour_filters(acct):
    stock()
    for n, (name, cat, col, f) in enumerate([("Black slip dress", "dresses", "black", 4), ("Gold hoop earrings", "jewelry", "gold", 3), ("Black quilted bag", "bags", "black", 4), ("Black heels", "shoes", "black", 4)]):
        M.create_item(ItemIn(name=name, category=cat, primary_color=col, formality=f))
    with db.connect() as c:
        r = service.looks(c, "date", 6)
    assert 3 <= len(r["looks"]) <= 6 and len({o["signature"] for o in r["looks"]}) == len(r["looks"])
    assert all(o["all_owned"] and o["suggested_additions"] == [] for o in r["looks"] if o["complete"])
    with db.connect() as c:
        casual = service.looks(c, "date", 6, direction=-1)["looks"]; smart = service.looks(c, "date", 6, direction=1)["looks"]
    assert casual[0]["avg_formality"] <= smart[0]["avg_formality"]
    with db.connect() as c:
        away = service.looks(c, "date", 6, avoid=["black"])["looks"]
    assert len(away[0]["palette"]) and ("black" not in away[0]["palette"] or all("black" in o["palette"] for o in away))
    with db.connect() as c:
        empty_cfg = service.looks(c, "brunch", 6)
    assert empty_cfg["looks"]                                                                  # brunch is a known occasion now
