"""Occasion switching: every occasion the app offers has a profile, the profile changes WHICH garments may be used (not just a score nudge), and a wardrobe
that cannot serve the occasion is told so instead of silently showing the same looks. Pure engine tests on item dicts."""
from datetime import date

import pytest

from app import engine

CTX0 = {"recent_outfits": {}, "prefs": {}, "today": date(2026, 1, 1)}
ALL = ["casual", "college", "work", "office", "formal", "party", "wedding", "date", "travel", "gym", "traditional", "business meeting"]


def it(i, slot, cat, colour, formality=3, **kw):
    return {"id": i, "name": f"{cat}{i}", "slot": slot, "category": cat, "primary_color": colour, "formality": formality, "status": "available", "pattern": "solid",
            "occasions": [], "seasons": [], **kw}


def wardrobe():
    return [it(1, "top", "tshirts", "white", 1), it(2, "top", "shirts", "blue", 4), it(3, "top", "tshirts", "grey", 1),
            it(4, "bottom", "jeans_shorts", "navy", 2), it(5, "bottom", "pants", "charcoal", 4), it(6, "bottom", "pants", "beige", 3),
            it(7, "shoes", "sneakers", "white", 2), it(8, "shoes", "formal_shoes", "black", 5), it(9, "shoes", "sandals", "brown", 1),
            it(10, "outer", "jackets", "navy", 4), it(11, "dress", "dresses", "black", 4), it(12, "dress", "traditional", "maroon", 4)]


def cats(outs):
    return {i["category"] for o in outs for i in o["items"]}


def gen(items, occ, **kw):
    return engine.generate(items, {**CTX0, "occasion": occ}, count=4, seed=3, **kw)


def test_every_listed_occasion_has_a_profile_and_formality_in_step():
    for o in ALL:
        p = engine.occasion_profile(o)
        assert p and p["label"], o
        assert engine.OCC_FORMALITY[engine.occasion_key(o)] == p["formality"], o
    assert engine.occasion_key("Business_Meeting") == engine.occasion_key("business") == "business meeting"
    assert engine.occasion_profile("") is None and engine.occasion_profile("unknown") is None


@pytest.mark.parametrize("occ", ["work", "office", "formal", "business meeting", "wedding"])
def test_dressy_occasions_never_use_loud_casual_pieces_when_alternatives_exist(occ):
    outs, msg = gen(wardrobe(), occ)
    assert outs and not (cats(outs) & {"tshirts", "jeans_shorts", "sneakers", "sandals"}), (occ, cats(outs))
    assert "few pieces suited" not in msg


def test_casual_and_college_never_use_formal_shoes_or_heels():
    for occ in ("casual", "college"):
        outs, _ = gen(wardrobe(), occ)
        assert outs and not (cats(outs) & {"formal_shoes", "heels"})


def test_work_and_casual_give_different_outfits():
    w, _ = gen(wardrobe(), "work"); c, _ = gen(wardrobe(), "casual")
    assert {o["signature"] for o in w}.isdisjoint({o["signature"] for o in c})


def test_gym_uses_only_gym_suitable_pieces_and_explains_the_activewear_gap():
    outs, msg = gen(wardrobe(), "gym")
    assert outs and cats(outs) <= {"tshirts", "jeans_shorts", "sneakers", "pants"}      # pants stay allowed: joggers and track pants are filed as pants
    assert "no activewear category" in msg


def test_traditional_prefers_the_traditional_garment():
    outs, _ = gen(wardrobe(), "traditional")
    assert outs and all("traditional" in {i["category"] for i in o["items"]} or not (cats([o]) & {"sneakers", "tshirts", "jeans_shorts"}) for o in outs)
    assert not (cats(outs) & {"sneakers", "tshirts", "jeans_shorts"})


def test_wardrobe_without_suitable_pieces_is_told_so_and_still_gets_closest_options():
    casual_only = [i for i in wardrobe() if i["category"] in {"tshirts", "jeans_shorts", "sneakers"}]
    outs, msg = gen(casual_only, "work")
    assert outs and "few pieces suited to Work" in msg


def test_without_an_occasion_nothing_is_filtered():
    outs, _ = gen(wardrobe(), "")
    assert outs and len(cats(outs)) > 3


def test_anchor_is_honoured_even_when_the_occasion_would_avoid_it():
    outs, _ = gen(wardrobe(), "work", anchor=1)            # a T-shirt the person insists on
    assert outs and all(1 in o["item_ids"] for o in outs)


def test_occasion_changes_the_score_of_the_same_outfit():
    tee_look = [i for i in wardrobe() if i["id"] in (1, 4, 7)]
    suit_look = [i for i in wardrobe() if i["id"] in (2, 5, 8)]
    s = lambda items, occ: engine.score_outfit(items, {**CTX0, "occasion": occ})["score"]
    assert s(tee_look, "casual") > s(tee_look, "formal") and s(suit_look, "formal") > s(tee_look, "formal") and s(suit_look, "work") > s(tee_look, "work")


def test_app_occasion_chips_match_the_engine_profiles():
    import re
    from pathlib import Path
    src = (Path(__file__).resolve().parent.parent / "ios" / "OFTLY" / "Views" / "LooksView.swift").read_text()
    chips = re.search(r"let occasionOptions = \[(.*?)\]", src).group(1)
    names = [x for x in re.findall(r'"([^"]*)"', chips) if x]
    assert sorted(names) == sorted(ALL), names
    assert all(engine.occasion_profile(n) for n in names)
