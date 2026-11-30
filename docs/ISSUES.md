# OFTLY issues log

Status scheme: **PASS** implemented and verified (executed, in the scope stated) · **PARTIAL** implemented, not fully verified · **FAIL** missing or broken · **BLOCKED** needs external access · **OPEN** not resolved.

## ISS-001 · Style Me shows no suggestions (Priority 1)

**Status: PARTIAL.** The recommendation pipeline is verified below the HTTP layer and in a real browser against a mocked API. The live failure the owner observed has **not been reproduced**, so its root cause is **unconfirmed**.

### Verified (executed 2026-11-01)

| Layer | How | Result |
|---|---|---|
| Rule engine (`engine.py`, `stylist.py`) | `tests/test_engine.py` + `tests/test_style_me_engine.py` | 22 passed |
| Database → context → engine → styled outfits → diagnosis (`service.style_me`, the function behind `GET /api/outfits/generate`) | `tests/test_style_me_service.py` against real per-account SQLite databases (real schema, categories, preferences, feedback, wear history); only the outbound Open-Meteo call is faked | 20 passed |
| Front end response handling | `tests/frontend/style_me_ui_mock.py`: the real, unmodified front end in headless Chromium, API answered by a mock whose outfit payloads come from the real engine; 6 scenarios × 390 px and 1280 px | 12/12 passed; screenshots in `docs/screenshots/style-me/` |
| Test strength | 7 deliberate bugs injected one at a time into a scratch copy: diagnosis laundry branch disabled · laundry items allowed into outfits · accounts sharing one database · weather lookup broken · weather network errors escaping `lookup` · rejected combinations ignored · preferences ignored | all 7 caught (the escaping-errors bug by the exact test written for it); baseline restored to green |

Scenarios covered: empty wardrobe · one garment · missing shoes · all garments in laundry/retired · some in laundry · incomplete attributes · valid wardrobe · dress wardrobe · occasion · saved preferences (favourite and avoided colours, default occasion) · weather available · destination overriding home city · weather unavailable · weather switched off (no network call) · rejected combination · exclusion list · recent wear · two accounts isolated · no account context (raises instead of leaking). Wardrobes of 3/3/2 up to 100/100/30 garments return 4 distinct outfits in under 100 ms.

### Defects found and fixed

* **D1 — misleading empty state.** With every piece in the laundry, the message said "Add shoes and a top and a bottom…", implying garments were missing. Now `engine.diagnose()` reports `none_available` and says the pieces are in the laundry.
* **D2 — no explanation or next steps.** `GET /api/outfits/generate` now returns `diagnosis` (`code`, `message`, per-slot `counts`, `unavailable`, `missing`, `next_steps`) and the Style Me empty state renders it, with a fallback for responses that lack it and for server errors.

### Why the owner saw "nothing" — hypotheses (NOT confirmed)

The engine returns zero outfits **by design** unless there are *available* shoes **and** (a top and a bottom, or a dress). Each of these now produces a specific explanation instead of a bare sentence.
* H1: no available shoes in the wardrobe.
* H2: garments filed under categories whose slot is bag/accessory.
* H3: every combination rejected ("Not for me" suppresses an exact combination for 14 days) or excluded; likely with small wardrobes.
* H4: an exception in a code path or data shape not covered here. Would show "That didn't load", not an empty list.

**To close this issue:** run `./scripts/test.sh` and `tests/test_style_me_api.py` where FastAPI and argon2 install, then reproduce with the owner's real wardrobe data (or an export from Settings → Export data).

## ISS-002 · Full test environment could not be built

**Status: BLOCKED.** `pypi.org` is denied by the session's egress policy (HTTP 403 on CONNECT; direct DNS also fails), so `fastapi` and `argon2-cffi` could not be installed and `main.py`/`auth.py` cannot be imported. Nothing was routed around.

Partial workaround that needs no network: Starlette, Pydantic, Pillow, pytest and Playwright/Chromium were already on the machine, and httpx 0.28.1 + httpcore 1.0.9 were taken from the image's local uv cache (read-only, no import hooks found). `scripts/test_offline.sh` runs the 44 tests that need only those.

**Not run:** `tests/test_api.py`, `test_auth.py`, `test_v2.py`, `test_stylist.py`, `tests/test_style_me_api.py` (HTTP-level Style Me tests, written but never executed), the `client`-based test in `test_branding.py`, `tests/frontend/e2e.mjs`, and the accessibility audits. The v0.4.0 docs report 96 backend and 80 browser checks passing; those numbers come from the previous author's environment and were **not reproduced** here.

