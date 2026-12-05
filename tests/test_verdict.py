"""Stylist verdicts: 'wear it as it is' only when nothing in the wardrobe clearly improves the outfit; otherwise the one change that helps most,
named from the person's OWN garments. Pure engine tests on item dicts; no network."""
from datetime import date

from app import engine, verdict

CTX = {"recent_outfits": {}, "prefs": {}, "today": date(2026, 1, 1)}


def it(i, slot, cat, colour, formality=3, **kw):
    return {"id": i, "name": f"{colour} {cat}", "slot": slot, "category": cat, "primary_color": colour, "formality": formality, "status": "available",
            "pattern": "solid", "occasions": [], "seasons": [], **kw}


def test_incomplete_outfit_says_what_is_missing_and_offers_no_wear_button():
    v = verdict.for_outfit({"items": [it(1, "top", "shirts", "white", 4), it(2, "bottom", "pants", "navy", 4)]}, [], CTX)
    assert v["key"] == "incomplete" and "shoes" in v["title"]
    assert [a["kind"] for a in v["actions"]] == ["keep"]


def test_best_available_combination_is_worn_as_it_is():
    items = [it(1, "top", "shirts", "white", 4), it(2, "bottom", "pants", "navy", 4), it(3, "shoes", "formal_shoes", "black", 5)]
    v = verdict.for_outfit({"items": items}, items, {**CTX, "occasion": "work"})
    assert v["key"] == "wear_as_is" and v["suggest"] is None
    assert v["actions"][0] == {"kind": "wear", "label": "Wear as it is"}


def test_clearly_better_shoes_in_the_wardrobe_are_suggested_by_name():
    top, bot = it(1, "top", "shirts", "white", 4), it(2, "bottom", "pants", "navy", 4)
    flipflops, oxfords = it(3, "shoes", "sandals", "brown", 1), it(4, "shoes", "formal_shoes", "black", 5)
    v = verdict.for_outfit({"items": [top, bot, flipflops]}, [top, bot, flipflops, oxfords], {**CTX, "occasion": "business meeting"})
    assert v["key"] == "change_shoes" and v["slot"] == "shoes"
    assert v["suggest"]["id"] == 4 and v["suggest"]["gain"] >= verdict.CHANGE_MARGIN
    assert any(a["kind"] == "change" and a["slot"] == "shoes" for a in v["actions"])


def test_suggestions_only_come_from_available_owned_garments():
    top, bot = it(1, "top", "shirts", "white", 4), it(2, "bottom", "pants", "navy", 4)
    sandals = it(3, "shoes", "sandals", "brown", 1)
    resting = it(4, "shoes", "formal_shoes", "black", 5, status="laundry")
    v = verdict.for_outfit({"items": [top, bot, sandals]}, [top, bot, sandals, resting], {**CTX, "occasion": "business meeting"})
    assert not v["suggest"] or v["suggest"]["id"] != 4


def test_generated_looks_all_carry_a_verdict_and_it_never_breaks_the_list():
    items = [it(1, "top", "shirts", "white", 4), it(2, "bottom", "pants", "navy", 4), it(3, "shoes", "formal_shoes", "black", 5), it(4, "shoes", "sneakers", "white", 2)]
    outs, _ = engine.generate(items, CTX, count=3, seed=1)
    verdict.attach(outs, items, CTX)
    assert outs and all(o["verdict"] and o["verdict"]["key"] and o["verdict"]["actions"] for o in outs)
    broken = [{"items": [{"slot": "top"}]}]                       # malformed input is swallowed, not raised
    verdict.attach(broken, items, CTX)
    assert "verdict" in broken[0]


def test_empty_outfit_has_no_verdict():
    assert verdict.for_outfit({"items": []}, [], CTX) is None
