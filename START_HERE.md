# START HERE: OFTLY release candidate (branch `ios/web-parity`)

**Status: NOT App Store submission-ready.** This ZIP is the complete project (backend, web app, native iOS app, docs, tests, scripts). The iOS code was written without a Mac: it has **never been compiled, tested on a simulator or device, archived, signed or uploaded**. Read `docs/PRODUCTION_READINESS.md` and `docs/KNOWN_LIMITATIONS.md` first.

1. `brew install xcodegen && cd ios && xcodegen generate` (required; the committed Xcode project is stale).
2. Build and test in Xcode; send any compiler errors back for fixing.
3. Read `docs/FINAL_VERIFICATION_REPORT.md` (what passed, failed, is blocked or untested).
4. Follow `docs/BUILD_AND_RELEASE.md`, then `docs/APP_STORE_SUBMISSION.md`.

No secrets, certificates, profiles or credentials are included. Nothing was pushed, deployed or submitted.
