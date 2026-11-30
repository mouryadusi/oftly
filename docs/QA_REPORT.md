# QA report: OFTLY 2.0 addendum (2026-11-07)

> **3.0 update (2026-11-25):** see `TEST_RESULTS.md` (3.0 pass), `SECURITY.md`, `ISSUES.md` ISS-059 to ISS-065. Still not App Store ready, not security-audited, and not run against a real server.

Executed results are listed at the top of `PROJECT_STATUS.md`. Bugs found by the new browser tests during 2.0: overlapping Replace button on mobile (ISS-029), signed-out "Add item" button shown and under 44 px, partner links under 44 px, and two test-harness faults (shared data directory when a second mock backend is created; smooth scrolling hiding the end-of-page check). All fixed and re-run. Test expectations changed deliberately: "Wear today" -> "Wear this", scores removed from the look panel, cache name `oftly-shell-v2`, importer feedback for the Fabric field.
Accessibility: automated axe was not run (needs npm). Contrast of the new palette was chosen, not machine-checked here.

# QA report — Style Me (v0.5.0 work in progress)

Date: 2026-11-01 · Branch: `fix/v0.5.0-style-me-responsive` · Scope: **Priority 1 (Style Me) only.** Nothing else in the brief has been tested because nothing else has been built yet.

## 1. Environment and its limits

Linux sandbox, Python 3.13, Node 22, Chromium via Playwright (`/opt/pw-browsers`). **`pypi.org` is blocked by the session's egress policy**, so FastAPI and argon2-cffi are not installed and the web application itself (`main.py`, `auth.py`) could not be started or imported. Nothing was routed around the block. Pydantic, Starlette, Pillow, pytest and Playwright were already installed; httpx 0.28.1 and httpcore 1.0.9 were taken from the image's local uv cache (no import hooks present). No physical phone, Safari/WebKit, VoiceOver or real Open-Meteo call was involved.

## 2. What was executed

| # | Check | Command | Result |
|---|---|---|---|
| 1 | Offline suite (engine, Style Me service on real SQLite, branding file checks) | `./scripts/test_offline.sh` | **44 passed, 0 failed** |
| 2 | Real front end in headless Chromium, API mocked | `PLAYWRIGHT_BROWSERS_PATH=/opt/pw-browsers python3 tests/frontend/style_me_ui_mock.py --shots DIR` | **12/12 passed** |
| 3 | Mutation checks | 7 injected bugs in a scratch copy | **7/7 caught** |
| 4 | Static checks | `py_compile`, `node --check`, AST undefined-name scan, AST equality of moved functions | clean |
| 5 | Scale and timing | 4 wardrobe sizes through `service.style_me` | 4 distinct outfits each, ≤ 81 ms |

