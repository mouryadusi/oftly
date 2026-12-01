# OFTLY testing guide and results

## What was actually run in this pass (Linux, no Xcode, no FastAPI)
| Suite | Result |
|---|---|
| `tests/test_ios_contract.py` (static checks of the iOS source: every API call matches a documented route and method, no secrets or SDKs, privacy manifest, Release config, no WKWebView, five tabs, wardrobe groups) | **PASS** 7 of 7 (run with `--noconftest`) |
| `tests/test_engine.py`, `tests/test_route_order.py` | **PASS** (run with `--noconftest`) |
| Other backend tests (`test_api`, `test_auth`, `test_security_*`, `test_outfit_log`, ...) | **BLOCKED**: they import FastAPI, `argon2-cffi`, Pillow, which could not be installed (PyPI unreachable) |
| Browser suites (`tests/frontend`) | NOT TESTED |
| `tests/real_http/real_http_check.py` | NOT TESTED (needs the real server dependencies) |
| iOS unit tests `ios/OFTLYTests` | NOT TESTED (needs Xcode) |
| iOS UI tests `ios/OFTLYUITests` | NOT TESTED (needs Xcode); 3 run without an account, 1 needs a test account via environment variables and is skipped otherwise |
| Release build, archive, signing, TestFlight | BLOCKED (needs a Mac and your Apple account) |

Three iOS contract assertions were rewritten (not deleted) because the owner changed the design on purpose: Release now points at the live site, the in-app browser is allowed for the website's own legal/help pages only, and UserDefaults is allowed with a matching privacy-manifest declaration. The checks still fail on placeholders, Supabase hosts, any WKWebView, undeclared required-reason APIs and a tab bar that differs from the website.

## How to run everything on your machines
Backend (Python 3.11+): `pip install -r requirements.txt -r requirements-dev.txt && bash scripts/test_offline.sh`, then `python3 tests/real_http/real_http_check.py`.
iOS (Mac, Xcode 16): `brew install xcodegen && cd ios && xcodegen generate`, then
`xcodebuild test -project OFTLY.xcodeproj -scheme OFTLY -destination 'platform=iOS Simulator,name=iPhone 16'`.
Account-based UI test: set `OFTLY_UI_EMAIL`, `OFTLY_UI_PASSWORD` for a throw-away account on a **test** server. Never use real credentials or production.
CI: `.github/workflows/ios.yml` builds, runs unit and UI smoke tests and an unsigned Release build on a macOS runner. It has not run yet.

## Gaps against your directive (not yet written)
UI tests for add item, Discover, save a look, collections, log outfit, edit profile, logout and account deletion; iOS networking/auth unit tests (needs a URLProtocol stub); performance and accessibility audits (Instruments, Accessibility Inspector, VoiceOver on a device).
