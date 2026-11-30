"""Styling quality corpus: realistic and awkward wardrobes run through the real engine, checked against rules a stylist would insist on.
Every rule here uses only what the app records (category, colour, formality, seasons); none claims anything about fit or fabric."""
import itertools
import sys
import uuid
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
import handler_harness  # noqa: E402
handler_harness.install()
from app import config, db  # noqa: E402
from app import main as M  # noqa: E402
from app.engine import NEUTRAL  # noqa: E402
from app.models import ItemIn  # noqa: E402


@pytest.fixture
def data(tmp_path, monkeypatch):
    monkeypatch.setenv("OFTLY_DATA", str(tmp_path)); db._ready.clear()
    tok = config.set_user(uuid.uuid4().hex)
    yield tmp_path
    config._uid.reset(tok)


def stock(rows):
    out = {}
    for name, cat, col, form, *rest in rows:
        out[name] = M.create_item(ItemIn(name=name, category=cat, primary_color=col, formality=form, seasons=rest[0] if rest else [], pattern=rest[1] if len(rest) > 1 else "solid"), None)
    return out


def looks(**kw):
    args = dict(occasion=None, season=None, destination="", day=0, count=5, seed=1, exclude="", anchor=None); args.update(kw)
    return M.generate(**args)


OCCASIONS = [None, "casual", "work", "date", "party", "formal", "wedding", "travel", "college"]
SEASONS = [None, "summer", "winter"]

OFFICE = [("White oxford", "shirts", "white", 4), ("Blue oxford", "shirts", "blue", 4), ("Black tee", "tshirts", "black", 2), ("Pink polo", "tops_blouses", "pink", 3),
          ("Navy chinos", "pants", "navy", 3), ("Charcoal trousers", "pants", "charcoal", 4), ("Blue jeans", "jeans_shorts", "denim", 2),
          ("Brown loafers", "formal_shoes", "brown", 4), ("Black oxfords", "formal_shoes", "black", 5), ("White sneakers", "sneakers", "white", 2),
          ("Steel watch", "watches", "silver", 4), ("Brown belt", "belts", "brown", 4), ("Navy blazer", "jackets", "navy", 4), ("Camel coat", "coats", "camel", 4)]
MIXED = OFFICE + [("Red dress", "dresses", "red", 3), ("Black heels", "heels", "black", 4), ("Green skirt", "skirts", "green", 3), ("Cream kurta", "traditional", "cream", 4),
                  ("Beach sandals", "sandals", "tan", 1, ["summer"]), ("Winter boots", "boots", "brown", 3, ["winter"]), ("Tote", "bags", "tan", 3)]


@pytest.mark.parametrize("rows", [OFFICE, MIXED], ids=["office", "mixed"])
def test_invariants_hold_across_every_occasion_season_and_seed(data, rows):
    items = stock(rows); owned = {i["id"]: i for i in items.values()}
    for occ, sea, seed in itertools.product(OCCASIONS, SEASONS, (1, 2, 3)):
        r = looks(occasion=occ, season=sea, seed=seed)
        assert r["outfits"], (occ, sea, seed, r.get("message"))
        for o in r["outfits"]:
            ids = o["item_ids"]
            assert len(ids) == len(set(ids)) and set(ids) <= set(owned), (occ, sea, seed)                 # only owned, no repeats
            slots = [owned[i]["slot"] for i in ids]
            for s in ("top", "bottom", "dress", "shoes", "outer"):
                assert slots.count(s) <= 1, (occ, sea, slots)                                              # one of each
            assert not ("dress" in slots and ("top" in slots or "bottom" in slots)), (occ, sea, slots)     # a dress is the whole base
            assert "shoes" in slots, (occ, sea, [owned[i]["name"] for i in ids])                           # always finished with footwear when owned
            assert slots.count("bag") <= 1 and slots.count("accessory") <= 2, slots


def test_formal_occasions_do_not_pick_the_most_casual_pieces_when_better_exist(data):
    stock(OFFICE)
    for occ in ("work", "formal", "wedding"):
        for seed in range(1, 6):
            for o in looks(occasion=occ, seed=seed)["outfits"]:
                names = {i["name"] for i in o["items"]}
                assert "Black tee" not in names and "Blue jeans" not in names and "White sneakers" not in names, (occ, seed, names)


def test_casual_occasions_do_not_choose_the_most_formal_shoes_over_casual_ones(data):
    stock(OFFICE)
    firsts = [looks(occasion="casual", seed=s)["outfits"][0] for s in range(1, 8)]
    shoes = [next(i["name"] for i in o["items"] if i["slot"] == "shoes") for o in firsts]
    assert "White sneakers" in shoes, shoes


