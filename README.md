# OFTLY: Your Wardrobe. Reimagined.

OFTLY is a private digital wardrobe and outfit planner: add the clothes you own, get outfit suggestions explained piece by piece, and plan what to wear (optionally around destination weather). Style more, buy less.

**Status: OFTLY 4.0 release candidate source. NOT submitted and NOT verified for the App Store.** `ios/` holds a SwiftUI app written against the existing API, but it has never been compiled or run (no Xcode in the authoring environment) and no signed build exists. See `docs/RELEASE_GATE.md` for every item's status and `docs/UNRESOLVED_ISSUES.md` for what is open. No penetration test has been done.

> **5.0:** digital wardrobe (Clothes stand, Shoe rack, Accessories, Hanger view). See docs/WARDROBE_5_0.md and docs/RELEASE_GATE_5_0.md. Not store-ready: the iOS app has never been compiled.

## Quick start on a Mac (local, beginner steps)
```bash
cd ~/Downloads/oftly-app            # the unzipped folder
chmod +x scripts/*.sh
./scripts/start.sh                  # creates .venv, installs dependencies, starts OFTLY, opens http://127.0.0.1:8000
```
Create an account on the sign-in screen (email + password of 12+ characters). Your first sign-in starts the walkthrough. Stop with **Ctrl+C**. Accounts and photos are stored in `./data/` (never in Git).

## Test on your iPhone and with friends
Read **`docs/IPHONE_TESTING.md`** (step by step) and **`docs/BETA_TESTING.md`** (invites, feedback form, device checklist). Short version: `brew install cloudflared`, then `./scripts/beta.sh` prints an HTTPS link and an invite code; open the link in Safari and *Add to Home Screen*.

## Requirements
Python 3.11+ (`requirements.txt`: FastAPI, argon2-cffi, Pillow, etc., installed by `start.sh` from PyPI). No API keys. Copy `.env.example` to `.env` to change settings.

## Tests
```bash
./scripts/test_offline.sh                # engine + Style Me service + config; no FastAPI/network needed
./scripts/test_browser_offline.sh        # Chromium suites via Playwright for Python (responsive, pages, PWA, Style Me, import, insights)
# VEYA tests need the veya-intelligence checkout importable:  PYTHONPATH=/path/to/veya-intelligence ./scripts/test_offline.sh   (they are skipped otherwise)
./scripts/test.sh                       # or: .venv/bin/python -m pytest -q      (backend, security, isolation, branding)
# real-browser + accessibility suite (Node 18+, Chrome):  see tests/frontend/package.json and docs/TEST_RESULTS.md
```
Results of the last full run, and what was *not* verified, are in `docs/TEST_RESULTS.md`.

## Configuration (all optional; see `.env.example`)
`OFTLY_PORT`, `OFTLY_DATA`, `OFTLY_INVITE_CODES`, `OFTLY_PUBLIC_URL`, `OFTLY_ALLOWED_HOSTS`, `OFTLY_COOKIE_SECURE`, `OFTLY_MAIL` + `OFTLY_SMTP_*`, `OFTLY_MAX_PHOTOS`, `OFTLY_INTELLIGENCE=veya` (optional, needs the veya-intelligence package), `OFTLY_SUPPORT_CONTACT` (email or https link shown on Help; nothing is shown if unset). Development only: `OFTLY_DEBUG`, `OFTLY_ENABLE_DEMO`. **No API keys or paid services are needed.**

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
