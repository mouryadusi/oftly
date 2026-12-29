# OFTLY: Your Wardrobe. Reimagined.

OFTLY is a private digital wardrobe and outfit planner: add the clothes you own, get outfit suggestions explained piece by piece, plan what to wear, and (optionally) upload an outfit photo so the app reads the garments, colours and patterns and builds the outfit for you.

## Status (read this first)
**IMPLEMENTATION COMPLETE: VALIDATION PENDING. Not App Store ready. AI recognition is NOT operational and has never run on a real photograph.**
- Works and is covered by executed tests: backend API, accounts, wardrobe, styling engine, outfit logging, batch photo-to-draft flow with a synthetic model, web app (see `BUILD_AND_TEST_REPORT.md`).
- Written but never compiled or run: parts of the iOS app added after the last Mac test run (the outfit read card, automatic outfit and wear, pattern fields).
- Not done: real-model recognition and its evaluation (`RECOGNITION_EVALUATION_REPORT.md`), archive/signing/TestFlight, live deployment, model-licence clearance (`MODEL_LICENCES.md`).

## Where things are
| What | Where |
|---|---|
| Backend (FastAPI, per-account SQLite) | `backend/app/` |
| Web app (hash-routed SPA) | `frontend/` |
| iOS app (SwiftUI, XcodeGen) | `ios/` (`project.yml`) |
| Recognition (detector, segmenter, classifier, outfit read) | `backend/app/outfit_extract.py`, `detector_*.py`, `recognise.py`, `outfit_read.py` |
| Evaluation harness and ground truth | `evaluation/`, `scripts/eval_real_photos.py` |
| Tests | `tests/`, `ios/OFTLYTests`, `ios/OFTLYUITests`, `scripts/web_flows.py` |
| Docs | `docs/` (index: `docs/ARCHITECTURE.md`, `docs/API_DOCUMENTATION.md`, `docs/DATABASE.md`, `docs/TROUBLESHOOTING.md`, `docs/release/`) |
| Commercial/privacy findings | `docs/COMMERCIAL_AND_PRIVACY_FINDINGS.md` |
| Release documents | `BUILD_AND_TEST_REPORT.md`, `RECOGNITION_EVALUATION_REPORT.md`, `MODEL_LICENCES.md`, `DEPLOYMENT_GUIDE.md`, `GITHUB_RELEASE.md`, `CHANGELOG.md` |

## Quick start on a Mac
```bash
chmod +x scripts/*.sh && ./scripts/start.sh      # .venv, dependencies, http://127.0.0.1:8000
cd ios && brew install xcodegen && xcodegen generate && open OFTLY.xcodeproj
```
Create an account on the sign-in screen (12+ character password). Data is stored in `./data/` (never in Git).

## Tests
On a Mac, `bash scripts/mac_finish.sh` runs every verification step and packs the logs (never run yet; see `BUILD_AND_TEST_REPORT.md`).
```bash
PYTHONPATH=<stubs if FastAPI is not installed> ./scripts/test_offline.sh   # backend suite as run for this release
./scripts/test.sh                       # full backend suite with FastAPI installed
python3 scripts/web_flows.py            # web interaction suite (Playwright + Chromium, mocked API)
python3 scripts/validate_ios_project.py # static iOS checks (NOT a compile)
```
Xcode: `xcodebuild test -project ios/OFTLY.xcodeproj -scheme OFTLY -destination 'platform=iOS Simulator,id=<id>'`. The seven account UI tests need `TEST_RUNNER_OFTLY_UI_EMAIL`, `..._PASSWORD`, `..._BASE` (and the `DELETE` pair for the deletion test); see `BUILD_AND_TEST_REPORT.md`.

## Configuration
All optional; see `.env.example` and `docs/ENVIRONMENT_VARIABLES.md`. No API keys are needed. The Gemini free tier must not process private photos; it is not used for them.

## Operator tools
```bash
cd backend
../.venv/bin/python -m app.admin list-users
../.venv/bin/python -m app.admin reset-link friend@example.com    # helps a tester when email isn't configured
../.venv/bin/python -m app.admin new-invite
../.venv/bin/python -m app.admin delete-user friend@example.com   # removes the account and all its data
```

