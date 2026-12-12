# Build and test results

Every line says what was actually executed in the Linux cloud workspace on the date below, or why it was not. No Mac, Xcode, Apple account, Render or Supabase access was available.
Statuses: PASS = executed and passed. FAIL = executed and failed. BLOCKED = cannot run here. NOT TESTED = not attempted.

| Area | Command | Status | What it proves / does not prove |
|---|---|---|---|
| Backend offline suite | `PYTHONPATH=<stubs> bash scripts/test_offline.sh` | **PASS** 658 passed, 3 skipped | Rule engine, services against real per-account SQLite databases, auth logic through a FastAPI stand-in, real RSA token verification. Does **not** prove HTTP routing, CSRF, CORS, rate limiting over HTTP, or Supabase. |
| Full FastAPI HTTP suite (`scripts/test.sh`) | needs fastapi, argon2, httpx from PyPI | **BLOCKED** | PyPI is not reachable from this environment. |
| Web interaction suite | `python3 scripts/web_flows.py` | **PASS** 158 of 158 | Real Chromium driving the real front end against a **mocked API with invented data**. Proves front-end wiring and phone layout. Does **not** prove the live backend. |
| Web screenshots | `python3 scripts/web_shots.py <dir>` | **PASS** (generated) | Four viewports, mock data. |
| iOS static validation | `python3 scripts/validate_ios_project.py` | **PASS** 32 of 32 | Source-text checks only. **Not a compile.** |
| iOS compile (Debug) | `xcodegen && xcodebuild … build` | **BLOCKED** | Needs macOS and Xcode. |
| iOS unit tests (incl. DailyReminderTests, SystemDiagnosticsTests) | `xcodebuild test` | **BLOCKED** | Never compiled or run. |
| iOS UI tests | `xcodebuild test -only-testing:OFTLYUITests` | **BLOCKED** | Needs a simulator. |
| Release archive, validation, error 90474 check, IPA | `xcodebuild archive` / `-exportArchive` / `xcrun altool --validate-app` | **BLOCKED** | Needs your Mac and Apple Developer account. |
| Real-iPhone, VoiceOver, Dynamic Type | manual | **BLOCKED** | Needs a device. |
| Live Render / persistent disk | no live-check script is bundled; plain GET checks against your staging URL | **BLOCKED** | Render is not reachable from this workspace. |
| Supabase connectivity | — | **BLOCKED** | No credentials; none were requested. |
| Google / Apple web sign-in with real tokens | — | **BLOCKED** | Provider ids not configured; provider hosts unreachable here. Offline verification with locally signed tokens: **PASS**. |
| AI recognition evaluation on labelled photos | `scripts/eval_recognition.py` | **BLOCKED** | No labelled photos supplied. No accuracy figure is claimed. |
| Performance (launch time, memory, scrolling) | Instruments / MetricKit | **BLOCKED** | Needs a device. |
| Dependency scanning, CI runs | GitHub Actions | **NOT TESTED** | Workflows exist; they have not been run. |

## Exact commands for your Mac
```
cd OFTLY/ios
brew install xcodegen
xcodegen generate
xcodebuild -project OFTLY.xcodeproj -scheme OFTLY -destination 'generic/platform=iOS' -configuration Debug build 2>&1 | tee ../build.log
xcodebuild test -project OFTLY.xcodeproj -scheme OFTLY -destination 'platform=iOS Simulator,name=iPhone 15' 2>&1 | tee ../test.log
```
Send `build.log` and `test.log`. Release archive steps are in `docs/BUILD_AND_RELEASE.md` and `docs/E2E_TEST_PLAN.md`.

## iOS test run on the user's Mac (2026-12-11 21:39 +0400, iPhone 17 simulator, iOS 27.0) — EXECUTED
Source: `test-details.json` from `Test-OFTLY-2026.12.11_21-39-14-+0400.xcresult` (the summary file was not received; counts are tallied from the details file).
| Bundle | Passed | Failed | Skipped |
|---|---|---|---|
| OFTLYTests (unit) | 92 | 0 | 0 |
| OFTLYUITests (UI) | 3 | 0 | 7 |
* Test plan result: Passed. The app and test targets compiled, including DailyReminder and SystemDiagnostics (MetricKit) with their tests.
* **Skipped (7), expected, not a pass:** the account UI tests need `OFTLY_UI_EMAIL` / `OFTLY_UI_PASSWORD` (deletion test: `OFTLY_UI_DELETE_EMAIL` / `OFTLY_UI_DELETE_PASSWORD`). They have never run, so sign-in navigation, add item, collections, discover, log outfit, sign-out and account deletion are NOT verified on iOS.
* **Warning (1):** a priority-inversion runtime warning at `NetworkTests.swift:38`, inside the test helper `setCSRF` (`HTTPCookieStorage.setCookie`). It is raised by Foundation's cookie storage inside a test helper, not by app code; no behavioural defect found.
* Not covered by this run: Release archive, device tests, LooksView colour/style and Settings screens in a UI test, live backend.
