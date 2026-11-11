# MOURYA × OFTLY design system (OFTLY 2.0)

Implemented in `frontend/mourya.css` (tokens, palette, screen compositions), `frontend/motion.js` (motion), on top of `v2.css` and `polish.css`. Load order: `styles.css → v2.css → polish.css → mourya.css → a11y.css`. The accessibility layer loads last, so high-contrast, warm-night, text-size and motion presets still override everything.

**Principle:** premium through restraint; personality through typography. Fonts are Fraunces (display) and Instrument Sans (body), both SIL OFL and bundled; no new fonts were added.

## Tokens
| Group | Tokens |
|---|---|
| Space | `--s1…--s8` (0.25 → 5.5 rem) |
| Radii | `--r-xs 6`, `--r-sm 10`, `--r-md 16`, `--r-lg 26`, `--r-pill` |
| Motion | `--d-fast .16s`, `--d-med .45s`, `--d-slow .9s`; `--e-out`, `--e-io` |
| Components | `--tap 44px`, `--nav-h`, `--head-h` |
| Type | `--t-hero`, `--t-1`, `--t-2`, `--t-3`, `--t-label` (fluid `clamp()`) |
| Shadow / border | `--shadow-1`, `--shadow-2`, `--hair` |

## Palette
| Token | Light | Dark |
|---|---|---|
| `--bg` | #f5f1e9 ivory | #0e0f17 midnight |
| `--bg2` / `--panel` | #ece6da / #fbf8f2 cream | #141624 navy / #191b2a graphite |
| `--ink` | #1d1c24 charcoal | #f2ede3 warm off-white |
| `--accent` (muted violet) | #4a42a0 | #b9adf4 |
| `--blue` | #2d5287 | #8fa8e0 |
| `--gold` (champagne, rules and highlights only) | #b89a5e | #d9c28f |
| `--line` | #ddd3c1 warm | #2d3046 |
The "Warm night" accessibility theme is unchanged by design.

## Typography
Display headlines: Fraunces at weight 260–320, optical size 144, tight tracking (-0.04em), `text-wrap: balance`; italic accent words in violet. Labels: 11 px caps, 0.2em tracking, preceded by a champagne hairline. Numerals use lining tabular figures.

## Composition
Masks: arch (middle piece of today's outfit, every 4th Discover tile), leaf (3rd Discover tile), rounded-top outfit thumbnails. Discover tiles rotate four original palette compositions (rows, columns, arch, offset bands) built from each look's real palette, with varied aspect ratios and a numeral index. Wardrobe items without a photo get a frame tinted from the item's own colour.

## Motion (`motion.js`, IntersectionObserver + transform/opacity only)
Viewport reveals that replay in both scroll directions (content already in view is never hidden); magnetic primary buttons and subtle image tilt on fine pointers only; sheet and backdrop transitions; image fade-in. Nothing depends on hover. Disabled by `prefers-reduced-motion` and the in-app Animation setting; no scroll hijacking; no looping animation.

## Photography
None shipped (see `PHOTOGRAPHY.md`). `frontend/photos.js` is the replaceable manifest.

## Screenshots
`docs/screenshots/before-*.png` / `after-*.png`: 390 px, light and dark, Today, Discover, Wardrobe, Face-Off, from the mock-API harness (`tests/frontend/shots.py`). "Before" is the OFTLY 2.0 olive-and-ivory UI as it stood at the start of this UI work.

## Not done / limits
No photography; no dedicated Insights page (palette chart sits in Today's "Your wardrobe, measured"); no per-route page-transition animation beyond entrance reveals; tablet (768–1024) and 1920 px layouts were only covered by the generic responsive audit, not art-directed individually; magnetic/tilt effects were not exercised on a real mouse device.
