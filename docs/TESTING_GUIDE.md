# OFTLY testing guide and results

## What was actually run in this pass (Linux, no Xcode, no FastAPI; latest run 2026-12-02)
| Suite | Result |
|---|---|
| `tests/test_ios_contract.py` (static checks of the iOS source: every API call matches a documented route and method, no secrets or SDKs, privacy manifest, Release config, no WKWebView, five tabs, wardrobe groups) | **PASS** 7 of 7 (run with `--noconftest`) |
| Offline backend suite (`scripts/test_offline.sh`, engine, style-me, security, backup, extract, outfit-log, journey-50, wardrobe-50 …) | **385 passed, 3 skipped, 23 FAILED**. All 23 failures are in `test_importer_extract.py` and are caused by a throw-away `httpx` stand-in (the real package could not be installed), not by a reproduced code defect. They have **not** been edited or removed; run them with real httpx |
| `scripts/validate_ios_project.py` (static: bracket balance, duplicate types, resources, xcconfig, privacy manifest, route match, CI YAML, placeholders) | **PASS** 31 of 31. This is NOT a compile |
| Other backend tests (`test_api`, `test_auth`, `test_security_*`, `test_outfit_log`, ...) | **BLOCKED**: they import FastAPI, `argon2-cffi`, Pillow, which could not be installed (PyPI unreachable) |
| Browser suites (`tests/frontend`) | NOT TESTED |
| `tests/real_http/real_http_check.py` | NOT TESTED (needs the real server dependencies) |
| iOS unit tests `ios/OFTLYTests` | NOT TESTED (needs Xcode) |
| iOS UI tests `ios/OFTLYUITests` | NOT TESTED (needs Xcode); 3 smoke tests run without an account; `OFTLYAccountUITests` (add item, Discover, collections, log outfit, sign out, account deletion) skip without `OFTLY_UI_EMAIL/PASSWORD` (+ `OFTLY_UI_DELETE_EMAIL/PASSWORD` for the destructive deletion test) |
| iOS `NetworkTests` (10, stub URLProtocol) |written, NOT TESTED |
| iOS unit tests added this phase | `AccessibilityTests` (7), `ExtractResult` decoding: written, NOT TESTED |
| Release build, archive, signing, TestFlight | BLOCKED (needs a Mac and your Apple account) |

Three iOS contract assertions were rewritten (not deleted) because the owner changed the design on purpose: Release now points at the live site, the in-app browser is allowed for the website's own legal/help pages only, and UserDefaults is allowed with a matching privacy-manifest declaration. The checks still fail on placeholders, Supabase hosts, any WKWebView, undeclared required-reason APIs and a tab bar that differs from the website.

## How to run everything on your machines
Backend (Python 3.11+): `pip install -r requirements.txt -r requirements-dev.txt && bash scripts/test_offline.sh`, then `python3 tests/real_http/real_http_check.py`.
iOS (Mac, Xcode 16): `brew install xcodegen && cd ios && xcodegen generate`, then
`xcodebuild test -project OFTLY.xcodeproj -scheme OFTLY -destination 'platform=iOS Simulator,name=iPhone 16'`.
Account-based UI test: set `OFTLY_UI_EMAIL`, `OFTLY_UI_PASSWORD` for a throw-away account on a **test** server. Never use real credentials or production.
CI: `.github/workflows/ios.yml` builds, runs unit and UI smoke tests and an unsigned Release build on a macOS runner. It has not run yet.

## Remaining gaps
Execution of every iOS test (needs a Mac); iOS networking/auth unit tests (URLProtocol stub); edit-profile and save-a-look UI tests; performance and accessibility audits (Instruments, Accessibility Inspector, VoiceOver on a device). Account UI tests need a throw-away account on a TEST server; for Debug builds set `OFTLY_UI_BASE` (https or localhost; plain http to localhost also needs an ATS local-networking exception, so prefer https).