## ISS-003 · Push to GitHub refused

**Status: BLOCKED.** The Claude GitHub App is not installed for `mouryadusi/oftly` (HTTP 403 on push). Work is committed locally on `fix/v0.5.0-style-me-responsive`. See `HANDOVER.md`-style instructions given in the session; a `git am` patch series is the no-access alternative.

## ISS-004 · Favourite colour has a light influence on ranking

**Status: OBSERVATION (design decision, unchanged).** `preference` has weight 10 of 100, colour harmony 40. A favourite-colour outfit is surfaced, scored and explained, but a harmonious neutral outfit can still rank first. `tests/test_style_me_engine.py` documents this behaviour. Revisit the weights if owners expect favourites to dominate.

## ISS-005 · Repository contains two apps

**Status: OBSERVATION.** The repository root holds an older single-user prototype from before the rename (`backend/`, `frontend/`, `tests/`); `oftly-app/` is v0.4.0. All work targets `oftly-app/`. Archive or remove the root prototype once the owner agrees.

## ISS-006 · Branding guard tripped by my own documentation

**Status: PASS (fixed and re-verified).** `tests/test_branding.py::test_no_trace_of_the_old_name` failed because `docs/ISSUES.md` named the pre-rename app. Found by running the offline subset; the document was reworded (the test was not changed). Re-run: passes.

## ISS-007 · Possible overlap of fixed controls on small screens

**Status: PASS (checked, no defect).** `tests/frontend/responsive_audit.py` measures bottom-bar/add-button overlap and whether the last content is hidden under the bottom bar at 13 widths on every page: 0 occurrences. The earlier overlap was a tall-element-capture artefact.

## ISS-008 · Uncommitted work found in the working tree

**Status: RESOLVED (reviewed and committed).** At the start of this round the working tree held changes not made in this conversation: `backend/app/service.py`, a thinner `main.py`, an `app.js` tweak, `tests/test_style_me_service.py`, `tests/test_style_me_api.py`, `tests/frontend/style_me_ui_mock.py`. They were reviewed rather than trusted: the moved functions in `service.py` are AST-identical to the originals in the committed `main.py`; no undefined names; all executable tests above pass.

## ISS-009 · Help, Privacy, Terms, Community and Get-the-app links crashed (found in v0.4.0)

**Status: FIXED, verified in Chromium.** The router sent these routes to `pageInfo()`, which did not exist, so they showed the error screen. Implemented in `frontend/pages.js` and `frontend/content.js`; `pages_check.py` (108 checks) covers them.

## ISS-010 · `hidden` ignored by `.btn`

**Status: FIXED.** `.btn{display:inline-flex}` overrode the `hidden` attribute, so the install button showed when it should not. Global `[hidden]{display:none!important}`.

## ISS-011 · Planner overflowed at 1280 px; small footer and button tap targets

**Status: FIXED, verified.** The 7-day grid overflowed by 149 px because of select min-content width; footer links were 22 px high and `.btn.sm` 36 px on touch screens. Found by the responsive audit, fixed in `styles.css`.

## ISS-012 · Audit log survives account deletion

**Status: OPEN (limitation, documented).** Audit rows (user id, IP, event) remain after deletion and never expire. Needs a retention decision (`LEGAL_REVIEW.md`).

## ISS-013 · Service worker and offline limits

**Status: LIMITATION.** Offline, only the app shell opens; no wardrobe data is cached by design (privacy). Verified in Chromium only, not iOS Safari.

## ISS-014 · No native iOS/Android project

**Status: NOT DONE (blocked).** npm and Xcode/Android SDK unavailable; no unbuilt skeleton shipped. See `IOS_PREPARATION.md`, `ANDROID_READINESS.md`.

## ISS-015 · Community not implemented

**Status: NOT DONE by design.** See `COMMUNITY_IMPLEMENTATION.md`.

## ISS-016 · Legal texts unreviewed

**Status: OPEN.** See `LEGAL_REVIEW.md`. Governing law, liability, children, retention and contact must be completed by the operator and a lawyer.

## ISS-017 · Product import returned success but no usable data (second brief, item 2)

**Status: FIXED and tested on hand-written pages; NOT verified on real shops.** Seven root causes are listed in `IMPORTER.md`. Rebuilt as a multi-source extractor with confidence, conflict handling, field-level feedback, safe fetching and honest failure. 60 extractor/fetcher tests, 42 browser checks (mutation-checked: removing the "keep typed values" rule is caught). The live OFTLY site and real retailers were unreachable from the build environment, so behaviour on any real shop is unproven.

