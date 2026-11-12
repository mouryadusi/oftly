# Test results: OFTLY 2.0.0 (launch-readiness pass 2026-11-07; re-run after the MOURYA design pass 2026-11-08)

**All numbers below were executed in the authoring sandbox. That sandbox has no PyPI/npm access, so FastAPI, uvicorn, argon2 and axe-core are NOT installed and the real server never ran.**

## Brief 4 re-run (2026-11-12), executed in the authoring sandbox, real server NOT run
Offline: 229 passed (includes tests/test_brief4.py). Browser suites, each run on its own: style_me_ui_mock pass, style_me_actions 69, import_ui 42, insights_ui 6, veya_ui 3, pages_check 110, pwa_check 16, v2_ui 64, cats_ui 39, fallback_ui 24, styleme_ui 36, brief4_ui 30, motion_photos_ui 14, opening_ui 34, a11y_audit 96 checks / 0 problems, responsive_audit 390 combinations / 0 problems.
Note: when 3 to 7 browser suites run at once, style_me_actions, cats_ui and opening_ui each failed once on timing; every one passed when re-run alone. Run suites one at a time.
The a11y/responsive audits are the repository's own checks, not an accessibility certification. Nothing was tested on a real device or a running FastAPI server.

## Executed
| Suite | Result |
|---|---|
| `scripts/test_offline.sh` (engine, Style Me, support, importer, insights, VEYA provider, inspiration/styling, handler tests, security middleware, backup, branding) | **224 passed, 0 failed** (includes new tests/test_categories.py and tests/test_recognise.py; 3 VEYA tests skip when the optional VEYA package is not on the path) |
| style_me_ui_mock | all checks passed |
| style_me_actions | 69 passed, 0 failed |
| import_ui | 42 passed, 0 failed (one deliberate change: a new item no longer starts with Shirts preselected) |
| insights_ui | 6 passed, 0 failed |
| veya_ui | 3 passed, 0 failed |
| pages_check | 108 passed, 0 failed |
| pwa_check (service worker, offline shell, manifest; cache now oftly-shell-v4) | 16 passed, 0 failed |
| v2_ui (Discover, collections, look, Ask, Face-Off, Refresh, Memory, onboarding) | 64 passed, 0 failed |
| responsive_audit | 390 combinations, 0 problems |
| a11y_audit (custom, not axe; includes computed contrast on the new violet/champagne palette) | 96 checks, 0 problems |
| motion_photos_ui (photo manifest path, reveal/bidirectional/reduced-motion) | 14 passed, 0 failed |
| fallback_ui (empty, 1-item, no-shoes, bag-only, failure+retry, refresh after add, complete wardrobe, your 6-item wardrobe with /editorial and /insights returning 404) | 24 passed, 0 failed |
| cats_ui (swipe picker, icons, Edit categories, gender defaults, upload downscale/EXIF/HEIC, recognition suggestion/undo with a SYNTHETIC model, tagline; emulated input only) | 39 passed, 0 failed |
| opening_ui (cinematic opening: timing, personalisation, skip, no-replay, gates, layouts, throttled CPU; see OPENING.md) | 34 passed, 0 failed |

Browser suites run in headless Chromium against `tests/frontend/mock_backend.py`: a Playwright-routed API that uses the real SQLite, engine and service modules but **not** FastAPI, auth, CSRF or middleware. `handler_harness.py` likewise stubs FastAPI/argon2 so route functions can be called directly; it tests handler logic, not HTTP.

## Written but NOT executed (need `pip install -r requirements-dev.txt`)
`tests/test_api.py`, `test_auth.py`, `test_v2.py`, `test_v2_api.py`, `tests/frontend/e2e_real.py` (real uvicorn + Chromium; journeys, two-account isolation, CSRF, rate limit, SSRF, SW cache, account deletion). `tests/frontend/e2e.mjs` is a stale puppeteer script for the 0.5 UI (see ISS-030); superseded by `e2e_real.py`.
Run all with `./scripts/test.sh` and `./scripts/e2e_real.sh`. Expect first-run fixes in the unexecuted suites.

## Not tested at all
Clean `pip install` from PyPI; Docker/compose/Caddy; real phones, Safari, Firefox; screen readers; axe; load testing; native iOS/Android builds.
