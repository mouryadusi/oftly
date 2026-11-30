# OFTLY: install and run

Read this first: **this package contains source code only. It contains no installable iPhone app (no IPA) and no Android app (no APK).** Neither could be built where this package was prepared. What you can install and use today is the **web app**, which also installs on a phone as a home-screen app.

## What is in this ZIP

| Folder / file | What it is |
|---|---|
| `backend/` | The OFTLY server (Python, FastAPI). Also serves the web app. |
| `frontend/` | The web app (installable as a home-screen app on iPhone, Android and desktop) |
| `ios/` | The native SwiftUI iPhone app **source**. Never compiled or run. Needs a Mac with Xcode (see `docs/IOS_BUILD_GUIDE.md`) |
| `tests/`, `scripts/` | Automated tests and helper scripts |
| `docs/` | Security, privacy, App Store, deployment, recognition and test-result documents |
| `deploy/`, `Dockerfile`, `docker-compose.yml`, `Caddyfile` | Hosting files for a real server (untested here) |
| `.env.example` | Settings template. It contains no secrets |

There is **no Android project**; Android users use the installable web app.

## Option A: run it on your own computer (simplest)

1. Install **Python 3.11 or newer** from python.org.
2. Open a terminal in this folder (`oftly-app`) and run:
   ```
   python3 -m venv .venv
   source .venv/bin/activate          # Windows: .venv\Scripts\activate
   pip install -r requirements.txt
   cd backend
   python3 -m uvicorn app.main:app --port 8000
   ```
3. Open **http://localhost:8000** in your browser and create an account.
4. Your data is stored in the `data/` folder. Stop the server with Ctrl+C.

This is for you alone on your own computer. Do not expose it to the internet this way.

## Option B: put it on a phone as an app

The web app can be added to the home screen: on iPhone open the site in Safari, choose Share, then **Add to Home Screen**. On Android use Chrome's menu, **Install app**. The phone must be able to reach the server, which means hosting it with HTTPS (Option C). It is **not** a native app and needs a network connection.

## Option C: host it for real use (needs a server and a domain)

1. Copy `.env.example` to `.env` and set `OFTLY_DOMAIN`, `OFTLY_PUBLIC_URL` and your mail settings. Never put real secrets in this ZIP or in Git.
2. On a server with Docker and ports 80/443 open: `docker compose up -d`.
3. Follow `docs/PRODUCTION_DEPLOYMENT.md`, `docs/SECURITY.md` and `docs/BACKUP_AND_RECOVERY.md` before inviting anyone. **This hosting setup has never been tested.**

## Clothing recognition (optional, off by default)

OFTLY does not guess clothing types without a real model, and no model is bundled because none could be downloaded and licence-checked where this was built. Photos are added with categories you choose. To switch recognition on, follow `docs/RECOGNITION_MODEL_EVALUATION.md`: export a licensed model on a computer with internet, set `OFTLY_RECOGNISER_MODEL` and `OFTLY_RECOGNISER_LABELS`, then measure it with `scripts/eval_recognition.py` on your own labelled photos.

## Check that it works

1. With the server running, in a second terminal: `python3 tests/real_http/real_http_check.py`. It starts its own throw-away server and tests registration, login, password reset, uploads, account isolation and account deletion over real HTTP. **This script has never been run**: expect to fix small mistakes on the first run, and do not trust the result until it prints a full summary.
2. Automated tests: `pip install -r requirements-dev.txt`, then `bash scripts/test_offline.sh`.

## Building the iPhone app (needs a Mac)

Install Xcode and XcodeGen, then run `bash scripts/ios_verify.sh`. It builds and tests on the simulator and makes an unsigned Release build. To publish, you need your Apple Developer account for signing, a Privacy Policy URL on your own domain and an App Store Connect entry; the steps are in `docs/IOS_BUILD_GUIDE.md` and `docs/APP_STORE_SUBMISSION_CHECKLIST.md`.

## What was and was not verified

See `docs/RELEASE_NOTES_FINAL.md`. In short: the automated tests passed against stand-in services, but the real server, a real recognition model, the iOS build and any device have **not** been run.
