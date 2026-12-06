"""Colour system: the iOS Theme and the website must carry the same light-theme tokens, and text colours must meet WCAG AA on the surfaces they sit on."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
THEME = (ROOT / "ios/OFTLY/Core/Theme.swift").read_text()
CSS = (ROOT / "frontend/maison.css").read_text()


def lum(h):
    f = lambda c: c / 12.92 if c <= .03928 else ((c + .055) / 1.055) ** 2.4
    r, g, b = ((h >> s & 255) / 255 for s in (16, 8, 0))
    return .2126 * f(r) + .7152 * f(g) + .0722 * f(b)


def ratio(a, b):
    hi, lo = sorted((lum(a), lum(b)), reverse=True)
    return (hi + .05) / (lo + .05)


def swift(name):
    m = re.search(r"static let %s = Color\.dynamic\(light: 0x([0-9A-Fa-f]{6}), dark: 0x([0-9A-Fa-f]{6})" % name, THEME)
    assert m, name
    return int(m.group(1), 16), int(m.group(2), 16)


def css(name):
    m = re.search(r"--%s:#([0-9A-Fa-f]{6})" % name, CSS)
    assert m, name
    return int(m.group(1), 16)


def test_light_tokens_match_between_ios_and_web():
    for ios, web in [("ink", "ink"), ("mute", "mute"), ("rose", "rose"), ("gold", "gold"), ("sage", "sage"), ("accent", "accent")]:
        assert swift(ios)[0] == css(web), ios


def test_text_colours_meet_aa_on_their_surfaces():
    paper, panel, sand = css("bg"), css("panel"), css("sand")
    for name in ("ink", "mute", "accent", "rose", "gold"):
        for surface in (paper, panel, sand):
            assert ratio(css(name), surface) >= 4.5, (name, hex(surface))


def test_dark_text_colours_meet_aa_on_the_dark_background():
    dark_bg = 0x0E0F17
    for name in ("ink", "mute", "accent", "rose", "gold"):
        assert ratio(swift(name)[1], dark_bg) >= 4.5, name


def test_logo_geometry_is_the_same_on_web_and_ios():
    svg = (ROOT / "frontend/brand/mark.svg").read_text()
    assert 'cx="32" cy="41" r="18.5"' in svg and "M32 22.5 v-11 a7 7 0 1 1 7 7" in svg
    for p in ("frontend/index.html", "frontend/opening.js"):
        assert 'r="18.5"' in (ROOT / p).read_text() and "M32 22.5 v-11 a7 7 0 1 1 7 7" in (ROOT / p).read_text()
    assert "(41 - 18.5)" in THEME and "22.5 * s" in THEME and "3.5 * s" in THEME
