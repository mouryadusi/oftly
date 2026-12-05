# OFTLY final release report (5 December 2026)

Verdict: **development build**. Not ready for TestFlight or the App Store until the steps marked BLOCKED are done on a Mac with Xcode.

| Area | Status | Evidence |
|---|---|---|
| Backend suite | PASS 565 passed, 3 skipped, 0 failed | `PYTHONPATH=<httpx stand-in> bash scripts/test_offline.sh` |
| Importer tests (previously 23 failing) | PASS, with a caveat | The real `httpx` could not be installed (PyPI unreachable from this sandbox, DNS failure). They ran against a local stand-in that implements only MockTransport/stream. The stand-in is outside the repo. Re-run with the real packages: `pip install -r requirements.txt` |
| fastapi, argon2-cffi, httpx real packages | NOT TESTED | Same reason. Tests that need them are exercised through the offline harness |
| Swift: every type from the error list defined once, whole `OFTLY/` folder in the project | PASS (static) | `scripts/validate_ios_project.py` 31/31 |
| Swift compile, Release build, unit tests, archive, IPA, plist on a real archive | BLOCKED | No macOS/Xcode here. Run `bash ios/make_project.sh` then `bash scripts/testflight_release.sh` |
| TestFlight upload | NOT TESTED | Needs your Apple credentials |
| Stylist verdicts (wear as it is / change one piece) | PASS backend (6 tests); iOS NOT COMPILED | `tests/test_verdict.py` |
| Logo v2, colour tokens | PASS: iOS/web token sync and WCAG AA (4 tests) | `tests/test_design_tokens.py`. Rose and sage were below AA text contrast (2.9:1 for rose) and are deepened |
| Motion (fade/rise, skeletons, button press) | Implemented, NOT COMPILED, NOT VISUALLY TESTED | Honours iPhone Reduce Motion and OFTLY's Animation setting |
| Closet redesign (two-column editorial cards) | Implemented, NOT COMPILED | |
| Real recognition (Grounding DINO / SAM 2) | NOT TESTED | No weights, no GPU/torch, no labelled set. Recognition stays labelled experimental; claims gate unchanged |
| Supabase live | NOT TESTED | No project credentials in this session |
| Sign in with Apple | Implemented, NOT TESTED on device. Link-existing-account button and token revocation NOT DONE | Revocation needs the owner's Apple key |
| Git history secret scan | PASS | Matches are test fixtures (`sb_secret_SECRETVALUE`, a "BEGIN PRIVATE KEY" assertion) and the public Supabase project URL. No `.p8`, `.pem`, `.env`, key ID or issuer ID in any commit |

## Not done in this pass
Redesign of Face Off, Refresh, Profile, Settings, Sign-in and Add-garment screens beyond shared tokens, the button press feel and the new mark; the in-app "Link Apple" button; Apple token revocation; live Supabase; real model execution. Each needs a compiler, device or credentials I do not have, or was not reached.
