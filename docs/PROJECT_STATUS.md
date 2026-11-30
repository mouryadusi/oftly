# OFTLY: project status (v2.5)

> **3.0 update (2026-11-25):** see `TEST_RESULTS.md` (3.0 pass), `SECURITY.md`, `ISSUES.md` ISS-059 to ISS-065. Still not App Store ready, not security-audited, and not run against a real server.

**2026-11-24 Final mission pass:** added personal colour-pairing learning (with user controls) and a month-view Outfit Diary; manual wear made idempotent. 323 offline tests and 20 browser suites pass in the sandbox. NOT App Store ready, no iOS build, no real recognition model, not run on a real server. Full mapping: FINAL_MISSION_STATUS.md.

**2026-11-19 Smart Outfit Logger (5.2):** photo -> individual garments -> matched/new -> outfit recorded as worn with date and time -> weekly Wear tracker in the Planner. Built and tested in the sandbox (312 offline tests, 18 browser suites passing). Needs an operator-supplied segmentation model to recognise anything (none shipped; ISS-053); verified only with a synthetic segmenter and not on a real server or phone (ISS-056). Docs: OUTFIT_LOGGER.md.

# OFTLY: project status (v2.0.0)

**2026-11-11 Today 'Not Found' fixed:** 20 routes were shadowed by the static mount (ISS-039: not yet confirmed on a running server).

**2026-11-10 outfit fallback:** Today always shows an outfit or sample ideas (small, lopsided, empty wardrobes; failures retry). 215 offline tests + 13 browser suites pass in the sandbox. The rest of the 3.0 design brief is NOT built (ISS-037).

**2026-11-09 categories/upload pass:** ten categories, swipe picker, optional gender defaults, upload fix, optional recognition slot (no model shipped, accuracy unverified: ISS-035), new tagline. 206 offline tests and 12 browser suites pass in the sandbox; real server, real devices and real clothing-recognition accuracy are NOT verified.

**Launch-readiness pass 2026-11-07: NOT declared launch-ready.** Executed here: 194 offline tests, 11 browser suites, 0 failures. The real FastAPI server, all HTTP/auth tests, real-server E2E, axe, Docker, real devices were never run (sandbox cannot install dependencies). See TEST_RESULTS.md, DEPLOYMENT.md, LAUNCH_CHECKLIST.md.

Updated 2026-11-07. Executed in the build sandbox (no FastAPI/argon2, no internet): `./scripts/test_offline.sh` **174 passed** with veya-intelligence on PYTHONPATH (171 passed, 3 skipped without it); browser suites against the mock API: style_me_ui_mock all passed, style_me_actions 69/69, insights_ui 6/6, import_ui 42/42, veya_ui 3/3, pages_check 108/108, pwa_check 16/16, **v2_ui 64/64** (new: tabs, Today, Discover, search, collections, look matching, stylist, Face-Off, Refresh, memory, item page, filter sheet, onboarding); responsive audit **390 combinations, 0 problems** (13 sizes, emulation only).
**Not executed:** the real FastAPI server and every HTTP test (`test_api.py`, `test_v2_api.py`, auth), end-to-end, axe, real devices, Safari, real shops. See `OFTLY_2_0.md` for what is not built. The sections below are the v0.5.0 record.

# OFTLY — project status (v0.4.0 → v0.5.0 work in progress)

Updated 2026-11-05 on branch `fix/v0.5.0-style-me-responsive` (local commits; push blocked, see ISS-003).
Scheme: **PASS** executed and verified in the stated scope · **PARTIAL** implemented, not fully verified · **FAIL** missing or broken · **BLOCKED** needs external access.

## Tests actually executed (2026-11-04, build environment, no FastAPI/argon2)

