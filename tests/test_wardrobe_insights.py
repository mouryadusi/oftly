"""Gap analysis and duplicate detection: pure functions, no framework needed."""
from app import wardrobe_insights as w


def it(i, name, cat="shirts", slot="top", colour="white", **kw):
    return {"id": i, "name": name, "category": cat, "slot": slot, "primary_color": colour, "status": "available", "formality": 3, "pattern": "solid", "seasons": [], **kw}


def codes(items): return {g["code"] for g in w.gaps(items)}


def test_empty_wardrobe_has_no_gaps_to_report():
    assert w.gaps([]) == []


def test_blocking_gaps_name_what_is_missing():
    g = {x["code"]: x for x in w.gaps([it(1, "Shirt"), it(2, "Chinos", "pants", "bottom", "navy")])}
    assert g["no_shoes"]["severity"] == "blocking" and g["no_shoes"]["evidence"] == {"shoes": 0}
    g = {x["code"]: x for x in w.gaps([it(1, "Boots", "shoes", "shoes", "black")])}
    assert g["no_base"]["severity"] == "blocking" and "a top and a bottom" in g["no_base"]["message"]


def test_dress_plus_shoes_is_enough_and_retired_do_not_count():
    assert "no_base" not in codes([it(1, "Dress", "dresses", "dress", "red"), it(2, "Flats", "shoes", "shoes", "black")])
    assert "no_shoes" in codes([it(1, "Dress", "dresses", "dress", "red"), it(2, "Flats", "shoes", "shoes", "black", status="retired")])


def test_laundry_pieces_still_count_as_owned():
    items = [it(1, "Shirt", status="laundry"), it(2, "Chinos", "pants", "bottom", "navy"), it(3, "Boots", "shoes", "shoes", "black")]
    assert "no_shoes" not in codes(items) and "no_base" not in codes(items)


def test_few_combinations_reports_the_real_count():
    g = {x["code"]: x for x in w.gaps([it(1, "Shirt"), it(2, "Chinos", "pants", "bottom", "navy"), it(3, "Boots", "shoes", "shoes", "black")])}
    assert g["few_combinations"]["evidence"] == {"combinations": 1} and "Only 1 outfit combination " in g["few_combinations"]["message"]


def test_no_neutral_bottoms_and_shoes_and_single_colour_and_missing_colour():
    items = [it(1, "A", "pants", "bottom", "red"), it(2, "B", "pants", "bottom", "pink"), it(3, "C", "shoes", "shoes", "orange"), it(4, "D", "shoes", "shoes", "purple"), it(5, "T", colour="")]
    c = codes(items)
    assert {"no_neutral_bottom", "no_neutral_shoes", "missing_colour"} <= c
    six = [it(i, f"S{i}", colour="blue") for i in range(6)]
    assert "single_colour" in codes(six)


def test_formality_and_season_notes_need_evidence():
    assert "nothing_formal" in codes([it(1, "Tee")])
    assert "nothing_formal" not in codes([it(1, "Shirt", formality=4)])
    tagged = [it(i, f"X{i}", seasons=["spring"]) for i in range(5)]
    assert {"no_winter", "no_summer"} <= codes(tagged)
    assert "no_winter" not in codes([it(i, f"X{i}", seasons=["spring"]) for i in range(4)])       # under 5 tagged pieces: no claim


def test_a_full_balanced_wardrobe_reports_no_blocking_gap():
    items = [it(1, "S1"), it(2, "S2", colour="black"), it(3, "S3", colour="navy"), it(4, "P1", "pants", "bottom", "navy"), it(5, "P2", "pants", "bottom", "beige"),
             it(6, "Sh1", "shoes", "shoes", "brown"), it(7, "Sh2", "shoes", "shoes", "white")]
    assert not [g for g in w.gaps(items) if g["severity"] == "blocking"] and "few_combinations" not in codes(items)


def test_duplicates_by_link_name_and_brand():
    items = [it(1, "Linen Shirt", product_url="https://www.shop.example/p/linen?utm=1"), it(2, "Another", product_url="https://shop.example/p/linen/#x"),
             it(3, "Navy Tee", "tshirts", colour="navy"), it(4, "navy  tee!", "tshirts", colour="navy"),
             it(5, "Oxford Shirt", brand="Acme", colour="blue"), it(6, "Slim Oxford", brand="Acme", colour="blue"), it(7, "Totally Different", brand="Acme", colour="blue"),
             it(8, "Navy Tee", "tshirts", colour="navy", status="retired")]
    g = w.duplicates(items)
    by = {tuple(x["item_ids"]): x for x in g}
    assert by[(1, 2)]["strength"] == "strong" and "product link" in by[(1, 2)]["reason"]
    assert by[(3, 4)]["reason"] == "the same name, category and colour"            # retired #8 is ignored
    assert by[(5, 6)]["strength"] == "possible" and 7 not in {i for x in g for i in x["item_ids"]}
    assert by[(1, 2)]["names"] == ["Linen Shirt", "Another"]


def test_different_colours_or_categories_are_not_duplicates():
    assert w.duplicates([it(1, "Tee", "tshirts", colour="navy"), it(2, "Tee", "tshirts", colour="red"), it(3, "Tee", "shirts", colour="navy")]) == []
    assert w.duplicates([it(1, "Tee", product_url=""), it(2, "Tee 2", product_url="https://shop.example/")]) == []         # a bare domain is not a product link


def test_duplicates_of_an_import():
    items = [it(1, "Linen Shirt", product_url="https://shop.example/p/linen", colour="white"), it(2, "Wide Trousers", "pants", "bottom", "beige")]
    assert w.duplicates_of({"product_url": "https://www.shop.example/p/linen/"}, items)[0]["reason"] == "the same product link"
    assert w.duplicates_of({"name": "wide trousers", "category": "pants", "primary_color": "beige"}, items)[0]["id"] == 2
    assert w.duplicates_of({"name": "wide trousers", "category": "pants"}, items) == []
    assert w.duplicates_of({}, items) == []
