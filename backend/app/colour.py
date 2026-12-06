"""Garment colour naming from pixels (Pillow only, no model, no network).

What it does, and what it deliberately does not do:
* It names the colour of the GARMENT REGION, not of the whole photo. With a cut-out mask (alpha) only masked pixels count. Without one it estimates the
  background from the image border and ignores pixels that match it, then weights the centre of the frame more than the edges.
* Pixels are compared in CIELAB (perceptual), not RGB. Dark and light pixels of the same hue (folds, shadows, highlights) vote for the same name:
  chromatic pixels weigh lightness less, near-grey pixels are split by lightness only.
* Every answer carries `confidence`, the runner-up names, and `uncertain`. When the garment region is small, split between two names (navy or blue?),
  or indistinguishable from the background, `uncertain` is True and the app must ask the person instead of stating a colour as fact.
* It cannot see through lighting: a strong colour cast, heavy filters or a white garment on a white wall can still fool it, which is exactly when it says uncertain.
The result is a SUGGESTION. Accuracy on real photographs has not been measured (see docs/COLOUR_RECOGNITION.md and scripts/eval_colour.py)."""
from __future__ import annotations

import math

# sRGB reference colours for common garment colours. Names match the web app's list and the styling engine's colour tables.
PALETTE = {
    "black": (25, 25, 28), "charcoal": (62, 64, 68), "grey": (128, 128, 130), "white": (245, 245, 242),
    "cream": (243, 234, 205), "beige": (220, 203, 172), "camel": (193, 154, 104), "brown": (105, 72, 46), "khaki": (176, 166, 116),
    "olive": (108, 112, 52), "green": (50, 140, 70), "teal": (30, 128, 128),
    "navy": (27, 36, 82), "blue": (45, 90, 185), "light blue": (150, 190, 230), "denim": (72, 100, 140),
    "purple": (115, 62, 155), "burgundy": (110, 28, 48), "red": (196, 40, 44), "pink": (233, 150, 178),
    "orange": (232, 128, 42), "yellow": (238, 208, 60), "mustard": (205, 160, 40),
}
# Extra reference points for saturated versions of a name (royal/primary blue, pure red ...): one reference per name cannot cover its whole range.
VIVID = {"blue": [(0, 0, 255), (0, 71, 171), (30, 60, 220)], "red": [(255, 0, 0), (220, 20, 60)], "green": [(0, 255, 0), (0, 128, 0), (34, 177, 76)],
         "yellow": [(255, 255, 0), (255, 225, 53)], "orange": [(255, 165, 0), (255, 100, 0)], "pink": [(255, 105, 180), (255, 20, 147)],
         "purple": [(160, 32, 240), (128, 0, 128)], "teal": [(0, 128, 128), (0, 160, 160)], "light blue": [(135, 206, 235), (173, 216, 230)]}
NEUTRAL_NAMES = ("black", "charcoal", "grey", "white")
CHROMA_NEUTRAL = 9.0          # below this Lab chroma a pixel is treated as grey-scale
L_WEIGHT = 0.6                # lightness counts less than hue/chroma for coloured pixels (shadows and highlights)
BG_DELTA = 14.0               # a pixel this close (Lab) to the estimated background is background
MIN_FG_SHARE = 0.06           # garment region smaller than this share of the picture: say uncertain
SIDE = 72


def _lin(c: float) -> float:
    c /= 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def rgb_to_lab(rgb):
    r, g, b = (_lin(v) for v in rgb)
    x = (0.4124564 * r + 0.3575761 * g + 0.1804375 * b) / 0.95047
    y = 0.2126729 * r + 0.7151522 * g + 0.0721750 * b
    z = (0.0193339 * r + 0.1191920 * g + 0.9503041 * b) / 1.08883
    f = lambda t: t ** (1 / 3) if t > 0.008856 else 7.787 * t + 16 / 116
    fx, fy, fz = f(x), f(y), f(z)
    return 116 * fy - 16, 500 * (fx - fy), 200 * (fy - fz)


_REFS = {n: [rgb_to_lab(v)] + [rgb_to_lab(x) for x in VIVID.get(n, [])] for n, v in PALETTE.items()}
_LAB = {n: refs[0] for n, refs in _REFS.items()}
_CHROMATIC = [n for n in PALETTE if n not in NEUTRAL_NAMES]


def _de(a, b, wl=1.0):
    return math.sqrt((wl * (a[0] - b[0])) ** 2 + (a[1] - b[1]) ** 2 + (a[2] - b[2]) ** 2)