## ISS-018 · Importer: no JavaScript rendering, no OCR

**Status: NOT DONE (deliberate).** Reported to the user when a page needs JavaScript. See `IMPORTER.md`.

## ISS-019 · VEYA has no licence file

**Status: OPEN, blocks commercial distribution.** Not bundled in the ZIP. See `VEYA_INTEGRATION.md`.

## ISS-020 · Suggestion adapter silently dropped every VEYA suggestion

**Status: FIXED.** Wrong attribute name (`field` vs `attribute`), hidden by a broad `except`. Found by the real-VEYA test, not by the fake. The broad `except` stays (a failing optional service must not break import) but a test now exercises the real object.

## ISS-021 · Branding guard had to learn about the VEYA engine

**Status: RESOLVED, deliberate test change.** `tests/test_branding.py` forbade the old product name everywhere. VEYA Intelligence is a separate engine the owner asked to integrate, so its name is now permitted only in a named list of integration/doc files; elsewhere the guard is unchanged.

## ISS-022 · Written but never executed

**Status: OPEN.** `tests/test_api.py::test_import_is_rate_limited_per_account` and the changed `test_import_parses_metadata` (new `fetch` signature, 400x300 image), plus the `/api/insights` `gaps`/`duplicates` and `/api/import-url` `possible_duplicates` wiring in `main.py`, could not be run (FastAPI unavailable). `main.py` compiles; the logic they call is covered below the HTTP layer.

## ISS-023 · Native app packaging and store requirements not done

**Status: NOT DONE.** See `IOS_PREPARATION.md` and `ANDROID_READINESS.md`; recommended strategy and prerequisites are there. Nothing is claimed ready for submission.

## ISS-024 · No licensed fashion photography (2.0)

**Status: OPEN, launch blocker for the intended experience.** Discover uses composed palette visuals. Needs licensed/commissioned imagery.

## ISS-025 · 2.0 HTTP routes never executed against FastAPI

**Status: OPEN.** `/api/editorial`, `/api/items/{id}/styling`, `/api/inspiration*`, `/api/collections*`, `/api/stylist`, `/api/faceoff*`, `/api/style-memory` are in `main.py`; their logic is tested without HTTP (`test_inspiration_styling.py`, executed) and through a replica in the browser mock. `tests/test_v2_api.py` was written but NOT executed. Run `./scripts/test.sh`.

## ISS-026 · No shopping/product recommendations, no visual search, no language-model stylist

**Status: NOT DONE (deliberate).** No verified product source, no image-understanding service configured, no model. The UI does not pretend otherwise.

## ISS-027 · Display font deviates from the brief

**Status: ACCEPTED.** Fraunces instead of Instrument Serif/Cormorant (not available offline).

## ISS-028 · Reference websites and Apple's guidelines page not reachable

**Status: NOT VERIFIED.** The sandbox blocked them. App Store guideline compliance must be checked against Apple's current text by the owner.

## ISS-029 · Layout bug found and fixed during 2.0 browser testing

The look panel's two-column layout overrode the mobile single-column rule, overlapping a piece's Replace button with another piece's note. Found by `style_me_actions.py`; fixed in `v2.css`.

## ISS-030 · Real-server tests never executed; stale puppeteer e2e
Authoring sandbox could not install FastAPI/uvicorn/argon2, so `test_api.py`, `test_auth.py`, `test_v2.py`, `test_v2_api.py` and the new `e2e_real.py` are unexecuted. `tests/frontend/e2e.mjs` targets removed 0.5 UI elements and is stale. **Blocker for launch:** run `./scripts/test.sh` and `./scripts/e2e_real.sh` and fix what they find.

## ISS-031 · Stub harness limits
`tests/handler_harness.py` replaces FastAPI/argon2 (insecure test-only hash) to call route functions directly. It proves handler logic, not routing, auth, CSRF or serialization.

## ISS-032 · Dependencies unpinned; no lock file
`requirements.txt` uses `>=`. Generate and commit a lock after a real install, and run `pip-audit`.

## ISS-033 · Photography absent; Discover is compositions only
See docs/PHOTOGRAPHY.md. Needs licensed images registered in frontend/photos.js. The photo code path is browser-tested with a generated test image only.

## ISS-034 · Design pass limits
See 'Not done / limits' in docs/DESIGN_SYSTEM.md.

