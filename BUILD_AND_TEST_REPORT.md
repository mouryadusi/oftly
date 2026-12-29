# Build and test report

Prepared 2026-12-13 in a Linux sandbox with no Xcode, no PyTorch and no model weights. **PASS means a command was executed and returned that result here.** Logs: `docs/release/logs/`.

## Executed in this sandbox
| Suite | Result | Notes |
|---|---|---|
| Backend (`scripts/test_offline.sh`) | **695 passed, 4 skipped, 0 failed** | Runs with stub packages for FastAPI, httpx and argon2 (not installable here): handler-level tests, not HTTP. 4 skips: real-model recognition tests (no weights or photos) and similar environment-dependent tests |
| Web interaction suite (`scripts/web_flows.py`) | **158 passed, 0 failed** | Chromium, **mocked API**: front-end wiring only, not evidence of production behaviour. Expected proxy refusals for Google/Apple script hosts occur because tests check the honest failure messages |
| iOS static validator | **33 passed, 0 failed** | Static checks of project files only. **Not a compile, test run or archive** |
| Recognition guard, deploy, outfit-read, auto-outfit, evaluation-scorer tests | passed (inside the backend suite) | Synthetic images and hand-built predictions: they test logic, **not recognition accuracy** |

Intermittent web failure: once, one run reported 157 passed / 1 failed and the failing check was not captured. It has not reproduced in many later sequential runs (all 158/158). **Root cause unknown; no test was changed.** Running the suite in parallel causes collisions; run it sequentially.

## Executed earlier on the owner's Mac (2026-12-11, iPhone 17 simulator, iOS 27.0), on an earlier commit
92 unit tests passed, 0 failed. UI tests: 3 passed, 7 skipped (no `OFTLY_UI_*` credentials), 0 failed. One benign priority-inversion warning in a test helper. Source has changed since: the new Swift code (outfit read card, automatic outfit/wear, pattern fields, `RecognitionPatternTests`, `OutfitReadTests`, `AutoOutfitDecodeTests`) has **never been compiled**.

## Not executed (blocked or pending)
| Item | Why |
|---|---|
| Xcode project generation, Debug and Release builds, all iOS tests | No macOS/Xcode/XcodeGen here |
| The seven account UI tests | Need Xcode, a simulator, a running backend and a disposable account. They are: `testAddItemByHand`, `testDiscoverSearchOpensALook`, `testCollectionsScreenOpens`, `testLogOutfitScreenReportsAvailabilityHonestly`, `testSignOutReturnsToSignIn`, `testAccountDeletionRemovesTheAccount`, `testMainNavigationAfterSignIn` |
| Real-model recognition and the 18-photo evaluation | No weights; PyTorch, `sam2`, `open_clip`, ONNX exporter not installed |
| HTTP integration against a real server, live auth, Apple/Google sign-in | No FastAPI install; provider hosts refused |
| Archive, signing, validation, IPA, TestFlight | Needs Apple account |
| Docker builds, live Render/Supabase deployment | Docker daemon unavailable; no hosting access |
| Performance (five-second target, P50/P95), device camera/photo picker, VoiceOver, Dynamic Type | Need real devices and the real model |
| Dependency vulnerability scan, penetration test | PyPI/npm blocked here; none performed |

## Run on your Mac: one command
`bash scripts/mac_finish.sh ~/oftly-eval/photos` runs, with logs and a PASS/FAIL/SKIPPED summary: the full backend suite, a local server with two disposable accounts, XcodeGen, Debug and Release builds, the unit tests and **all UI tests including the seven account tests**, then the recognition setup (Fashion SigLIP export) and the real-photo evaluation, and packs `~/OFTLY_FINAL_EVALUATION.zip` to send back. **This script has been syntax-checked (`bash -n`) but never run.** Steps that need `torch`, the `sam2` package or the weights will fail or refuse until those are installed; that is reported, not hidden.

Manual equivalents:
```bash
./scripts/test.sh                                         # full backend suite with FastAPI installed
cd ios && xcodegen generate && cd ..
xcodebuild build -project ios/OFTLY.xcodeproj -scheme OFTLY -destination 'generic/platform=iOS' CODE_SIGNING_ALLOWED=NO
xcodebuild test -project ios/OFTLY.xcodeproj -scheme OFTLY -destination 'platform=iOS Simulator,name=<an installed iPhone>' CODE_SIGNING_ALLOWED=NO
# seven UI tests (start the backend first: ./scripts/start.sh), with a disposable account:
TEST_RUNNER_OFTLY_UI_EMAIL='<email>' TEST_RUNNER_OFTLY_UI_PASSWORD='<password>' TEST_RUNNER_OFTLY_UI_BASE='http://127.0.0.1:8000' xcodebuild test -project ios/OFTLY.xcodeproj -scheme OFTLY -destination 'platform=iOS Simulator,name=<iPhone>' CODE_SIGNING_ALLOWED=NO
```
Send me the logs and I will fix genuine compile or test errors.

## Features that genuinely work (covered by executed tests, with the caveats above)
Accounts and sessions, wardrobe CRUD, styling engine and outfit generation, outfit diary and wear, backups, security controls tested at handler level, web UI wiring, batch photo-to-draft flow, outfit read and automatic outfit/wear **with synthetic model output**.
## Incomplete or unverified
Real garment recognition and its accuracy; iOS compile and tests since 2026-12-11; live deployment; sign-in providers; model-licence clearance and model releases for photographs; App Store submission; preference learning from uploads; season/occasion are estimates from garment types only.