def name_of_lab(lab) -> str:
    """Nearest palette name for one Lab colour (the rule used for every pixel)."""
    chroma = math.hypot(lab[1], lab[2])
    if chroma < CHROMA_NEUTRAL:
        return min(NEUTRAL_NAMES, key=lambda n: abs(lab[0] - _LAB[n][0]))
    return min(_CHROMATIC, key=lambda n: min(_de(lab, ref, L_WEIGHT) for ref in _REFS[n]))


def name_of_rgb(rgb) -> str:
    return name_of_lab(rgb_to_lab(rgb))


def _border_background(px, w, h):
    """(median Lab of the border ring, how uniform the ring is) or (None, 0)."""
    ring = [px[y * w + x] for y in range(h) for x in range(w) if x < 3 or y < 3 or x >= w - 3 or y >= h - 3]
    if len(ring) < 20:
        return None, 0.0
    labs = [rgb_to_lab(p) for p in ring]
    med = tuple(sorted(c[i] for c in labs)[len(labs) // 2] for i in range(3))
    close = sum(1 for c in labs if _de(c, med) < BG_DELTA * 1.2) / len(labs)
    return med, close


def analyse(img, mask=None) -> dict:
    """img: PIL image (any mode). mask: optional PIL 'L' image, same size, >=128 = garment (e.g. the alpha of a cut-out).
    -> {"name", "confidence" 0..1, "share" of the garment region, "alternatives": [{"name","share"}], "uncertain": bool, "reason", "method"}"""
    from PIL import Image
    if mask is None and img.mode in ("RGBA", "LA"):
        mask = img.getchannel("A")
    rgb = img.convert("RGB")
    rgb.thumbnail((SIDE, SIDE))
    w, h = rgb.size
    raw = rgb.tobytes()
    px = [(raw[i], raw[i + 1], raw[i + 2]) for i in range(0, len(raw), 3)]
    keep = [True] * (w * h)
    method = "whole image"
    if mask is not None:
        m = mask.copy(); m.thumbnail((SIDE, SIDE)); m = m.resize((w, h))
        keep = [v >= 128 for v in m.tobytes()]
        method = "cut-out mask"
    else:
        bg, uniform = _border_background(px, w, h)
        if bg is not None and uniform >= 0.7:                    # a plain backdrop: remove it
            keep = [_de(rgb_to_lab(p), bg) >= BG_DELTA for p in px]
            method = "background removed"
    total = w * h
    fg_share = sum(keep) / total if total else 0.0
    if fg_share < MIN_FG_SHARE:
        # nothing left (a garment the same colour as its backdrop, or an empty cut-out): fall back to everything, but never claim confidence
        keep = [True] * total; method = "whole image (garment not separable)"; weak = True
    else:
        weak = False
    votes: dict[str, float] = {}
    cx, cy = (w - 1) / 2, (h - 1) / 2
    for i, p in enumerate(px):
        if not keep[i]:
            continue
        x, y = i % w, i // w
        r = min(1.0, math.hypot((x - cx) / max(cx, 1), (y - cy) / max(cy, 1)) / 1.2)
        wt = 0.35 + 0.65 * (1 - r)                                   # centre of the frame counts more than the edges
        n = name_of_rgb(p)
        votes[n] = votes.get(n, 0.0) + wt
    tot = sum(votes.values())
    if tot <= 0:
        return {"name": "", "confidence": 0.0, "share": 0.0, "alternatives": [], "uncertain": True, "reason": "no usable pixels", "method": method}
    order = sorted(votes, key=lambda k: -votes[k])
    shares = [(k, votes[k] / tot) for k in order]
    top, s1 = shares[0]
    s2 = shares[1][1] if len(shares) > 1 else 0.0
    margin = (s1 - s2) / s1 if s1 else 0.0
    confidence = round(s1 * (0.5 + 0.5 * margin), 3)
    reasons = []
    if weak:
        reasons.append("the garment could not be separated from the background")
    if fg_share < 0.15 and not weak:
        reasons.append("only a small part of the photo looks like the garment")
    if s1 < 0.45:
        reasons.append("several different colours are present")
    if (s1 - s2) < 0.12 and len(shares) > 1:
        reasons.append(f"it could be {top} or {shares[1][0]}")
    return {"name": top, "confidence": confidence, "share": round(s1, 3),
            "alternatives": [{"name": k, "share": round(s, 3)} for k, s in shares[1:4] if s >= 0.08],
            "uncertain": bool(reasons) or confidence < 0.4, "reason": "; ".join(reasons), "method": method}
