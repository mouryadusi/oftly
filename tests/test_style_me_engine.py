"""Style Me regression tests for the pure recommendation engine (no web framework needed).

These cover the engine-level cases: empty / one garment / incomplete attributes / normal wardrobe / occasions /
preferences / weather available and unavailable / nothing matches / replacing a single garment / diagnosis messages.
API-level cases (save, reject, per-user isolation) live in test_api.py and test_auth.py and need the web stack.
"""
from datetime import date

import pytest

from app import engine

_n = 0


def piece(slot, color="", **kw):
    global _n
    _n += 1
    base = {"id": _n, "name": f"{color or 'plain'} {slot} {_n}", "slot": slot, "category": slot, "category_label": slot.title(),
            "primary_color": color, "secondary_colors": [], "pattern": "solid", "formality": 3, "status": "available",
            "occasions": [], "seasons": [], "style": "", "favorite": False, "last_worn": None, "wear_count": 0}
    base.update(kw)
    return base


CTX = {"recent_outfits": {}, "prefs": {}, "today": date(2026, 11, 1), "rejected": set(), "affinity": {}}


def wardrobe():
    return ([piece("top", c) for c in ("white", "black", "red")] + [piece("bottom", c) for c in ("navy", "beige", "denim")] +
            [piece("shoes", c) for c in ("black", "brown")] + [piece("bag", "tan"), piece("accessory", "gold", category="watches")])


# ---- empty and incomplete wardrobes always explain themselves ----
def test_empty_wardrobe_is_diagnosed_not_blank():
    outs, msg = engine.generate([], CTX)
    d = engine.diagnose([])
    assert outs == [] and msg and d["code"] == "empty_wardrobe" and d["next_steps"]


def test_one_garment_explains_what_is_missing():
    items = [piece("top", "white")]
    outs, msg = engine.generate(items, CTX)
    d = engine.diagnose(items)
    assert outs == [] and "shoes" in msg
    assert d["code"] == "missing_pieces" and "shoes" in d["missing"]
    assert any("bottom" in s for s in d["next_steps"])


def test_bottom_without_top_gets_specific_advice():
    d = engine.diagnose([piece("bottom", "navy"), piece("shoes", "black")])
    assert d["code"] == "missing_pieces" and d["missing"] == ["a top and a bottom, or a dress"]
    assert any("no top" in s for s in d["next_steps"])


def test_everything_in_laundry_is_not_reported_as_missing_garments():
    items = [piece("top", "white", status="laundry"), piece("bottom", "navy", status="laundry"), piece("shoes", "black", status="retired")]
    outs, msg = engine.generate(items, CTX)
    d = engine.diagnose(items)
    assert outs == [] and d["code"] == "none_available" and "laundry" in msg and d["unavailable"] == 3
    assert not msg.startswith("Add shoes")           # regression: used to claim the wardrobe lacked shoes


def test_missing_shoes_mentions_laundry_pieces_honestly():
    items = [piece("top", "white"), piece("bottom", "navy"), piece("shoes", "black", status="laundry")]
    d = engine.diagnose(items)
    assert d["code"] == "missing_pieces" and d["missing"] == ["shoes"] and "laundry" in d["message"]


def test_complete_wardrobe_diagnoses_ok():
    assert engine.diagnose(wardrobe())["code"] == "ok"


# ---- incomplete attributes never crash and never invent data ----
def test_garments_without_colour_formality_or_tags_still_produce_an_outfit():
    items = [piece("top", formality=None, seasons=None, occasions=None), piece("bottom", formality=None, seasons=None, occasions=None),
             piece("shoes", formality=None, seasons=None, occasions=None)]
    outs, _ = engine.generate(items, CTX, 3, seed=1)
    assert len(outs) == 1
    text = " ".join(outs[0]["style"]["practical"]) + outs[0]["style"]["colour_story"]
    assert "fabric" not in text.lower().replace("no fabric data", "") or "can't" in text.lower() or "isn't" in text.lower()
    assert outs[0]["style"]["not_assessed"]                      # states what OFTLY does not know


# ---- a normal wardrobe ----
def test_normal_wardrobe_returns_distinct_complete_outfits_from_owned_items():
    items = wardrobe()
    owned = {i["id"] for i in items}
    outs, msg = engine.generate(items, CTX, 4, seed=3)
    assert len(outs) == 4 and msg == ""
    sigs = {o["signature"] for o in outs}
    assert len(sigs) == 4
    for o in outs:
        assert set(o["item_ids"]) <= owned                       # only garments the user owns
        slots = {i["slot"] for i in o["items"]}
        assert "shoes" in slots and ("dress" in slots or {"top", "bottom"} <= slots)
        assert 0 <= o["score"] <= 100 and o["breakdown"] and o["style"]["pieces"] and o["reason"]


def test_laundry_and_retired_items_are_never_suggested():
    items = wardrobe()
    blocked = {items[0]["id"], items[3]["id"]}
    items[0]["status"], items[3]["status"] = "laundry", "retired"
    for seed in range(5):
        outs, _ = engine.generate(items, CTX, 4, seed=seed)
        assert outs and all(not (set(o["item_ids"]) & blocked) for o in outs)


