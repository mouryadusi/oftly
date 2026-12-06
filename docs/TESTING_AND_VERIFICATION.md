# Testing and verification (2026-12-06)

| Status | Item |
|---|---|
| **PASS** | Backend offline suite: **608 passed, 3 skipped, 0 failed** (`PYTHONPATH=/tmp/stubs2 scripts/test_offline.sh`). Includes auth 401 tagging, Swift-model/route JSON contract, batch jobs (12), verdicts, classification (9), design-token contrast. |
| **PASS** | Static iOS project checks 31/31 (`scripts/validate_ios_project.py`): this is **not** a compile. |
| **PASS** | Secret/credential scan of the tree: no ASC key ID/issuer/.p8, no service-role key, no hardcoded credentials (re-run on the ZIP before release). |
| **NOT RUN (BLOCKED)** | iOS build and XCTest (no macOS/Xcode): `HomeLoadingTests`, `BatchModelTests`, `NetworkTests`, `ModelDecodingTests` are written but never executed. Swift code was never compiled in this work. |
| **BLOCKED** | Real-dependency backend tests: FastAPI, httpx, argon2-cffi missing and PyPI is unreachable from the sandbox (not bypassed). The offline run uses a stand-in `httpx` (outside the repo) and calls route functions directly through `tests/handler_harness.py`: **this is not HTTP integration verification.** The 23 importer tests that need real httpx are not representative. |
| **BLOCKED** | Real recognition: no weights/GPU/labelled set; no precision/recall/F1/confusion numbers exist. |
| **BLOCKED** | Release archive, signed IPA, TestFlight, real-device test, App Store error 90474 (needs Xcode + the owner's signing/API key). Not resolved. |
| **BLOCKED** | Live Render/Supabase checks and Sign in with Apple on a device. |
| **NOT TESTED** | Web batch flow (does not exist), duplicates-in-closet marker, Dynamic Type/VoiceOver/Reduce Motion on device, performance and memory. |

Terminal-error triage: `read: -p: no coprocess` is a zsh/bash incompatibility in a pasted command (use the scripts, not inline `read -p`); a missing ASC key ID means the environment variable was unset (supply it locally; it is not stored in the repo); `CDUploaderStateInfoResumeFilePath` is an Apple uploader diagnostic whose meaning was not verified; error 90474 is unresolved until a real archive/IPA validates; the "JSON failure" on Home is addressed by tolerant decoding and independent sections, but the **live cause is unproven** (most likely a non-persistent Render disk wiping sessions; check Render > Disks).

Rules kept: no test was deleted or weakened to pass; corrections to tests are documented in the git history.
