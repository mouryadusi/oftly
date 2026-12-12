"""Colour and style options for outfit generation (service layer behind GET /api/outfits/generate?colour=&style=).
Real per-account SQLite databases; no HTTP layer (so they run with --noconftest)."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from test_style_me_service import Account, fresh, full_wardrobe  # noqa: F401  (fresh is an autouse fixture)

from app import engine


def colours(r):
    return [{engine.norm(i["primary_color"]) for i in o["items"]} for o in r["outfits"]]


def test_colour_is_a_hard_requirement_on_every_outfit():
    with Account() as a:
        full_wardrobe(a)
        r = a.style(colour="Red", count=4)                 # case and spacing do not matter
    assert r["outfits"], r["message"]
    assert all("red" in cs for cs in colours(r))
    assert r["options"]["colour"] == {"value": "red", "required": True}


def test_colour_the_wardrobe_cannot_satisfy_returns_no_outfits_and_says_why():
    with Account() as a:
        full_wardrobe(a)
        r = a.style(colour="purple")
    assert r["outfits"] == [] and r["mode"] == "colour"
    assert "purple" in r["message"].lower() and r["inspiration"] == []      # no generic fallback pretending to answer


def test_no_colour_means_no_change():
    with Account() as a:
        full_wardrobe(a)
        plain, again = a.style(), a.style(colour="")
    assert [o["items"] for o in plain["outfits"]] == [o["items"] for o in again["outfits"]] and "options" not in plain


def test_style_with_no_tagged_pieces_is_reported_as_having_no_effect():
    with Account() as a:
        full_wardrobe(a)
        base, r = a.style(), a.style(style="minimal")
    assert r["options"]["style"] == {"value": "minimal", "pieces_tagged": 0, "effect": "none"}
    assert "minimal" in r["message"] and [o["items"] for o in r["outfits"]] == [o["items"] for o in base["outfits"]]


def test_style_favours_tagged_pieces_and_is_not_saved_to_the_profile():
    with Account() as a:
        a.add("White tee", "tshirts", primary_color="white")
        a.add("Boxy tee", "tshirts", primary_color="grey", style="streetwear")
        a.add("Navy chinos", "pants", primary_color="navy")
        a.add("Black loafers", "shoes", primary_color="black")
        r = a.style(style="streetwear", count=2)
        prefs = [x["value"] for x in a.c.execute("SELECT value FROM preferences WHERE key='preferred_styles'")]
    assert r["options"]["style"]["effect"] == "favoured" and r["options"]["style"]["pieces_tagged"] == 1
    assert r["outfits"][0]["items"] and any(i["name"] == "Boxy tee" for i in r["outfits"][0]["items"])
    assert prefs == []


def test_colour_and_anchor_together():
    with Account() as a:
        full_wardrobe(a)
        navy = a.c.execute("SELECT id FROM items WHERE name='Navy chinos'").fetchone()["id"]
        r = a.style(colour="red", anchor=navy, count=4)
    assert r["outfits"], r["message"]
    assert all("red" in cs and "navy" in cs for cs in colours(r))


def test_colour_only_uses_the_accounts_own_garments():
    with Account() as a:
        a.add("Red top", "tshirts", primary_color="red")
        a.add("Navy chinos", "pants", primary_color="navy")
        a.add("Black loafers", "shoes", primary_color="black")
    with Account() as b:
        full_wardrobe(b, "B ")
        r = b.style(colour="red", count=8)
    assert r["outfits"]
    names = {i["name"] for o in r["outfits"] for i in o["items"]}
    assert names and all(n.startswith("B ") for n in names)           # account A's red top never appears for account B


def test_ios_client_uses_the_same_parameter_names_and_style_list_as_the_server():
    import re
    from pathlib import Path
    swift = (Path(__file__).resolve().parents[1] / "ios/OFTLY/Views/LooksView.swift").read_text()
    assert 'q["colour"]' in swift and 'q["style"]' in swift
    web = (Path(__file__).resolve().parents[1] / "frontend/app.js").read_text()
    styles_web = re.search(r"const STYLES = \[(.*?)\]", web).group(1).replace('"', "").replace(" ", "").split(",")
    styles_ios = [x for x in re.search(r"let styleOptions = \[(.*?)\]", swift).group(1).replace('"', "").replace(" ", "").split(",") if x]
    assert styles_ios == styles_web
