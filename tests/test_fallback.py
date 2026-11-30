"""Incomplete wardrobes: partial outfits are labelled incomplete with what is missing; a single garment, or only laundry/retired pieces, is never presented as an outfit. Each case uses a REAL per-account SQLite database and the REAL service.style_me."""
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


def test_single_garment_is_not_an_outfit(acct):
    add("tshirts", "Navy tee", "navy")
    r = ask()
    assert r["outfits"] == [] and r["mode"] == "inspiration" and r["diagnosis"]["missing"] == ["shoes", "a bottom (or a dress)"]


def test_only_a_bottom_or_only_a_dress_is_not_an_outfit(acct):
    add("pants", "Black trousers", "black")
    assert ask()["outfits"] == []
    add("dresses", "Green dress", "green")
    assert ask(count=5)["outfits"] == []                      # still only unshod single pieces: nothing to call an outfit


def test_two_pieces_make_an_incomplete_outfit_that_says_what_is_missing(acct):
    add("tshirts", "Navy tee", "navy"); add("shoes", "White sneakers", "white")
    o = ask()["outfits"][0]
    assert o["complete"] is False and o["missing"] == ["bottom"] and len(o["item_ids"]) == 2
    assert all(s["owned"] is False for s in o["suggested_additions"])


def test_dress_with_shoes_is_complete_and_uses_the_engine(acct):
    add("dresses", "Green dress", "green"); add("shoes", "Black heels", "black")
    r = ask()
    assert r["mode"] == "engine" and r["outfits"][0]["complete"] is True and r["outfits"][0]["missing"] == []


def test_complete_wardrobe_still_uses_the_main_engine(acct):
    add("shirts", "White shirt", "white"); add("pants", "Black trousers", "black"); add("shoes", "Black shoes", "black")
    r = ask()
    assert r["mode"] == "engine" and r["outfits"][0]["complete"] and r["outfits"][0]["suggested_additions"] == []


def test_exhausted_combinations_repeat_instead_of_going_blank(acct):
    add("shirts", "White shirt", "white"); add("pants", "Black trousers", "black"); add("shoes", "Black shoes", "black")
    first = ask()["outfits"][0]["signature"]
    r = ask(exclude={first})
    assert r["outfits"] and r["outfits"][0]["repeat"] is True and "seen" in r["message"].lower()


def test_everything_in_the_laundry_means_nothing_is_styled(acct):
    add("shirts", "White shirt", "white", status="laundry"); add("pants", "Black trousers", "black", status="retired")
    r = ask()
    assert r["outfits"] == [] and "nothing available to style" in r["message"] and r["diagnosis"]["code"] == "none_available"


def test_laundry_and_retired_pieces_never_appear_in_any_tier(acct):
    add("shirts", "White shirt", "white"); add("pants", "Black trousers", "black", status="laundry"); add("shoes", "Black shoes", "black", status="retired")
    for o in ask(count=5)["outfits"]:
        assert not any(i["status"] != "available" for i in o["items"])


def test_only_accessories_gets_inspiration(acct):
    add("bags", "Tote", "black")
    r = ask()
    assert r["outfits"] == [] and r["mode"] == "inspiration" and r["inspiration"]


def test_new_item_changes_the_suggestions(acct):
    add("shirts", "White shirt", "white"); add("pants", "Black trousers", "black")
    assert ask()["outfits"][0]["missing"] == ["shoes"]
    add("shoes", "White sneakers", "white")
    assert ask()["outfits"][0]["complete"]