## Privacy in one paragraph
Each account's wardrobe, photos and preferences are stored in that account's own folder and are only served to that signed-in account. Photos are re-encoded and stripped of location data, and are never sent to any AI service. Weather is off by default and sends only a place name to Open-Meteo when you turn it on. No analytics or ads. Account deletion removes everything immediately. The privacy policy and terms inside the app are **drafts** that need legal review.

## Features
Wardrobe with photos, filters and one-click quick filters · outfit generator with explainable scores (colour, formality, occasion, climate, taste, variety) · piece swapping · saved outfits, wear history and planner · destination and day weather planning (optional, never invented) · insights and wardrobe map · learning from your feedback · accessibility panel with presets for vision, colour vision, reading, movement and comfort · optional local intelligence integration (`docs/INTELLIGENCE_CONTRACT.md`, disabled by default).

## Help, legal pages, Community, Get the app
All text lives in `frontend/content.js` (edit there; rendered by `frontend/pages.js`). Privacy and Terms are drafts that need legal review (`docs/LEGAL_REVIEW.md`). Community is not built (`docs/COMMUNITY_IMPLEMENTATION.md`). Store apps do not exist; add real URLs to `stores` in `content.js` later (`docs/GET_THE_APP.md`). No native iOS/Android project is included (`docs/IOS_PREPARATION.md`, `docs/ANDROID_READINESS.md`).

## Known limitations
The HTTP/auth test suites and the real server could not be run in the build environment (no PyPI/npm access), so v0.5.0 has **not** been started end to end by its author: run `./scripts/test.sh` and try the app first. Responsive checks are Chromium emulation, not physical devices. The audit log keeps only keyed IP tags and is pruned after 90 days. See `docs/ISSUES.md`.

## Documentation
Release: `docs/RELEASE_GATE.md`, `docs/UNRESOLVED_ISSUES.md`, `docs/SECURITY_AUDIT_4_0.md`, `docs/PRIVACY_COMPLIANCE.md`, `docs/RECOGNITION_REPORT.md`, `docs/DEVICE_TESTING_REPORT.md`, `docs/PRODUCTION_DEPLOYMENT.md`, `docs/TESTFLIGHT.md`, `docs/APP_STORE_LISTING.md`, `docs/APP_REVIEW_NOTES.md`, `deploy/production.env.template`.
Start with `docs/ARCHITECTURE.md`, `docs/SECURITY.md`, `docs/PRIVACY.md`, `docs/API_DOCUMENTATION.md`, `docs/DATABASE_SCHEMA.md`, `docs/DEPLOYMENT.md`, `docs/ENVIRONMENT_VARIABLES.md`, `docs/BACKUP_AND_RECOVERY.md`, `docs/INCIDENT_RESPONSE.md`, `docs/TESTING.md`, `docs/IOS_BUILD_GUIDE.md`, `docs/APP_STORE_SUBMISSION_CHECKLIST.md`, `CHANGELOG.md`. API, database and environment docs are generated from the code (`python3 scripts/gen_docs.py`). Older notes follow:
`docs/PROJECT_STATUS.md` · `docs/ISSUES.md` · `docs/QA_REPORT.md` · `docs/RELEASE_CHECKLIST.md` ·
`docs/SECURITY_REPORT.md` · `docs/ARCHITECTURE.md` · `docs/ONBOARDING_AND_ACCESSIBILITY.md` · `docs/IPHONE_TESTING.md` · `docs/BETA_TESTING.md` · `docs/LAUNCH_CHECKLIST.md` · `docs/TEST_RESULTS.md` · `docs/CHANGELOG.md` · `docs/HANDOVER_LOG.md` · `docs/INTELLIGENCE_CONTRACT.md` · `docs/DATASET_PLAN.md` (datasets/models: nothing downloaded or trained).

Fonts (Fraunces, Instrument Sans, Atkinson Hyperlegible) are bundled under the SIL Open Font License (`frontend/fonts/`).
