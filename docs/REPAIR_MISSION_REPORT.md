# Repair mission: status per issue (branch `ios/web-parity`, checkpoint tag `checkpoint-before-repair-mission` = 6512d3e)

Labels: DONE = implemented, with the evidence named; PARTIAL; BLOCKED = needs owner input or a Mac/dependencies; NOT TESTED = written, never run. Nothing below was compiled or run on iOS; no HTTP-level backend test could run (no FastAPI/httpx/argon2 here).

| # | Issue | Status | What was done / what remains |
|---|---|---|---|
| 1 | Data disappears | **PARTIAL** | Server storage was already per-account SQLite and logout never deletes data (tests exist). Most likely root cause on the live site: **no persistent disk** (hosted container filesystem is wiped on deploy/restart). Added detection: startup log `storage=… accounts=N`, loud warning, `OFTLY_REQUIRE_PERSISTENT_STORAGE`, `deploy/render.example.yaml`, `docs/DEPLOYMENT.md` §5. 6 offline tests PASS. **Owner must check the Render disk**; I could not inspect the live service |
| 2 | Session not remembered | **DONE (NOT TESTED on device)** | Root cause in the app: *any* error while restoring the session (cold/slow server) meant "signed out". Now only a 401 signs out; otherwise a "Can't reach OFTLY" retry screen keeps the cookies. Session cookie mirrored into the Keychain (`SessionVault`), restored if the cookie jar loses it; no round trip when never signed in. Server uses opaque sliding sessions, so there is no refresh-token rotation |
| 3 | Apple / Google / phone / email verification | **BLOCKED** | Needs owner provider accounts and cannot be verified here; no fake buttons. `docs/AUTH_PROVIDERS.md` has the exact requirements. Email+password works |
| 4 | Password field | **DONE (NOT TESTED)** | Show/hide, confirm password, rules text, inline errors (`AuthValidation`, 9 unit tests written). Argon2id on server already |
| 5 | Slow startup | **PARTIAL** | Removed the launch round trip for never-signed-in users, parallelised Today's requests, "waking up" message after 4 s. **No timings were measured** (no device, no live access). The 45 s request timeout and retries accommodate a sleeping host |
| 6 | "That didn't load… reading the server's reply" | **DONE (NOT TESTED)** | That text is the JSON-decode failure. Causes addressed: closet model required many fields (one null broke the list) → tolerant decoding; HTML "starting up" pages answered with 200 → detected as `starting`, retried; timeouts reported as slow, not offline; decode failures are logged with the failing field. 12 network/decoding tests written |
| 7 | Full-outfit recognition | **BLOCKED (architecture done)** | Segmentation + classification pipeline and review UI exist; **no licensed model is configured**, so nothing is detected. Not simulated |
| 8 | Colour accuracy | **DONE (synthetic tests only)** | Garment-region, perceptual colour naming with confidence and "uncertain + alternatives" (`colour.py`; 37 tests PASS). Real-photo accuracy NOT MEASURED (`scripts/eval_colour.py` is how) |
| 9 | Confirmation UI | **DONE (NOT TESTED)** | "We found these items in your outfit!", Are these correct?, correct/remove each, add a missing item, undo all. **Updated 2026-12-04:** detections are now unsaved drafts (`POST /api/extract?stage=true`); only items the person confirms (`/api/extract/confirm`, with name/category/colour corrections) become closet rows; the rest are discarded (`/api/extract/discard`, and automatically after 24 h). 6 new backend tests PASS (draft not in closet, partial confirm with corrections, replay/garbage tokens, cross-account, purge, duplicate photo); 2 iOS decoding tests written, NOT RUN |
| 10 | Actual recognition model | **BLOCKED** | See `docs/RECOGNITION_MODEL_EVALUATION.md` and `docs/EXTRACTOR.md`. Needs a licensed model file and an evaluation set |
| 11 | Auto category from links | **DONE** | Importer already inferred categories; outerwear and accessories (jackets, coats, ties, scarves, hats…) were missing and are added (20 cases PASS). One outdated assertion corrected with its reason in the test file |
| 12 | Common garment model | **PARTIAL** | Both paths already create the same `ItemIn` record server-side. Not re-architected; verified only by reading |
| 13 | Full-outfit photo handling | **BLOCKED** | Same as 7 |
| 14–15 | Greeting + style question | **DONE (NOT TESTED)** | "Good Morning/Afternoon/Evening/Night, Name!" from local time, rotating question; boundary tests written. No "User" fallback |
| 16–17 | Navigation/icons, simplification | **PARTIAL** | Colour names, Simple view, accessibility entry points; no wholesale redesign was attempted and none can be judged without a device |
| 18–19 | Privacy / Terms drafts | **DONE (web) — owner review needed** | The unfinished "Draft… not yet reviewed by a lawyer" banner is removed; pages already describe actual behaviour; version/date bumped; first-name collection stated. **Not reviewed by a lawyer**, and no company/legal-entity details were invented: the owner should have counsel review before launch |
| 20 | First name mandatory | **DONE** | Server 422 "Please enter your first name." (3 new tests + justified updates to 3 existing tests that registered without a name), web form, iOS form |

Backend offline suite at this commit: see `docs/reports/`. Remaining owner actions are in `docs/FINAL_VERIFICATION_REPORT.md`.


## 2026-12-04 addendum: AI architecture
Self-hosted detector+segmenter slot, measurement harness and claims gate added; Gemini restricted to a development probe. Details, licence reads and decisions: `docs/AI_LICENCES_AND_EVALUATION.md`. Recognition remains BLOCKED on real weights and a labelled evaluation set; no accuracy has been measured.
