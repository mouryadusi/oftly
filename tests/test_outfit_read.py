"""Whole-outfit read of one photograph: deterministic, honest about what is not visible, never invents brand/material."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import handler_harness  # noqa: E402
handler_harness.install()
from app import outfit_read  # noqa: E402


def c(cat, colour, conf=0.9, pattern="solid", **kw):
    return {"category": cat, "name": cat.title(), "primary_color": colour, "pattern": pattern, "confidence": conf, "uncertain": [], **kw}


def test_fewer_than_two_garments_gives_no_read():
    assert outfit_read.read([]) is None and outfit_read.read([c("shirts", "white")]) is None
    assert outfit_read.read([c("shirts", "white"), c("pants", "navy", rejected="too small")]) is None


def test_a_complete_neutral_outfit_is_scored_and_complete():
    r = outfit_read.read([c("shirts", "white"), c("pants", "navy"), c("formal_shoes", "brown"), c("belts", "brown")])
    assert r["complete"] and r["not_visible"] == [] and r["palette"]["kind"] == "neutral"
    assert r["score"] is not None and 0 <= r["score"] <= 100 and r["formality"]["label"] in ("smart casual", "dressy")


def test_shoes_not_in_the_photo_are_not_visible_not_missing_from_the_wardrobe():
    r = outfit_read.read([c("tshirts", "white"), c("jeans_shorts", "denim")])
    assert not r["complete"] and r["not_visible"] == ["shoes"]
    assert any("Not visible in the photo: shoes" in n for n in r["notes"]) and not any("missing" in n.lower() for n in r["notes"])


def test_layering_is_detected_only_with_an_outer_piece():
    flat = outfit_read.read([c("tshirts", "white"), c("pants", "black")])
    assert flat["layering"] == "single layer"
    lay = outfit_read.read([c("tshirts", "white"), c("jackets", "black"), c("pants", "black")])
    assert lay["layering"].startswith("layered: ") and "Jackets" in lay["layering"]


def test_a_mismatched_piece_is_called_out():
    r = outfit_read.read([c("formal_shoes", "black"), c("tshirts", "white"), c("jeans_shorts", "denim")])      # formality 5 against 2 and 2
    assert [m["piece"] for m in r["mismatches"]] == ["Formal_Shoes"] and "dressier" in r["mismatches"][0]["detail"]
    ok = outfit_read.read([c("tshirts", "white"), c("jeans_shorts", "denim"), c("sneakers", "white")])
    assert ok["mismatches"] == []


def test_uncertain_pieces_are_flagged_and_nothing_is_invented():
    r = outfit_read.read([c("shirts", "white", uncertain=["colour"]), c("pants", "navy")])
    assert any("Less certain" in n for n in r["notes"])
    flat = repr(r).lower()
    assert "brand" not in flat.replace("brand, material and anything not visible are not assessed", "") and "cotton" not in flat and "silk" not in flat


def test_a_lone_accessory_pair_is_not_scored_as_an_outfit():
    r = outfit_read.read([c("watches", "silver"), c("belts", "brown")])
    assert r["score"] is None and r["notes"]


def test_weather_and_occasion_are_estimates_with_a_stated_basis():
    cold = outfit_read.read([{"category": "coats", "name": "Wool coat", "primary_color": "black", "confidence": .9}, {"category": "pants", "name": "Trousers", "primary_color": "grey", "confidence": .9}, {"category": "boots", "name": "Boots", "primary_color": "black", "confidence": .9}])
    assert "cold" in cold["weather"]["label"] or "cool" in cold["weather"]["label"]
    assert "cannot be seen" in cold["weather"]["basis"] and "suggestion" in cold["occasion"]["basis"]
    hot = outfit_read.read([{"category": "tshirts", "name": "Tee", "primary_color": "white", "confidence": .9}, {"category": "sandals", "name": "Sandals", "primary_color": "tan", "confidence": .9}])
    assert "warm" in hot["weather"]["label"]
