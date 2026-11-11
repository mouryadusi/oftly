"""Outfit suggestions must never leave a person with an empty screen. Each case uses a REAL per-account SQLite database and the REAL service.style_me."""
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
    yield tmp_path
    config._uid.reset(tok)


def add(cat, name, colour, **kw):
    return M.create_item(ItemIn(name=name, category=cat, primary_color=colour, **kw))


def ask(**kw):
    with db.connect() as c:
        return service.style_me(c, **kw)


def test_empty_wardrobe_gets_inspiration_not_a_blank_screen(acct):
    r = ask()
    assert r["outfits"] == [] and r["mode"] == "inspiration" and len(r["inspiration"]) >= 4
    assert all(i["title"] and i["pieces"] and i["matched"] == [] for i in r["inspiration"])        # nothing claimed as owned


def test_top_and_bottom_without_shoes_still_gets_outfits_with_labelled_suggestion(acct):
    add("shirts", "White shirt", "white"); add("jeans_shorts", "Blue jeans", "denim")
    r = ask()
    assert r["mode"] == "fallback" and r["outfits"]
    o = r["outfits"][0]
    assert not o["complete"] and o["missing"] == ["shoes"] and o["suggested_additions"][0]["owned"] is False
    assert len(o["item_ids"]) == 2 and o["style"]["title"]                       # only owned items; styled explanation present


def test_single_garment_gets_an_outfit_with_suggested_partners(acct):
    add("tshirts", "Navy tee", "navy")
    r = ask()
    o = r["outfits"][0]
    assert len(o["item_ids"]) == 1 and set(o["missing"]) == {"shoes", "bottom"}
    assert all(s["owned"] is False for s in o["suggested_additions"])


def test_only_a_bottom_and_only_a_dress(acct):
    add("pants", "Black trousers", "black")
    assert ask()["outfits"][0]["missing"][-1] == "top"
    add("dresses", "Green dress", "green")
    assert any(len(o["item_ids"]) == 1 and not o["complete"] for o in ask(count=5)["outfits"])


def test_complete_wardrobe_still_uses_the_main_engine(acct):
    add("shirts", "White shirt", "white"); add("pants", "Black trousers", "black"); add("shoes", "Black shoes", "black")
    r = ask()
    assert r["mode"] == "engine" and r["outfits"][0]["complete"] and r["outfits"][0]["suggested_additions"] == []


def test_exhausted_combinations_repeat_instead_of_going_blank(acct):
    add("shirts", "White shirt", "white"); add("pants", "Black trousers", "black"); add("shoes", "Black shoes", "black")
    first = ask()["outfits"][0]["signature"]
    r = ask(exclude={first})
    assert r["outfits"] and r["outfits"][0]["repeat"] is True and "seen" in r["message"].lower()


def test_everything_in_the_laundry_still_suggests_with_a_note(acct):
    add("shirts", "White shirt", "white", status="laundry"); add("pants", "Black trousers", "black", status="laundry")
    r = ask()
    assert r["outfits"] and "laundry" in r["message"]


def test_only_accessories_gets_inspiration(acct):
    add("bags", "Tote", "black")
    r = ask()
    assert r["outfits"] == [] and r["mode"] == "inspiration" and r["inspiration"]


def test_new_item_changes_the_suggestions(acct):
    add("shirts", "White shirt", "white"); add("pants", "Black trousers", "black")
    assert ask()["outfits"][0]["missing"] == ["shoes"]
    add("shoes", "White sneakers", "white")
    assert ask()["outfits"][0]["complete"]