| Suite | Command | Result |
|---|---|---|
| Engine, Style Me service, support contact, importer extraction + fetcher (SSRF), gaps/duplicates, VEYA provider, branding | `./scripts/test_offline.sh` | **153 passed** with veya-intelligence on PYTHONPATH; **150 passed, 3 skipped** without it |
| Style Me in Chromium (mock API) | `tests/frontend/style_me_ui_mock.py` | **all checks passed** |
| Style Me actions (generate/save/reject/replace/wear) in Chromium, stateful mock API | `style_me_actions.py` | **69/69** |
| Add Item import: mapping, typed values kept, failures, hostile text, duplicate warning | `import_ui.py` | **42/42** (mutation-checked) |
| Today "Worth a look" tile (gaps, duplicates) | `insights_ui.py` | **6/6** |
| Style Me with the real VEYA package vs without | `veya_ui.py` | **3/3** |
| VEYA's own suite (their repo) | `python -m unittest discover -s tests` | **220 passed** |
| Help, Privacy, Terms, Community, Get the app in Chromium | `pages_check.py` | **108/108** |
| PWA: manifest, service worker, offline shell, no private data cached | `pwa_check.py` | **16/16** |
| Responsive audit: 13 widths (280–1440 + landscape) × all pages, signed in and out | `responsive_audit.py` | **234 combinations, 0 problems** |
| Mutation checks on Style Me tests | scratch copy | 7/7 caught |
| HTTP API, auth, isolation over HTTP, `test_style_me_api.py`, e2e, axe | `./scripts/test.sh` | **NOT RUN** (ISS-002) |

## Requirement status

| # | Requirement | Status | Scope / note |
|---|---|---|---|
| 1 | Style Me engine, service, diagnosis, empty/one/shoes/laundry/incomplete/valid/weather cases | **PASS** | engine + real-SQLite service + Chromium with mock API |
| 1 | Style Me through the real HTTP route | **PARTIAL** | route is a thin wrapper; never executed (FastAPI unavailable) |
| 1 | Owner's original "suggests nothing" failure | **OPEN** | not reproduced; hypotheses in ISS-001 |
| 2 | Responsive layouts | **PASS (emulation)** | 13 widths in Chromium; no real devices, Safari or foldables tested |
| 3 | Help & Support | **PASS (Chromium, mock API)** | 9 sections, 32 answers, search; contact only if `OFTLY_SUPPORT_CONTACT` set |
| 4 | Privacy & Terms | **PARTIAL** | match implementation; legal review required (`LEGAL_REVIEW.md`) |
| 5 | Community | **NOT BUILT by design** | honest "not available" page; plan in `COMMUNITY_IMPLEMENTATION.md` |
| 6 | Get the App / PWA | **PASS (Chromium)** | no invented store links; PWA is not native |
| 7 | Premium design pass | **PARTIAL** | existing editorial design kept; info pages and fixes added; no further redesign |
| 8 | Native iOS / Android projects | **NOT DONE (blocked)** | docs only (ISS-014) |
| 9 | Full QA, accessibility, security re-run | **BLOCKED** | needs FastAPI/argon2/npm (ISS-002) |
| — | Push to GitHub | **BLOCKED** | ISS-003 |

## Second brief (importer, VEYA, intelligence, store prep), status

| Area | Status | Scope / note |
|---|---|---|
| Product-URL import rebuilt (JSON-LD, microdata, meta, embedded JSON, heading, title, slug; confidence; conflicts; field feedback) | **PASS on hand-written pages** | **Not verified on real shops** (no internet access here); live site unreachable |
| Importer SSRF/limits (pinned IP, redirects, schemes, ports, credentials, size, deadline, rate limit) | **PASS** at fetcher level with a simulated transport and DNS | rate-limit test in `test_api.py` never executed |
| JS-rendered pages, OCR, image-based garment recognition | **NOT DONE** | reported honestly to users; see `IMPORTER.md` |
| VEYA integration (ranking second opinion, colour suggestion, fallback) | **PASS** with the real package, in-process | optional, off by default; `similar()`/embeddings not wired; no quality study; **no licence file in VEYA** |
| Gap analysis, duplicate detection, cost per wear, usage stats | **PASS** (cost per wear and stats existed in v0.4.0) | gap/duplicate logic tested; HTTP route wiring unexecuted |
| Smart categorisation | **PARTIAL** | category mapping exists only inside the importer; no bulk re-categorisation tool |
| Premium UI/UX, responsive | **PASS (emulation)** for responsive; design direction preserved, not redesigned | no real devices; no axe run |
| Production build | **N/A** | no build step (static front end + Python); `./scripts/start.sh` could not be run here |
| App Store / Play preparation | **NOT DONE** | strategy and prerequisites documented; no native project, no store checks performed |
| Deployment to Render, live-site comparison | **NOT DONE** | no access |