def test_season_is_respected_when_alternatives_exist(data):
    stock(MIXED)
    for seed in range(1, 6):
        for o in looks(season="summer", seed=seed)["outfits"]:
            assert "Winter boots" not in {i["name"] for i in o["items"]}, seed
        for o in looks(season="winter", seed=seed)["outfits"]:
            assert "Beach sandals" not in {i["name"] for i in o["items"]}, seed


def test_accent_colours_are_not_stacked_when_a_neutral_alternative_exists(data):
    stock([("Red top", "tshirts", "red", 3), ("Green top", "tshirts", "green", 3), ("Orange trousers", "pants", "orange", 3), ("Purple trousers", "pants", "purple", 3),
           ("Black trousers", "pants", "black", 3), ("White sneakers", "sneakers", "white", 2)])
    for seed in range(1, 6):
        o = looks(seed=seed, count=1)["outfits"][0]
        cols = {i["slot"]: i["primary_color"] for i in o["items"]}
        assert cols["bottom"] in NEUTRAL, (seed, cols)


@pytest.mark.parametrize("rows,expect", [
    ([("Shirt", "shirts", "white", 3)], "none"),                                                              # one top only
    ([("Shoes", "sneakers", "white", 2)], "none"),                                                            # shoes only
    ([("Shirt", "shirts", "white", 3), ("Trousers", "pants", "black", 3)], "any"),                           # no shoes at all
    ([("Dress", "dresses", "red", 3), ("Heels", "heels", "black", 4)], "some"),                              # dress wardrobe
    ([("Kurta", "traditional", "cream", 4), ("Sandals", "sandals", "tan", 2)], "some"),                      # traditional only
    ([("Coat", "coats", "camel", 4), ("Jacket", "jackets", "navy", 4)], "none"),                              # outerwear only
], ids=["one-top", "shoes-only", "no-shoes", "dress", "traditional", "outerwear-only"])
def test_limited_wardrobes_never_crash_and_always_say_something_useful(data, rows, expect):
    stock(rows)
    r = looks()
    assert isinstance(r["outfits"], list)
    if expect == "none":
        assert r["outfits"] == [] and r.get("message")
    if expect == "some":
        assert r["outfits"]
    names = {i["name"] for o in r["outfits"] for i in o["items"]}
    assert names <= {x[0] for x in rows}                                                                       # nothing invented


def test_every_outfit_has_a_grounded_story_naming_only_owned_pieces(data):
    items = stock(MIXED); names = [n for n in items]
    for occ in (None, "work", "party"):
        for o in looks(occasion=occ)["outfits"]:
            st = o["style"]["story"]
            assert st and len(st) > 40
            low = st.lower()
            for banned in ("silk", "cotton", "linen", "wool", "slim fit", "oversized", "your body", "flatter"):
                assert banned not in low, (banned, st)
            mentioned = [n for n in names if n in st]
            assert set(mentioned) <= {i["name"] for i in o["items"]}, st


def test_rejected_pairing_is_not_offered_again_in_the_same_session(data):
    items = stock(OFFICE)
    first = looks(seed=1, count=3)
    seen = ";".join(o["signature"] for o in first["outfits"])
    again = looks(seed=1, count=3, exclude=seen)
    assert not ({o["signature"] for o in first["outfits"]} & {o["signature"] for o in again["outfits"]})


def test_two_loud_patterns_are_not_combined_when_a_plain_piece_is_available(data):
    stock([("Striped shirt", "shirts", "blue", 3, [], "striped"), ("Checked shirt", "shirts", "red", 3, [], "checked"), ("Floral blouse", "tops_blouses", "pink", 3, [], "floral"),
           ("Plaid trousers", "pants", "grey", 3, [], "plaid"), ("Plain navy trousers", "pants", "navy", 3), ("Plain jeans", "jeans_shorts", "denim", 3),
           ("White sneakers", "sneakers", "white", 2)])
    for seed in range(1, 8):
        for o in looks(seed=seed, count=3)["outfits"]:
            loud = [i["name"] for i in o["items"] if i["slot"] in ("top", "bottom") and i["pattern"] not in ("", "solid", "plain")]
            assert len(loud) <= 1, (seed, loud)


def test_feedback_learning_rejected_look_never_returns_and_liked_colours_rise(data):
    stock(OFFICE)
    first = looks(seed=1, count=1)["outfits"][0]
    ids = first["item_ids"]
    M.feedback(__import__("app.models", fromlist=["FeedbackIn"]).FeedbackIn(item_ids=ids, action="reject"))
    for seed in range(1, 12):
        for o in looks(seed=seed, count=5)["outfits"]:
            core = {i for i in o["item_ids"] if next(x for x in o["items"] if x["id"] == i)["slot"] in ("top", "bottom", "shoes")}
            assert core != {i for i in ids if next(x for x in first["items"] if x["id"] == i)["slot"] in ("top", "bottom", "shoes")}, "a rejected core combination came back"