## ISS-035 · Clothing recognition accuracy unverified; no model shipped
See docs/RECOGNITION.md. The plug-in path is tested with a synthetic colour model only. Folded/crushed/bed/hanging/multi-item recognition has not been evaluated on any real photo set.

## ISS-036 · Swipe picker tested with emulated input only
`tests/frontend/cats_ui.py` uses Chromium wheel/click/keyboard emulation. Real touch swipes on iOS Safari and Android Chrome have not been tried.

## ISS-037 · OFTLY 3.0 brief only partly delivered
Delivered: recommendation fallback and empty-state fix, opening headlines, philosophy line. NOT built: Wall-of-Portfolios-style full visual redesign, per-outfit editorial layouts and full-bleed compositions, Outfit Playground, Style Journal, Style Experiments, Personal Style Profile visualisation, page transitions beyond the existing motion system, swipeable garment gestures on outfits, optional accessories/palette block per outfit as a distinct section. Outfit quality (ranking) has been verified only by unit tests on synthetic wardrobes, not by real users or real photos.

## ISS-038 · Suggested additions are generic
Suggested pieces ("white sneakers", "dark denim") come from a small colour/formality rule table, not from a catalogue or shopping data. They are ideas only and carry no links.

## ISS-039 · Real server still not run here
The Not Found bug was found by reading the route table and proved with Starlette. FastAPI cannot be installed in this sandbox, so the fixed `main.py` has not been started as a server and no request has hit the real `/api/editorial`. Run `scripts/e2e_real.sh` on a machine with the dependencies (or redeploy and open Today) to confirm.

## ISS-040 · Outfit photographs on Today not verified with real photos
Today builds outfit tiles from each item's stored photo, but the mock API tests use items without photos, so photo rendering of real uploads on Today was not re-tested in this pass.


## ISS-041 · Outfit Extractor not built
The brief asks for generated studio product images on magenta/orange with chroma-key. That needs an image-generation model, which this project does not ship and this sandbox does not have. Cropping the original photo would break the brief ("never return the original photographs"), so nothing was built and no feature is claimed. Segmentation without generation (cut-outs from the photo) is possible with an operator-supplied model; see docs/RECOGNITION.md for the existing optional model slot.

## ISS-042 · No real shopping data
Complete the Look shows counts from the user's own wardrobe and opens a Google Shopping search in a new tab. There are no brands, prices, ratings, stock, cart or purchase, because no product feed or licence exists. "Save for later" stores a plain note in this browser (localStorage) only. Add to Cart / Steve Madden-style product cards would need a real affiliate or retailer API.

## ISS-043 · Occasion cards are illustrations, not photographs
No licensed photographs are bundled. The six cards use a plain colour field with an icon and a dark label bar. Real photos need licensed images supplied by the operator.

## ISS-044 · Palette and type only partly applied
The new palette applies to the light theme only; dark theme is unchanged. Playfair Display / SF Pro are used only if installed on the device (system stack fallback; no fonts bundled, none downloaded). Not checked on a real iPhone.

## ISS-045 · Profile fields are stored, not used for scoring
Body type, clothing size, shoe size and silhouettes are saved and displayed. The engine does not use them yet. Style preference and favourite colours already feed the engine. The UI says so.

## ISS-046 · Brief 4 not verified on a running FastAPI server
Same limit as ISS-039: tests use real SQLite, engine and handlers behind a Playwright-routed stand-in, not uvicorn.


## ISS-047 · Outfit Extractor: no model shipped, no generation step
The extractor works only when the operator supplies a segmentation ONNX model and labels file (docs/EXTRACTOR.md). Without one it reports that and extracts nothing. The brief's "generate a studio product image on magenta/orange, then chroma-key" step is not built (no image-generation model), so items are cut-outs of the photographed pixels: no re-posing, no reconstruction of hidden parts, no studio relighting. Completes ISS-041 only partly.

## ISS-048 · Extractor acceptance tests A to E not run on real photos
Run only with a synthetic colour segmenter and flat-colour test images. Recognition quality on real photos (including watches, rings, belts, which many parsing models do not label), mask quality at garment edges, and behaviour on a running FastAPI server are unverified.

## ISS-049 · Extraction runs in the request
Each photo is processed inside the HTTP request (thread pool) and the page shows progress per photo, not per stage; the per-stage list is shown afterwards from the server's real timings. Large models on slow hosts may hit the 60 s browser timeout; a background job queue is not built.


