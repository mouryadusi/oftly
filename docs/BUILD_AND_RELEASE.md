> Archive/export/upload: use **[TESTFLIGHT_RUNBOOK.md](TESTFLIGHT_RUNBOOK.md)** and `scripts/testflight_release.sh`; they include `ios/ExportOptions.plist` and the artifact plist check.

# Build, sign and release (on a Mac)

Status of every step: **NOT TESTED / BLOCKED** here. This list is what you run.

1. Prerequisites: Xcode 16 or newer, Homebrew, your Apple Developer membership. Bundle ID `com.mouryadusi.oftly`, team `22S2U95C2M`, automatic signing (already in `ios/project.yml`).
2. Generate the project (required after any change that adds files): `brew install xcodegen && cd ios && xcodegen generate`. The committed `.xcodeproj` is stale until you do.
3. Run `bash ios/make_project.sh` (the Xcode project is generated, not committed), then open `ios/OFTLY.xcodeproj`. Select the `OFTLY` scheme and an iPhone simulator. Build. Fix compiler errors (expected on first build: the new Swift was never compiled).
4. Product > Test (unit tests and the UI smoke tests).
5. Run on a real iPhone against the live site: sign in, walk every tab, add an item, log a look, delete test data.
6. Versions: `MARKETING_VERSION` 5.3.0, `CURRENT_PROJECT_VERSION` 11 in `ios/project.yml`. Increase the build number for every upload.
7. Archive: select "Any iOS Device (arm64)", Product > Archive (Release configuration; API base `https://oftly.onrender.com` from `ios/Config/Release.xcconfig`).
8. Organizer > Distribute App > App Store Connect > Upload. Wait for processing, then add the build to TestFlight and test on devices.
9. In App Store Connect fill in the listing, privacy answers and review notes from `docs/APP_STORE_SUBMISSION.md`, then submit for review only after TestFlight testing passes.

Command-line equivalent: `xcodebuild archive -project ios/OFTLY.xcodeproj -scheme OFTLY -configuration Release -destination 'generic/platform=iOS' -archivePath build/OFTLY.xcarchive` then `xcodebuild -exportArchive -archivePath build/OFTLY.xcarchive -exportOptionsPlist ExportOptions.plist -exportPath build/ipa` (create `ExportOptions.plist` with `method` = `app-store-connect` and your team ID; it is not in the repo because it carries account details).

Never commit certificates, provisioning profiles, API keys or `.p8` files. Secrets belong in your CI secret store.

## Before you archive: automated checks (run in this order)
1. `python3 scripts/validate_ios_project.py` (needs PyYAML): static checks only; it is not a compile.
2. `bash scripts/test_offline.sh` (Python 3.11+, real httpx installed) for the backend.
3. `bash scripts/ios_verify.sh` on a Mac: generates the project, builds and tests, then an unsigned Release build; read `ios/ios_verify_report.txt`.
4. Optional account UI tests (test server, throw-away accounts only):
   `TEST_RUNNER_OFTLY_UI_EMAIL=… TEST_RUNNER_OFTLY_UI_PASSWORD=… TEST_RUNNER_OFTLY_UI_BASE=https://your-test-server xcodebuild test -project ios/OFTLY.xcodeproj -scheme OFTLY -destination 'platform=iOS Simulator,name=iPhone 16' -only-testing:OFTLYUITests`.
   (Xcode forwards only `TEST_RUNNER_`-prefixed variables to the UI-test runner, with the prefix removed; or set them in the scheme’s Test action. If the tests skip, that is why.)

## Release configuration facts
Release: `https://oftly.onrender.com`, whole-module optimisation, testability off, no ATS exceptions, the `OFTLY_UI_BASE` override compiled out (`#if DEBUG`). Debug: `http://127.0.0.1:8000`.
