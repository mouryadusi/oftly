# Changelog

## v2.0.0 categories, swipe picker, upload fix (2026-11-09, unreleased, not pushed)
**Categories:** ten top-level categories (Shirts, T-shirts, Tops & Blouses, Pants & Trousers, Jeans & Shorts, Skirts, Dresses & Frocks, Shoes & Footwear, Bags, Accessories). Accessories contains Watches, Glasses & Sunglasses, Jewelry and Belts; "Other Accessories" is gone (migration 4 moves its items into Accessories, adds `categories.parent`). T-shirts stay a separate category (the brief's table said "merge" but its final list gave T-shirts their own icon).
**Picker:** `frontend/cats.js` + `cats.css`: swipe/scroll-snap category picker with 14 custom SVG icons, arrow keys and prev/next buttons, replacing the dropdown; "Edit categories" sheet to hide/restore (preference `hidden_categories`, nothing deleted); optional Male/Female/Others at sign-up sets starting visibility only (Male hides Skirts and Dresses; restorable); Add form collapses secondary fields under "More details".
**Upload:** browser downscale + EXIF orientation, HEIC message, friendly errors. **Recognition:** optional operator-supplied ONNX slot, suggestion-only (`docs/RECOGNITION.md`); none ships.
**Tagline:** "Dress for the day you're actually having." replaced by time-of-day lines (e.g. "Already yours. Newly composed.") with a word reveal (off under reduced motion).
**Fixed while integrating:** custom-category INSERT would have broken with the new column; personalise response key mismatch.
Tests: `tests/test_categories.py`, `tests/test_recognise.py`, `tests/frontend/cats_ui.py` (39 checks). Service-worker cache `oftly-shell-v4`.

## v2.0.0 cinematic opening (2026-11-09, unreleased, not pushed)
Added `frontend/opening.js` + `opening.css`: a 3.5 s once-per-launch brand introduction for returning users that hands off into the real Today (see `docs/OPENING.md`). On-device snapshot of last outfit colours/first name (cleared on sign-out/expiry/deletion). Skippable, reduced-motion and low-memory safe, never replays on navigation, yields to sign-in. `tests/frontend/opening_ui.py` (34 checks). Mock API gained `/auth/logout`. Service-worker shell list updated.

## v2.0.0 MOURYA × OFTLY design pass (2026-11-08, unreleased, not pushed)
**Palette change (per the MOURYA brief):** the olive accent is replaced. Light: ivory/cream/stone, charcoal type, muted violet and blue accents, warm borders. Dark: midnight/navy/graphite, restrained violet, champagne rules, warm off-white type. See `docs/DESIGN_SYSTEM.md`.
**Added:** `frontend/mourya.css` (token architecture + screen compositions), `frontend/motion.js` (IntersectionObserver bidirectional reveals, magnetic buttons and image tilt on fine pointers only, reduced-motion safe), `frontend/photos.js` (replaceable photography manifest; no photographs bundled, see `docs/PHOTOGRAPHY.md`), a palette chart built from real wardrobe colour counts, four rotating original Discover compositions with arch/leaf masks and numeral indices, arch-masked outfit pieces on Today, sheet and backdrop transitions, `tests/frontend/motion_photos_ui.py` (14 checks), `tests/frontend/shots.py` (screenshot tool). Service-worker cache name is now `oftly-shell-v3`.
**Fixed:** programmatic focus outline drawn around `<main>` after navigation; section modules had picked up card borders; tiny placeholder labels broke mid-word.
**Not done:** licensed photography, a dedicated Insights page (insights remain on Today), Instrument Serif (Fraunces kept).

## v2.0.0 UI finishing pass (2026-11-08, unreleased, not pushed)
New `frontend/polish.css` layer (loaded after v2.css, before a11y.css): sticky blurred header with a compact + add button on mobile, olive pill active-tab indicator and press feedback in the bottom nav, single radius scale and hairline borders, tinted no-photo tiles (colour taken from the item), quieter Ask/Plan row on Today, tabular numerals, staggered page/grid reveals and image fade-ins (all disabled under prefers-reduced-motion), blurred dialog backdrops, planner day cards tightened on mobile. No functionality, routes or data changed. Discover still uses composed palette visuals, not photography.

## v2.0.0 launch-readiness pass (2026-11-07, unreleased, not pushed)
**Fixed:** export/delete-all missed collections, collection looks and Face-Offs; `/media/` cache header was overwritten; `scripts/backup.sh` was stale and backed up nothing; Today had no h1; Discover tile label contrast; skipped heading level on guides; mobile overlap in the look panel; header Add-item and partner-link touch targets. **Added:** `app.backup` (online backup/verify/restore, tested), `docs/DEPLOYMENT.md`, accessibility and test reports, real-server E2E script `tests/frontend/e2e_real.py` (unexecuted), handler-level, middleware and backup tests, custom a11y audit, `requirements-dev.txt` (pytest removed from runtime requirements).

## v2.0.0 (OFTLY 2.0, branch `fix/v0.5.0-style-me-responsive`)
See `docs/OFTLY_2_0.md`. **Added:** five-tab navigation, magazine Today, Discover (32 looks, search, collections incl. rename/cover/move), look matching against the person's own wardrobe, Ask the stylist (rule-based), Face-Off, Closet Refresh, Style memory, item "How to style this"/"Your style opportunities", fabric field, wardrobe filter sheet, eight style guides, new app icon, five-step onboarding. **Backend:** `inspiration.py`, `styling.py`, `editorial.py`, `request.py`, `faceoff.py`; migrations 2 and 3 (additive: `items.material`, `collections`, `collection_looks`, `collections.cover_look_id`, `faceoffs`); importer performance (parallel images, cache, de-duplication, timing). **Changed (deliberate test updates):** "Wear today" is now "Wear this"; the look panel no longer shows scores or "Focal point"; the service-worker cache is `oftly-shell-v2`; the `fetch` test doubles accept `client=`.

## v0.5.0 (branch `fix/v0.5.0-style-me-responsive`)
**Product importer rebuilt** (`extract.py`, `importer.py`): JSON-LD, microdata, product meta, embedded page JSON, heading, title and slug sources with confidence and conflict handling; category/subcategory/colour/pattern mapping; never invents style, occasion or climate; brand never taken from the shop name; typed values never overwritten; field-level report in the form; image validation (type, size, min 120 px); pinned-IP fetching against DNS rebinding, redirect re-validation, deadlines, protected-site detection; 30 imports / 10 min / account. **VEYA Intelligence** optional in-process provider (`OFTLY_INTELLIGENCE=veya`): bounded ±4 second opinion shown as "Second opinion", colour suggestions. **Wardrobe gap analysis and duplicate detection** (`wardrobe_insights.py`, "Worth a look" tile, import duplicate warning). Help and Privacy text updated.
**Added:** Help & support (searchable), Privacy policy and Terms matching the implementation (draft banner), Community page (honest: not available), Get the app (PWA install, guides, no invented store links), service worker (app shell only), `OFTLY_SUPPORT_CONTACT`. **Fixed:** these routes crashed in v0.4.0 (`pageInfo` undefined); planner overflow at 1280 px; small tap targets; `hidden` ignored by buttons. **Tests:** actions, pages, PWA and responsive audit suites, `scripts/test_browser_offline.sh`. **Docs:** LEGAL_REVIEW, COMMUNITY_IMPLEMENTATION, GET_THE_APP, IOS_PREPARATION, ANDROID_READINESS, RELEASE_CHECKLIST.

**Style Me: explains itself instead of showing nothing**
- `engine.diagnose()` works out, from the garments the user actually owns, whether a complete outfit is possible (`empty_wardrobe`, `none_available`, `missing_pieces`, `ok`) with per-slot counts, what is missing and next steps. Nothing is guessed.
- `GET /api/outfits/generate` additionally returns `diagnosis`. Existing fields are unchanged, so older clients keep working.
- The Style Me empty state shows the diagnosis (what is available, what is missing, what to do next) with a fallback when `diagnosis` is absent and the existing "That didn't load" state for server errors.
- **Fixed:** a wardrobe whose pieces were all in the laundry or retired was told to "Add shoes and a top and a bottom". It now says the pieces are in the laundry.
**Refactor (no behaviour change):** the Style Me helpers (`load_items`, `load_prefs`, `build_ctx`, `rerank_hook`, `public`, `insert_item`, field constants) moved from `main.py` into the framework-free `backend/app/service.py`, with new `service.style_me()`. Moved code is AST-identical to the original; routes in `main.py` are thin wrappers.
**Tests added:** `tests/test_style_me_engine.py` (17), `tests/test_style_me_service.py` (20, real per-account SQLite databases), `tests/test_style_me_api.py` (HTTP level, written but not yet executed), `tests/frontend/style_me_ui_mock.py` (real front end in Chromium, mocked API), `scripts/test_offline.sh`.
**Docs:** `docs/PROJECT_STATUS.md`, `docs/ISSUES.md`, `docs/QA_REPORT.md`, `docs/screenshots/style-me/`.
**Not done:** native iOS/Android projects, real Community, HTTP-level test runs. See `docs/PROJECT_STATUS.md`.

## v0.4.0: OFTLY private-beta release candidate (app renamed from "Veya")
**Renamed** the app to **OFTLY** everywhere (UI, titles, manifest, docs, env vars `OFTLY_*`, tests). The wardrobe-neckline mark was reworked into an **O-ring + clay neckline** because the old "V" mark no longer matched the name; palette, typography and layout are unchanged. Guarded by `tests/test_branding.py`.
**Security / accounts (new)**: registration, login, logout, logout-everywhere, change password, password recovery (hashed single-use 30-min tokens; SMTP or operator CLI), account deletion; Argon2id hashing; server-side sessions (HttpOnly cookie, hashed at rest, idle 7d / absolute 30d, revocable); CSRF double-submit; per-IP and per-account rate limits + lockout; invite codes for the private beta; **per-account database and photo folder** (structural data isolation); body-size limits, per-user photo quota, EXIF/GPS stripping verified; HSTS over HTTPS; docs endpoints off by default; generic error responses. `python -m app.admin` operator tools. See `docs/SECURITY_REPORT.md`.
**Onboarding**: first-run flow = optional accessibility step, then a 3-step walkthrough (Build / Discover / Plan) with Back, Next, Skip and Finish; shown once per account; replayable from Settings.
**Accessibility**: the floating Accessibility button is gone; the panel opens from onboarding, Settings → Accessibility, the sign-in pages and Alt+A. Preferences persist on the device.
**Clean test environment**: demo/sample garments removed from the user experience (endpoints disabled unless `OFTLY_ENABLE_DEMO=1`, used only by automated tests); new accounts start with an empty wardrobe.
**iPhone**: installable web app (manifest, Home-Screen icons, safe-area handling, 16px inputs), offline banner and friendly network errors, `scripts/beta.sh` (HTTPS tunnel), `Dockerfile`/Caddy for hosting (untested here).
**Fixed (found by the browser tests)**: a stylesheet-parsing regression I introduced in `a11y.css`; taps lost for ~0.3 s after navigation caused by view transitions (removed); 320 px overflow on auth pages; carousel/preset timing races in tests.
**Tests**: 100+ backend tests (auth, isolation, uploads, branding, regression) and a real-browser suite with axe-core. See `docs/TEST_RESULTS.md`.

## v0.3.0: editorial redesign, destination weather, accessibility panel, integration boundary
**Added**
- **Editorial UI**: bundled Fraunces / Instrument Sans / Atkinson Hyperlegible (SIL OFL, no CDN), display typography with accent words, preloader counter (first visit only), scroll reveal, parallax, marquee ticker with a Pause control, snap carousels (buttons, arrow keys, optional drag), score ring, factor bars, insights tiles (ring, sparkline, palette strip), Voronoi **wardrobe map**, view transitions between pages, mobile bottom navigation.
- **Destination replaces Season** in the styling flow: destination + day (today to +6) → temperature, rain, humidity, wind from Open-Meteo (opt-in; only the place name is sent). Item climate tags (winter/autumn/spring/summer = cold/cool/mild/hot) now score against the destination's real temperature band. No weather → no weather claims.
- **Accessibility panel** (Alt+A, button on every page): 17 combinable presets (low vision, cataracts, presbyopia, AMD, visual fatigue, protan/deutan/tritan/achromatopsia, dyslexia, simple & calm, photosensitivity, tremor, Parkinson's, osteoarthritis, night comfort, bright light), temporary presets that auto-revert (1 h / 1 day / 1 week), and fine-tuning for theme (light/dark/warm night), contrast (3 levels), text size (100–175%), line/letter/word spacing, legible typeface, bold, underlined links, screen dimming, animation (reduce/off), tap size, focus outline, steady taps, no-drag, simple view, colour-vision support (CVD-safe interface colours + colour names on garments).
- **One-click wardrobe filters**: Favourites, Not worn in 30 days, Neutrals, Colour, Dressy, Work, In laundry. New API filters `unworn_days`, `palette`, `min_formality`.
- `GET /api/insights` (real records only), `GET /api/weather?destination=&day=`.
- **OFTLY INTELLIGENCE boundary** (`backend/app/intelligence/`, `docs/INTELLIGENCE_CONTRACT.md`, `scripts/stub_intelligence.py`).
- **Local-API hardening** (`security.py`): loopback Host check, cross-site write refusal, strict CSP and headers.
- Richer demo garment illustrations (lighting, shading, seams, shadow); clearly labelled "DEMO · ILLUSTRATION".
- Grounded stylist narration and gradual feedback learning (from v0.2, committed `02c4bd4`).
**Changed**
- Season removed from Today, wardrobe filter bar and settings (API `season` parameter still accepted for compatibility; ignored when destination weather is available).
- Initial page load no longer moves focus into `<main>`, so the skip link is the first Tab stop.
**Fixed** (found by the browser tests)
- Mobile bottom navigation rendered at the top (header `backdrop-filter` trapped `position:fixed`).
- 541 px horizontal overflow at 390 px (map min-height forced width).
- Staggered outfit pieces overlapped captions.
**Removed**: the old jsdom smoke test (replaced by real-browser tests).