# ---- occasion, preferences, weather ----
def test_occasion_changes_the_score():
    items = [piece("top", "white", occasions=["work"], formality=4), piece("bottom", "navy", occasions=["work"], formality=4),
             piece("shoes", "black", occasions=["work"], formality=4)]
    work = engine.generate(items, {**CTX, "occasion": "work"}, 1, seed=1)[0][0]
    party = engine.generate(items, {**CTX, "occasion": "party"}, 1, seed=1)[0][0]
    assert work["score"] > party["score"]
    assert "work" in work["style"]["title"].lower()


def test_preferences_steer_and_are_explained():
    items = wardrobe()
    ctx = {**CTX, "prefs": {"favorite_colors": ["red"], "disliked_colors": ["black"], "preferred_styles": []}}
    base, _ = engine.generate(items, CTX, 4, seed=3)
    outs, _ = engine.generate(items, ctx, 4, seed=3)
    assert "preference" not in base[0]["breakdown"] and all("preference" in o["breakdown"] for o in outs)   # only scored when set
    # Colour harmony (weight 40) can outweigh one favourite piece (weight 10), so a favourite colour is not guaranteed rank 1,
    # but it must be surfaced, scored, and explained.
    red = next(o for o in outs if any(i["primary_color"] == "red" for i in o["items"]))
    assert red["breakdown"]["preference"] > 0
    assert any("red" in line.lower() for line in red["style"]["why_for_you"])
    # An avoided colour is a transparent, separately reported penalty.
    blk = [o for o in outs if any(i["primary_color"] == "black" for i in o["items"])]
    assert blk and all(o["adjustments"].get("avoided_colour", 0) < 0 for o in blk)
    assert all(any("avoid" in line.lower() for line in o["style"]["why_for_you"]) for o in blk)


def test_weather_available_scores_climate_and_reports_it():
    cold = piece("top", "grey", seasons=["winter"]), piece("bottom", "navy", seasons=["winter"]), piece("shoes", "black", seasons=["winter"])
    hot = piece("top", "grey", seasons=["summer"]), piece("bottom", "navy", seasons=["summer"]), piece("shoes", "black", seasons=["summer"])
    wx = {"temp_c": 3.0, "band": "winter", "city": "Oslo", "day": 0, "rain_chance": 70}
    ctx = {**CTX, "weather": wx, "climate": "winter"}
    assert engine.score_outfit(list(cold), ctx)["breakdown"]["season"] == 100
    assert engine.score_outfit(list(hot), ctx)["breakdown"]["season"] == 0
    practical = " ".join(engine.build(list(cold), ctx, describe=True)["style"]["practical"])
    assert "Oslo" in practical and "3°C" in practical and "can't tell how warm" in practical   # honest about missing warmth data


def test_weather_unavailable_still_generates_and_says_so():
    outs, _ = engine.generate(wardrobe(), {**CTX, "weather": None, "climate": None}, 3, seed=2)
    assert len(outs) == 3
    assert "season" not in outs[0]["breakdown"]
    assert "No weather was used" in " ".join(outs[0]["style"]["practical"])


# ---- nothing left to suggest ----
def test_no_matching_outfit_when_every_combination_is_excluded_or_rejected():
    items = [piece("top", "white"), piece("bottom", "navy"), piece("shoes", "black")]
    sig = engine.signature([i["id"] for i in items])
    outs, msg = engine.generate(items, CTX, 3, seed=1, exclude={sig})
    assert outs == [] and "seen every combination" in msg
    outs, msg = engine.generate(items, {**CTX, "rejected": {sig}}, 3, seed=1)
    assert outs == [] and msg


# ---- replacing one garment ----
def test_replace_single_garment_keeps_the_rest_and_ranks_same_slot_only():
    items = wardrobe()
    outs, _ = engine.generate(items, CTX, 1, seed=3)
    cur = outs[0]
    replace = next(i for i in cur["items"] if i["slot"] == "shoes")
    alts = engine.alternatives(items, set(cur["item_ids"]), replace["id"], CTX)
    assert alts and all(a["item"]["slot"] == "shoes" and a["item"]["id"] != replace["id"] for a in alts)
    kept = set(cur["item_ids"]) - {replace["id"]}
    assert all(kept <= set(a["item_ids"]) for a in alts)
    assert [a["score"] for a in alts] == sorted((a["score"] for a in alts), reverse=True)
    with pytest.raises(KeyError):
        engine.alternatives(items, set(cur["item_ids"]), 10 ** 6, CTX)


# ---- wardrobes are independent (pure-function level; API-level isolation is in test_auth.py) ----
def test_generation_only_uses_the_items_it_is_given():
    a, b = wardrobe(), wardrobe()
    ids_a = {i["id"] for i in a}
    outs_b, _ = engine.generate(b, CTX, 4, seed=1)
    assert all(not (set(o["item_ids"]) & ids_a) for o in outs_b)