### 2.1 Style Me service tests (20) — real per-account SQLite databases
Run through `service.style_me`, the function behind `GET /api/outfits/generate`. Only the outbound weather call is faked.
Empty wardrobe · one garment · missing shoes · everything in laundry/retired · some in laundry (never suggested) · incomplete attributes (no colour/tags: honest outfit, says what it doesn't know) · valid wardrobe (owned items only, shoes + top/bottom, score 0–100, breakdown, per-piece notes) · dress wardrobe · occasion changes score · saved preferences read and explained · default occasion preference · weather available (scored and reported) · destination overrides home city · weather unavailable (still recommends, no weather claimed) · weather off (no network call) · rejected combination not repeated · exclusion list honoured · recent wear lowers score and appears in history · two accounts never see each other's garments · no account context raises instead of leaking.

### 2.2 Engine tests (22 = 5 existing + 17 new)
Diagnosis codes and messages (empty, one garment, bottom without top, laundry, laundry plus missing shoes, ok) · attribute-less garments · distinct complete outfits from owned items · unavailable items never suggested · occasion · preferences (favourite colour surfaced and explained; avoided colour a negative, separately reported adjustment) · weather available/unavailable · exhausted or rejected combinations · replacing a single garment (same slot only, rest kept, ranked) · independent wardrobes.

### 2.3 Browser check (12 combinations)
Scenarios: missing shoes · all in laundry · all outfits seen · legacy response without `diagnosis` · valid wardrobe · server error (500). Each at 390 px and 1280 px. Asserted per case: expected text present, unexpected text absent, no JavaScript errors, no unmocked API calls, no horizontal overflow. Screenshots: `docs/screenshots/style-me/`. These show the real front end with mocked HTTP; they are **not** screenshots of the running full application.

## 3. Defects found by this QA
| ID | Finding | Outcome |
|---|---|---|
| D1 | Laundry-only wardrobe told the user to "Add shoes and a top and a bottom" | fixed, regression tests added |
| D2 | Empty Style Me gave a bare sentence with no counts or next steps | fixed (`diagnosis` + UI), tested |
| ISS-006 | My own `docs/ISSUES.md` broke the branding guard (old name) | found by running the offline subset; doc reworded; test unchanged; passes |
| ISS-007 | Fixed "+" button and bottom nav may cover outfit buttons at 390 px | **open, unverified** (possible capture artefact) |

### 2.4 Added later (2026-11-04), all Chromium with the stateful mock API, device emulation only
* `style_me_actions.py` 69/69; `pages_check.py` 108/108; `pwa_check.py` 16/16.
* `responsive_audit.py`: 234 page/size combinations, 0 problems after fixing ISS-011. Checks overflow, off-screen elements, clipped text, 24 px and (touch) 44 px targets, bottom-bar overlap, console errors.
* Not covered by it: visual taste, colour contrast (axe not run), screen readers, real devices.

### 2.5 Importer, VEYA, insights (2026-11-05)
* `test_importer_extract.py` 60 tests (hand-written pages, source priority, conflicts, nothing invented, hostile strings, 18 blocked URLs, IP pinning, redirects to private hosts, status messages, charset, oversize, non-HTML, image rejection, bot wall, provider failure).
* `test_veya_provider.py` 21 (3 need the real package), `test_wardrobe_insights.py` 11, browser `import_ui.py` 42, `insights_ui.py` 6, `veya_ui.py` 3; responsive audit re-run with the new tile and import feedback: 234 combinations, 0 problems.
* Real bugs the tests caught: plural category words ("Handbags") not matched; JSON-LD material "100% Cotton" not normalised; VEYA suggestion attribute name; an outdated mocked `fetch` signature in `test_api.py`; images below 120 px accepted by the old test helper.
* Test-honesty notes: `test_importer_extract.py` uses a simulated HTTP transport and DNS table; pages are hand-written. The browser import test runs the real extractor but not the network fetch.

## 4. Not verified
* The HTTP route and middleware (`AuthGuard`, CSRF, `LocalGuard`) around Style Me; `tests/test_style_me_api.py` was written but has **never been executed**.
* Save / reject / replace / wear **through the live app and UI**. Below HTTP: reject, exclusion, wear history and replace are verified.
* The owner's original "suggests nothing" failure was **not reproduced**; root cause unconfirmed (ISS-001, hypotheses H1–H4).
* The v0.4.0 documents report 96 backend tests and 80 browser checks passing in the previous author's environment. They were **not reproduced** here: `test_api.py`, `test_auth.py`, `test_v2.py`, `test_stylist.py`, `e2e.mjs` and the axe audits did not run.
* Physical devices and Safari, accessibility audit (axe), security re-audit, real devices, real weather responses.

## 5. Reproduce
```bash
cd oftly-app
./scripts/test_browser_offline.sh    # Chromium suites (Playwright for Python)
./scripts/test_offline.sh            # needs pytest, pydantic, httpx importable; no network, installs nothing
./scripts/test.sh                    # full suite; needs PyPI access (fastapi, argon2-cffi)
PLAYWRIGHT_BROWSERS_PATH=/opt/pw-browsers python3 tests/frontend/style_me_ui_mock.py --shots /tmp/shots
```


# QA: OFTLY 5.2 Smart Outfit Logger (2026-11-19)
Executed in the authoring sandbox (no FastAPI/argon2/PyPI; synthetic segmenter; real server and real model NOT run).
- Offline suite: **312 passed** (279 before + 33 new in tests/test_outfit_log.py).
- New tests cover: no provider (503, nothing written), invalid uploads (empty, junk, truncated PNG, GIF, HEIC, tiny, oversized, future/old/malformed date), new garments -> individual items -> outfit -> worn with date and time, multiple garments incl. accessories, matching existing garments without duplicates, repeated and re-encoded photos, DB-level unique index, same outfit same day, colour-only similarity needing confirmation, uncertain/partly visible garments, single garment, nothing recognised, laundry item worn, correction, undo, cancel, 404s, weekly history/frequency/repeats/missing days, per-account isolation, Style Me and manual wear regressions.
- Sanity check: setting the match threshold to -1 made 5 of those tests fail, so they do detect broken matching.
- Browser: tests/frontend/outfit_log_ui.py 25 passed; all other suites run one at a time: style_me_ui_mock, style_me_actions 69, import_ui 42, insights_ui 6, veya_ui 3, pages_check 110, pwa_check 16 (expectation updated for cache v7), v2_ui 64, responsive_audit 416 combos / 0 problems, a11y_audit 104 checks / 0 problems (after fixing a dark-mode contrast failure of the new button, found by this audit), motion_photos_ui 14, opening_ui 34, cats_ui 39, fallback_ui 24, styleme_ui 36, brief4_ui 30, outfit_extract_ui 25: all passed. pages_check prints a harmless BrokenPipe from its local test server.
- Not tested: real HTTP/auth/CSRF, real phone camera, any real recognition model, real photos.


# QA: Final-mission pass, colour pairings + Diary (2026-11-24)
Authoring sandbox; FastAPI stand-in, mock API running the real route functions, synthetic segmenter. Real server/phone/model NOT run.
- Offline suite: **323 passed** (312 + 10 colour-pair tests + diary/wear tests; one earlier test deliberately updated because manual wear is now idempotent per day).
- Colour-pair tests prove: nothing learned without behaviour; thin evidence shown but inert; repeated wears raise a pairing; two accounts with opposite behaviour get opposite results; bounded influence; switch-off; forget one/all; reset; accessories/uncoloured items create no pairs; bad preference values rejected.
- Browser suites, each run alone, all passed: style_me_ui_mock, style_me_actions 69, import_ui 42, insights_ui 6, veya_ui 3, pages_check 110, pwa_check 16, v2_ui 64, responsive_audit 455 combinations/0 problems (now includes diary, log, memory), a11y_audit 116 checks/0 problems, motion_photos_ui 14, opening_ui 34, cats_ui, fallback_ui, styleme_ui, brief4_ui 30, outfit_extract_ui 25, outfit_log_ui 25, colour_pairs_ui 7, diary_ui 13.
- One flaky check in outfit_log_ui (a race in the test between navigation and image count) was fixed in the test; it passed 3/3 afterwards. No app bug was involved.
- Automated checks are not an accessibility certification.
