"""Colour naming (colour.py): synthetic images only. This proves the algorithm's logic (garment region, shadows, uncertainty). It does NOT measure accuracy on real photographs."""
import random

import pytest
from PIL import Image, ImageDraw

from app import colour


def solid(rgb, size=(80, 80)):
    return Image.new("RGB", size, rgb)


@pytest.mark.parametrize("name", sorted(colour.PALETTE))
def test_each_reference_colour_names_itself(name):
    assert colour.analyse(solid(colour.PALETTE[name]))["name"] == name


def person_photo(wall, garment, shade=None):
    """A garment on a plain wall with a skin-coloured head, like a worn-outfit photo."""
    im = Image.new("RGB", (200, 300), wall); d = ImageDraw.Draw(im)
    d.rectangle((50, 40, 150, 260), fill=garment)
    if shade:
        d.rectangle((60, 60, 90, 240), fill=shade)
    d.ellipse((85, 5, 115, 38), fill=(224, 172, 140))
    return im


def test_blue_blazer_on_a_khaki_wall_is_not_called_khaki():
    """The reported failure: a blue blazer was classified as khaki (the backdrop)."""
    r = colour.analyse(person_photo((176, 166, 116), (27, 36, 82), (18, 26, 60)))
    assert r["name"] == "navy" and not r["uncertain"] and r["method"] == "background removed"


@pytest.mark.parametrize("wall", [(245, 245, 242), (222, 205, 175), (60, 60, 60), (150, 190, 230)])
def test_the_backdrop_colour_never_wins(wall):
    assert colour.analyse(person_photo(wall, (110, 28, 48)))["name"] == "burgundy"


def test_shadows_and_highlights_do_not_change_the_name():
    rnd = random.Random(7)
    im = Image.new("RGB", (80, 80))
    base = colour.PALETTE["blue"]
    im.putdata([tuple(max(0, min(255, int(c * f))) for c in base) for f in (rnd.uniform(0.75, 1.15) for _ in range(6400))])
    assert colour.analyse(im)["name"] == "blue"


def test_cutout_alpha_is_the_garment_mask():
    im = Image.new("RGBA", (100, 100), (255, 255, 255, 0))
    ImageDraw.Draw(im).rectangle((20, 20, 80, 80), fill=(27, 36, 82, 255))        # navy garment, transparent surroundings
    r = colour.analyse(im)
    assert r["name"] == "navy" and r["method"] == "cut-out mask" and not r["uncertain"]


def test_white_shirt_on_a_white_wall_asks_instead_of_guessing():
    r = colour.analyse(person_photo((245, 245, 242), (245, 245, 242)))
    assert r["uncertain"] and r["reason"]


def test_two_similar_blues_report_both_and_ask():
    im = Image.new("RGB", (80, 80)); d = ImageDraw.Draw(im)
    d.rectangle((0, 0, 79, 40), fill=colour.PALETTE["navy"]); d.rectangle((0, 41, 79, 79), fill=colour.PALETTE["blue"])
    r = colour.analyse(im)
    assert r["uncertain"] and {r["name"], r["alternatives"][0]["name"]} == {"navy", "blue"}


def test_mixed_colours_are_uncertain_and_list_alternatives():
    im = Image.new("RGB", (90, 90)); d = ImageDraw.Draw(im)
    for i, c in enumerate(("red", "green", "yellow")):
        d.rectangle((i * 30, 0, i * 30 + 29, 89), fill=colour.PALETTE[c])
    r = colour.analyse(im)
    assert r["uncertain"] and len(r["alternatives"]) >= 1


def test_empty_cutout_is_not_a_confident_answer():
    r = colour.analyse(Image.new("RGBA", (50, 50), (0, 0, 0, 0)))
    assert r["uncertain"]


def test_neutral_shades_are_told_apart_by_lightness():
    names = [colour.analyse(solid(c))["name"] for c in ((20, 20, 20), (62, 64, 68), (130, 130, 130), (240, 240, 240))]
    assert names == ["black", "charcoal", "grey", "white"]


def test_blue_family_is_told_apart():
    assert [colour.analyse(solid(c))["name"] for c in ((27, 36, 82), (45, 90, 185), (150, 190, 230), (30, 128, 128))] == ["navy", "blue", "light blue", "teal"]


def test_dominant_color_keeps_its_old_contract():
    from app import images
    assert images.dominant_color(solid((110, 28, 48))) == "burgundy"
