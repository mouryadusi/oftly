# OFTLY brand identity

**The mark** (`frontend/brand/mark.svg`): an "O" that is also a hanger. A ring with a hook rising from its crown. It is drawn at one stroke weight; the hook carries the plum accent. It was drawn for OFTLY and is not derived from any existing logo or font. It makes no claim of trademark clearance: a trademark search is an owner action.

| Asset | File | Use |
|---|---|---|
| Primary (light background) | `frontend/brand/mark.svg` | Ink ring, plum hook |
| Dark background | `frontend/brand/mark-dark.svg` | Paper ring, light plum hook |
| Monochrome | `frontend/brand/mark-mono.svg` | `currentColor`, single-colour print or tint |
| Web icons, Apple touch icon | `frontend/icons/*.png` | The maskable one keeps the mark in the central 50% (inside the 80% safe zone) |
| iOS app icon | `ios/OFTLY/Resources/Assets.xcassets/AppIcon.appiconset/icon-1024.png` | Opaque 1024 square, no transparency, as App Store icons require |
| iOS launch logo | `.../LaunchLogo.imageset/logo.png` | Transparent, sits on the LaunchBackground colour |

All PNGs are generated from the one SVG by `python3 scripts/gen_brand.py`. Do not hand-edit them.

**Colour:** paper `#f8f6f1`, ink `#1d1a17`, plum `#6b3f5f` (light-on-dark plum `#c9a3bf`). **Type:** Fraunces for display, Instrument Sans for text (web); system serif and system sans on iOS so Dynamic Type works. **Icons:** simple line icons at one stroke weight, no filled glyphs, no emoji.

**Rules:** keep clear space of at least half the ring's diameter. Never stretch, recolour the hook, add effects or place on busy photographs. Minimum size 16 px on screen.

**Checked:** viewed at 180, 120, 60 and 29 px on paper and on ink; at 29 px the hook is small but the ring-and-hook shape still reads. **Not checked:** on a real device home screen, in the App Store listing, with iOS corner masking, or by a professional designer. Treat this as a considered first identity, not a finished brand programme.
