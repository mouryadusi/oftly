> **Superseded for the build/upload steps by [TESTFLIGHT_RUNBOOK.md](TESTFLIGHT_RUNBOOK.md)** (iPad error 90474 fix, verified-artifact scripts, error decoding).

# TestFlight installation instructions (for the owner, on a Mac)

Prerequisites: Mac with Xcode 26 or later (Apple has required Xcode 26 and the iOS 26 SDK for App Store Connect uploads since 28 April 2026; re-check at submission), an Apple Developer Program account, a production back end reachable over HTTPS.
1. `brew install xcodegen`, then `cd ios && xcodegen generate` and open `OFTLY.xcodeproj`.
2. Edit `ios/project.yml`: set `bundleIdPrefix`, `PRODUCT_BUNDLE_IDENTIFIER` and `DEVELOPMENT_TEAM`. Edit `ios/Config/Release.xcconfig`: your real domain. Regenerate.
3. Select the OFTLY target, Signing and Capabilities: automatic signing with your team. Confirm no capabilities are needed (none are used).
4. Run the unit tests (Product, Test) and fix any compile errors: **this code has never been compiled.** Run on a simulator against a local back end (Debug scheme), then on a device against staging.
5. Product, Archive with the Release configuration. Distribute App, App Store Connect, Upload.
6. In App Store Connect create the app record, answer the privacy and age questionnaires, then add internal testers in TestFlight and install from the TestFlight app.
7. Work through `DEVICE_TESTING_REPORT.md` and record real results.
Never commit certificates, provisioning profiles, API keys or the filled-in env file.
