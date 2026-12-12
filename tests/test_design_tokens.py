"""Colour system: the iOS Theme and the website must carry the same light-theme tokens, and text colours must meet WCAG AA on the surfaces they sit on."""
import re
from pathlib import Path
import pytest

ROOT = Path(__file__).resolve().parents[1]
THEME = (ROOT / "ios/OFTLY/Core/Theme.swift").read_text()
CSS = (ROOT / "frontend/atelier.css").read_text()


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


def resolved(name):
    """Light-theme token value from atelier.css, following var(--alias) chains."""
    light = CSS.split(':root[data-theme="dark"]')[0]
    seen = 0
    val = re.search(r"--%s:([^;}]+)" % re.escape(name), light).group(1).strip()
    while val.startswith("var("):
        val = re.search(r"--%s:([^;}]+)" % re.escape(val[6:-1]), light).group(1).strip(); seen += 1; assert seen < 6
    return int(val.lstrip("#"), 16)


def test_light_tokens_match_between_ios_and_web():
    """iOS Theme.swift follows the web Atelier palette (name pairs: iOS token, web token)."""
    for ios, web in [("paper", "bg"), ("paper2", "bg2"), ("panel", "panel"), ("ink", "ink"), ("mute", "mute"), ("line", "line"), ("sand", "sand"),
                     ("accent", "accent"), ("onAccent", "on-accent"), ("rose", "taupe-ink"), ("gold", "gold"), ("sage", "sage-ink"), ("danger", "danger"), ("ok", "ok")]:
        assert swift(ios)[0] == resolved(web), (ios, web, hex(swift(ios)[0]), hex(resolved(web)))


def test_dark_tokens_match_between_ios_and_web():
    dark = CSS.split(':root[data-theme="dark"]')[1].split("}")[0]
    for ios, web in [("paper", "bg"), ("paper2", "bg2"), ("panel", "panel"), ("ink", "ink"), ("mute", "mute"), ("line", "line"), ("sand", "sand"), ("accent", "accent"), ("onAccent", "on-accent"),
                     ("rose", "taupe-ink"), ("sage", "sage-ink"), ("danger", "danger"), ("ok", "ok")]:
        assert swift(ios)[1] == int(re.search(r"--%s:#([0-9A-Fa-f]{6})" % web, dark).group(1), 16), (ios, web)


def test_text_colours_meet_aa_on_their_surfaces():
    """Atelier web palette: every text token must reach 4.5:1 on ivory, white, beige and grey."""
    surfaces = [css(n) for n in ("ivory", "white", "beige", "grey")]
    for name in ("charcoal", "taupe-ink", "sage-ink"):
        for surface in surfaces:
            assert ratio(css(name), surface) >= 4.5, (name, hex(surface))
    m = re.search(r"--mute:#([0-9A-Fa-f]{6})", CSS)
    for surface in surfaces:
        assert ratio(int(m.group(1), 16), surface) >= 4.5, ("mute", hex(surface))


def test_dark_text_colours_meet_aa_on_the_dark_background():
    dark_bg = 0x1C1A17
    for name in ("ink", "mute", "accent", "rose", "gold", "sage", "danger", "ok"):
        assert ratio(swift(name)[1], dark_bg) >= 4.5, name


def test_logo_geometry_is_the_same_on_web_and_ios():
    svg = (ROOT / "frontend/brand/mark.svg").read_text()
    assert 'cx="32" cy="41" r="18.5"' in svg and "M32 22.5 v-11 a7 7 0 1 1 7 7" in svg
    for p in ("frontend/index.html", "frontend/opening.js"):
        assert 'r="18.5"' in (ROOT / p).read_text() and "M32 22.5 v-11 a7 7 0 1 1 7 7" in (ROOT / p).read_text()
    assert "(41 - 18.5)" in THEME and "22.5 * s" in THEME and "3.5 * s" in THEME


def test_primary_button_text_is_readable_on_its_fill():
    """The 'Choose Photos' / 'Take Photo' bug: light text on a light fill. The on-accent colour must contrast with the accent in both themes."""
    import re
    from pathlib import Path
    src = (Path(__file__).parent.parent / "ios/OFTLY/Core/Theme.swift").read_text()
    def pair(name):
        m = re.search(rf"static let {name} = Color\.dynamic\(light: 0x([0-9A-Fa-f]{{6}}), dark: 0x([0-9A-Fa-f]{{6}})", src)
        return m.group(1), m.group(2)
    def lum(h):
        c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
        c = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
        return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]
    for i, theme in enumerate(("light", "dark")):
        a, b = lum(pair("accent")[i]), lum(pair("onAccent")[i])
        ratio = (max(a, b) + .05) / (min(a, b) + .05)
        assert ratio >= 4.5, f"{theme}: accent vs on-accent is {ratio:.2f}:1"
