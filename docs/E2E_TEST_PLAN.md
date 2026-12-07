# End-to-end test plan and execution record (2026-12-07)

Legend: **PASS** executed and passed · **FAIL** executed and failed · **BLOCKED** cannot run here (missing tool, credential or infrastructure) · **NOT TESTED** not attempted.
Rule: code existing, a static check, or a stand-in never counts as PASS. The sandbox has **no** Xcode/XcodeGen/Swift, **no** FastAPI/httpx/argon2 (PyPI unreachable; not bypassed), **no** torch/model weights, and **cannot reach** `oftly.onrender.com` (probed again 2026-12-07).

## Execution record for this sandbox
| # | Area | Result | Evidence |
|---|---|---|---|
| 1 | XcodeGen project generation, iOS compile (all Swift) | **BLOCKED** | `xcodegen`, `xcodebuild`, `swift` not installed (Linux). The Swift has never been compiled; expect compile errors on the first Mac build |
| 2 | Backend tests with REAL dependencies | **BLOCKED** | `fastapi`, `httpx`, `argon2` missing. Run without any stand-in (`pytest --noconftest`): 223 passed, 1 failed, 34 collection/setup errors. All 35 are `ModuleNotFoundError` for fastapi/httpx (the one failure, `test_classify::test_unconfirmed_uncertain_draft_cannot_be_saved`, is the `httpx` import, not a logic error). Earlier "610 passed" used a stand-in `httpx` and direct route-function calls: **not real verification** |
| 2b | Pure-logic backend tests (no web stack needed) | **PASS** (223) | executed, real code paths, no stand-ins |
| 3 | Every API endpoint over real HTTP | **BLOCKED** | no server can start. `scripts/http_smoke.py` written, **never run** |
| 4 | Register / login / session persistence / logout / account deletion over HTTP | **BLOCKED** | same; covered by the smoke script (`--keep` / `--verify` for the restart test) |
| 5 | Add / edit / delete / refresh wardrobe | **BLOCKED** (backend: smoke script; iOS: Mac) | not executed |
| 6 | Multi-photo upload, camera, photo library | **BLOCKED** | camera/library need a device; batch API needs a server |
| 7 | AI detection, segmentation, classification, colour with real weights | **BLOCKED** | no torch/weights. Colour extraction on synthetic pixels has unit tests (PASS as logic only; not "real photos") |
| 8 | Draft review, correction, confirmation, save | **BLOCKED** over HTTP/iOS | logic covered by route-function tests that need the stand-in: not counted |
| 9 | Discover, collections, logging, stylist | **BLOCKED** | needs server / device |
| 10 | Accessibility, animations, navigation, buttons | **NOT TESTED** | needs a device or simulator |
| 11 | Privacy, isolation, security over HTTP | **BLOCKED** | smoke script covers cross-account access; not run |
| 12 | Render deployment and persistent storage | **BLOCKED** | host unreachable from here; owner must check Render > Disks |

## Run on your Mac (commands only; expected results are listed after, never part of a command)
1. Toolchain: `brew install xcodegen` then `xcodebuild -version`
2. Get the code: use the ZIP or branch `ios/web-parity`. Then: `cd oftly/ios` and `./make_project.sh`
3. Compile (record EVERY error, send me the text): `xcodebuild build -project OFTLY.xcodeproj -scheme OFTLY -destination 'generic/platform=iOS Simulator' 2>&1 | tee build.log`
4. Unit tests: `xcodebuild test -project OFTLY.xcodeproj -scheme OFTLY -destination 'platform=iOS Simulator,name=iPhone 15' 2>&1 | tee test.log`
5. Backend with real dependencies: `cd ../` then `python3 -m venv .venv`, `source .venv/bin/activate`, `pip install -r requirements.txt -r requirements-dev.txt`, `python3 -m pytest -q 2>&1 | tee backend_tests.log`
6. Start a server on a temporary data folder: `OFTLY_DATA="$(mktemp -d)" uvicorn app.main:app --app-dir backend --port 8000` (use the settings in `docs/ENVIRONMENT_VARIABLES.md` if it refuses to start)
7. HTTP smoke test, in a second terminal: `python3 scripts/http_smoke.py http://127.0.0.1:8000 2>&1 | tee smoke.log`
8. Persistence test: `python3 scripts/http_smoke.py http://127.0.0.1:8000 --keep a.json`, stop and restart the server with the SAME data folder, then `python3 scripts/http_smoke.py http://127.0.0.1:8000 --verify a.json`
9. Real models (after installing torch/transformers/sam2 from an authorised source and placing weights locally): `python3 scripts/smoke_detector.py path/to/photo.jpg`, then `python3 scripts/eval_detection.py` on a labelled set
10. Device checks (iPhone, not simulator): camera permission, photo-library multi-select, Choose Photos / Take Photo legibility, VoiceOver on Home/Closet/Add, Dynamic Type largest size, Reduce Motion on, every button tapped once, airplane-mode and sleeping-server behaviour
11. Render: Dashboard > your service > Disks (a disk must be mounted at the path in `OFTLY_DATA`); then run step 7 against the live URL, and `--keep`/`--verify` around a manual "Restart service"
12. Release: `./scripts/ios_verify.sh` (writes `ios_verify_report.txt`), then archive per `docs/APP_STORE_RELEASE.md`

Send me `build.log`, `test.log`, `backend_tests.log`, `smoke.log` (or their failures) and I will fix what they show and update this table with real results.
