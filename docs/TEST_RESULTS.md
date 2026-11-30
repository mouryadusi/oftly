# Test results: OFTLY 2.0.0 (launch-readiness pass 2026-11-07; re-run after the MOURYA design pass 2026-11-08)

**All numbers below were executed in the authoring sandbox. That sandbox has no PyPI/npm access, so FastAPI, uvicorn, argon2 and axe-core are NOT installed and the real server never ran.**

## OFTLY 5.0 pass (2026-11-26), authoring sandbox only
Executed and passed: `scripts/test_offline.sh` **379 passed** (adds test_wardrobe_50 x7, test_journey_50, two iOS static checks). `python3 scripts/gen_docs.py --check` passed.
Browser suites, one at a time, headless Chromium, all passing at the end: wardrobe_ui 35, cats_ui 39, pwa_check 16, brief4_ui 30, style_me_actions 69, styleme_ui 36, v2_ui 64, veya_ui 3, style_me_ui_mock, import_ui 42, insights_ui 6, fallback_ui 24, outfit_extract_ui 25, outfit_log_ui 25, colour_pairs_ui 7, diary_ui 13, age_retry_ui 12, opening_ui 34, motion_photos_ui 14, pages_check 110, a11y_audit 132 checks / 0 problems, responsive_audit 507 combinations / 0 problems.
Failures met and what they were: (1) Home shelf sent `?m=` to the diary API instead of `?month=` (real bug, fixed, regression check added); (2) cats_ui, brief4_ui, pwa_check, styleme_ui expected the old category count, old shell cache name and old Closet link (expectations updated for the intended change); (3) several mocks lacked `/api/diary` (mock updated); (4) one of my own test edits commented out a `ready()` call (fixed).
Not run: any HTTP suite (FastAPI/argon2 missing), `e2e_real.py`, any iOS build or test, devices, production.

## OFTLY 4.0 pass (2026-11-25), authoring sandbox only
Executed: `scripts/test_offline.sh` including the new `tests/test_ios_contract.py` (5 static checks of the iOS source against the real route list, privacy manifest, config and assets). **Swift was not compiled, XCTest was not run, no simulator or iPhone was used.** The 3.0 browser suites were not re-run for 4.0 because no web or back end code changed. Same NOT-executed list as 3.0 (HTTP suites, load, VoiceOver, devices).

## OFTLY 3.0 pass (2026-11-25), authoring sandbox only; real FastAPI server, real proxy/TLS, real phone and real model NOT run
Executed and passed: `scripts/test_offline.sh` 364 passed (includes 38 in test_security_30.py: proxy IP, audit-IP hashing, age gate, redaction, alerts, idempotency, SQL-injection inertness, export/delete completeness, migration 5 to latest, listing-speed guard, generated-docs-in-sync). Browser suites (headless Chromium, stand-in API), each run to completion: style_me_ui_mock, style_me_actions 69, import_ui 42, insights_ui 6, veya_ui 3, pages_check 110, pwa_check 16, v2_ui 64, responsive_audit 455 combinations/0 problems, a11y_audit 116 checks/0 distinct problems (custom checks, not a WCAG audit), motion_photos_ui 14, opening_ui 34, cats_ui 39, fallback_ui 24, styleme_ui 36, brief4_ui 30, outfit_extract_ui 25, outfit_log_ui 25, colour_pairs_ui 7, diary_ui 13, age_retry_ui 12.
Test edits caused by required design removals (not weakened): fallback_ui now counts `.altcard` instead of the removed "Option 0N" label; style_me_actions selects `.look-panel[data-ref]`; test_branding allow-lists generated docs that legitimately name the optional VEYA provider.
NOT executed: HTTP-level suites (test_auth, test_api, test_v2_api, test_style_me_api), live headers/CSRF/rate-limit over HTTP, load tests, iOS build, VoiceOver, physical devices. No security audit is claimed.

## Reliability pass (2026-11-13), executed in the authoring sandbox; real FastAPI server NOT run
Offline 279 passed (tests/test_integrity.py: 26 new; importer 69). The new integrity tests were also run against the previous code: 21 of 26 failed there, which is how the root causes were confirmed. Browser suites rerun on the final code are listed in the final report.

## Outfit Extractor (2026-11-12), executed in the authoring sandbox with a SYNTHETIC segmenter; real server and real model NOT run
Offline 243 passed (tests/test_outfit_extract.py: 14). Browser, each run alone: outfit_extract_ui 25, import_ui 42, brief4_ui 30, cats_ui 39, v2_ui 64, styleme_ui 36, fallback_ui 24, style_me_actions 69, motion_photos_ui 14, opening_ui 34, pages_check 110, pwa_check 16, insights_ui 6, veya_ui 3, style_me_ui_mock pass, a11y_audit 104 checks / 0 problems, responsive_audit 416 combinations / 0 problems. cats_ui and opening_ui failed once each on timing when another browser suite ran at the same time, and passed alone. Details and limits: docs/EXTRACTOR.md.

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


## OFTLY 5.2 Smart Outfit Logger (2026-11-19), authoring sandbox, synthetic segmenter, real server NOT run
Offline 312 passed. Browser suites all passed (outfit_log_ui 25, a11y 0 problems, responsive 0 problems). Details in QA_REPORT.md.


## Final-mission pass (2026-11-24): offline 323 passed; all browser suites passed (a11y 0 problems, responsive 0 problems). Sandbox only; see QA_REPORT.md.


## 5.1 review pass (2026-11-28), sandbox only, real server NOT run
Each cycle = offline suite (381 tests) + docs check + 22 browser suites (Chromium, mock back end running the real route functions on fresh temporary SQLite data).

| Cycle | Result |
|---|---|
| 1 | clean (before the 5.1 fixes) |
| 2 | 2 failures: cats_ui "previous button moves back", styleme_ui "no horizontal overflow on home". Neither reproduced in 8 idle reruns; treated as timing-sensitive, not as fixed |
| 3, 4, 5, 6, 7 | clean, after the fixes below |

Changes made because of that pass: picker timer hardening (cats.js), the home-overflow check now waits for the settled page, wear-today sends the local day, verified account-folder purge. The new picker test does NOT fail on the old code, so the picker change is a precaution, not a proven fix.

Not run in any cycle: real HTTP (register, login, CSRF, logout, delete account), iOS build/tests, devices, other browsers, deployed host. Package index unreachable, so FastAPI, uvicorn and argon2 could not be installed here.

## Cycle 8 (2026-11-30), after the styling-engine, recognition-label, cost-per-wear and brand changes
Stand-in API only (real route functions on fresh temporary SQLite). Offline suite 411 passed; docs check passed; all 22 browser suites in the cycle script passed; `rail3d_ui` (not in that script) 26 passed separately. 0 failures, 0 intermittent failures seen. Not run: real HTTP, iOS, real recognition model, devices.