## ISS-050 · Partial outfits are still offered for two-piece wardrobes
Decision to confirm: with at least two available garments that cannot make a complete outfit (for example a top and shoes, or a top and a bottom without shoes) the app still shows an outfit marked incomplete, with `missing` and suggested (not owned) additions. It never does this for a single garment. If you want complete outfits only, pass the missing-pieces diagnosis to the UI instead of fallback outfits (one condition in `service.style_me`).

## ISS-051 · Rejections expire after 14 days
`engine.learn` re-allows an exact combination 14 days after "Not for me" (documented behaviour). Within 14 days it is never shown again. Change the window in `engine.learn` if "never" is wanted.

## ISS-052 · HTTP-level validation not run
FastAPI enforces the declared bounds (`unworn_days`, `palette`, `min_formality`, `page`, `page_size`) with 422 responses; the sandbox has no FastAPI, so only the function logic and the declared constraints are tested. `tests/test_api.py` was updated (not run).

## ISS-053 · Outfit logging needs an operator-supplied model
No clothing-segmentation model is shipped. Without `OFTLY_SEGMENTER_MODEL`/`OFTLY_SEGMENTER_LABELS` the Log page says recognition is unavailable and logs nothing. Tests use a synthetic colour segmenter, so they prove the plumbing, not recognition of real clothing. Not verified with any real model or real photos.

## ISS-054 · Matching is by cut-out fingerprint, not by what the garment is
A garment is matched automatically only when its cut-out is visually close to a saved cut-out of the same type. Colour alone never merges two garments: a similar-coloured piece (or one added by hand, with no fingerprint) is put to the person to confirm. Re-wearing a manually added item will therefore usually ask once. Different lighting/angle can push a re-worn garment from "matched" to "please confirm"; it never silently creates a duplicate in that case unless the person chooses "new". Thresholds were set from synthetic images only.

## ISS-055 · Recognised attributes are limited
Category, primary/secondary colour and solid-vs-patterned only. Brand, material, fit, style and fine pattern are not detected and are not invented. Partly visible garments (cut by the photo edge or thin) are never added without confirmation, and hidden garments are not assumed.

## ISS-056 · Not verified on a real server or device
The logger routes were run through the FastAPI stand-in (route functions called directly) and a mock API in headless Chromium. HTTP routing, multipart parsing, CSRF/auth middleware, rate limiting and phone-camera capture were not run. Closets over 500 items can only add/replace from the first 500 in the correction pickers.

## ISS-057 · Colour-pair learning is statistical, not taste understanding
Learned only from this person's wear/like/reject signals, by colour name (not shade, fabric or shape), and only for garments that have a recorded colour. With little history nothing changes (by design). Occasion-specific and "felt confident" preferences are not learned because no such signal is captured. Thresholds are untuned on real usage.

## ISS-058 · App Store release is not possible from this environment
No iOS build was produced or tested; no Apple account, Xcode, production hosting, or real recognition model exists here. See docs/FINAL_MISSION_STATUS.md and IOS_PREPARATION.md.


## ISS-059 · Proxy and IP handling not verified on real infrastructure
`OFTLY_TRUSTED_PROXIES` logic is unit-tested only. A wrong setting lets clients spoof addresses and dodge rate limits, or collapses everyone to the proxy's address. Test behind your real proxy. Infrastructure logs outside the app are the operator's to configure (docs/PRIVACY.md).

## ISS-060 · No independent security audit
Automated tests are not an audit. The HTTP-level suites (auth, CSRF, headers, isolation over HTTP) were not executed in the authoring sandbox. Run `./scripts/test.sh` and commission a review before public release.

## ISS-061 · Single-node SQLite, in-memory rate limiter, no pooling
One file per account, short-lived connections, no replication. The rate limiter is per process, so several instances would each count separately. No load or soak test has been run; only a coarse listing-speed guard exists.

## ISS-062 · Teen accounts have no extra restrictions
The 13 to 17 band is stored but changes no behaviour. Legal applicability of children's-privacy rules is for the operator to decide.

## ISS-063 · Alert webhook untested against a real service
Delivery is logic-tested with a stub only. No monitoring dashboard ships; logs are JSON on stdout.

## ISS-064 · No waitlist, no marketing email
Nothing to unsubscribe from. If one is added it needs consent records and unsubscribe first.

## ISS-065 · Database least privilege is operating-system level only
SQLite has no roles. Run unprivileged with a 700 data folder.


## ISS-066 · iOS app never built
The SwiftUI source in ios/ has not been compiled or run; see docs/UNRESOLVED_ISSUES.md.
