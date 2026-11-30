#!/usr/bin/env python3
"""Regenerates every brand asset from frontend/brand/mark.svg (the one source of truth) with the bundled Chromium.
Outputs: mono and dark SVGs, web icons, Apple touch icon, iOS 1024 icon (opaque), iOS launch logo. Run from oftly-app/."""
import re, sys
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
INK, PLUM, PAPER, INK_DARK, PLUM_DARK = "#1d1a17", "#6b3f5f", "#f8f6f1", "#f8f6f1", "#c9a3bf"
src = (ROOT / "frontend/brand/mark.svg").read_text()
inner = re.search(r"<svg[^>]*>(.*)</svg>", src, re.S).group(1)

def svg(body, size=64, extra=""):
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" width="{size}" height="{size}">{extra}{body}</svg>'

(ROOT / "frontend/brand/mark-mono.svg").write_text(svg(inner.replace(INK, "currentColor").replace(PLUM, "currentColor")).replace('width="64" height="64"', 'role="img" aria-label="OFTLY"'))
(ROOT / "frontend/brand/mark-dark.svg").write_text(svg(inner.replace(INK, INK_DARK).replace(PLUM, PLUM_DARK)).replace('width="64" height="64"', 'role="img" aria-label="OFTLY"'))

def png(path, px, bg, body, scale, transparent=False):
    """scale = how much of the canvas the 64-unit mark occupies (maskable icons keep to the central 80% safe zone)."""
    html = f'<body style="margin:0;background:{bg}"><div style="width:{px}px;height:{px}px;display:flex;align-items:center;justify-content:center"><div style="width:{int(px*scale)}px;height:{int(px*scale)}px">{svg(body, 100)}</div></div></body>'.replace('width="100" height="100"', 'width="100%" height="100%"')
    with sync_playwright() as p:
        b = p.chromium.launch(); pg = b.new_page(viewport={"width": px, "height": px}); pg.set_content(html)
        pg.screenshot(path=str(path), omit_background=transparent); b.close()

I = ROOT / "frontend/icons"
png(I / "icon-192.png", 192, PAPER, inner, .66)
png(I / "icon-512.png", 512, PAPER, inner, .66)
png(I / "icon-maskable-512.png", 512, PAPER, inner, .5)         # inside the 80% safe zone
png(I / "apple-touch-icon.png", 180, PAPER, inner, .66)
A = ROOT / "ios/OFTLY/Resources/Assets.xcassets"
png(A / "AppIcon.appiconset/icon-1024.png", 1024, PAPER, inner, .62)
png(A / "LaunchLogo.imageset/logo.png", 512, "transparent", inner, .8, transparent=True)   # sits on the LaunchBackground colour, so no square shows
print("brand assets written")
