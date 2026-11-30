# Release notes and verification record (2026-11-30)

The file name says "production release" because that is what was requested. **It is not production-verified and it is not App Store ready.** This is the most complete package that could be built in the environment, with source code only.

## What is in the package
Full source: server (`backend/`), web app (`frontend/`), SwiftUI iPhone app source (`ios/`), migrations (in `backend/app/db.py`), tests, scripts, hosting files, and all documents. **No IPA, no APK, no recognition model, no secrets, no user data.**

## Builds
| Build | Status |
|---|---|
| Web app (installable to a phone's home screen) | Runnable from source (INSTALL.md). Verified only in headless Chromium against a stand-in API |
| iOS IPA / archive | **NOT BUILT.** No macOS or Xcode here. The source has never been compiled |
| Android APK | **NOT BUILT.** No Android project exists; the web app is the Android route |

## What was executed (final run, 2026-11-30)
| Check | Result | Kind of evidence |
|---|---|---|
| Offline suite | 411 passed | Route functions on temporary SQLite; no HTTP server |
| API docs check | passed | |
| 22 browser suites + `rail3d_ui` (26 checks) | all passed, 0 failures | Headless Chromium against a stand-in API running the real route code |
| Earlier cycles | cycle 2 had two failures never reproduced (see TEST_RESULTS.md); cycles 3 to 9 clean | |

## What was NOT executed, and why
| Item | Blocker | Owner action |
|---|---|---|
| Real FastAPI server and real HTTP tests (`tests/real_http/real_http_check.py`: login, reset, CSRF, isolation, deletion, file cleanup, rate limits) | PyPI is refused from the build sandbox, so FastAPI, uvicorn and argon2 cannot be installed. **The script has never run** | Install requirements and run it on a networked machine; fix any first-run mistakes |
| Clothing recognition on real photographs | No model could be downloaded (Hugging Face refused). **No real model has ever run; no accuracy is measured.** The feature is off | Follow docs/RECOGNITION_MODEL_EVALUATION.md, then `scripts/eval_recognition.py` |
| iOS compile, simulator, device, Release archive | No macOS/Xcode | `bash scripts/ios_verify.sh` on a Mac |
| Signing, IPA, TestFlight, App Store Connect, Privacy Policy URL, legal review | Needs your Apple account and domain | docs/APP_STORE_SUBMISSION_CHECKLIST.md |
| Deployed-server tests, backups, monitoring | Nothing is deployed (and I may not deploy) | docs/PRODUCTION_DEPLOYMENT.md |
| Screen-reader, Dynamic Type and real-device testing | No devices | |

## Security
Source-level audit and route-function tests (docs/SECURITY_AUDIT_5_0.md); no credentials found in the source by search. This is not a verified-secure claim: real-server authentication, CSRF and cross-account behaviour over HTTP are untested.

## Known limitations
See docs/UNRESOLVED_ISSUES_5_0.md and docs/DEFECT_INVENTORY_5_1.md. Notably: original photos are stored re-encoded, "other clothing" is not combined into outfits, no 360-degree inspection, no iOS 3D rail, the brand mark is not trademark-searched or designer-reviewed.
