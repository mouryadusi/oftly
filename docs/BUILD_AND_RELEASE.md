# Build, sign and release (on a Mac)

Status of every step: **NOT TESTED / BLOCKED** here. This list is what you run.

1. Prerequisites: Xcode 16 or newer, Homebrew, your Apple Developer membership. Bundle ID `com.mouryadusi.oftly`, team `22S2U95C2M`, automatic signing (already in `ios/project.yml`).
2. Generate the project (required after any change that adds files): `brew install xcodegen && cd ios && xcodegen generate`. The committed `.xcodeproj` is stale until you do.
3. Open `ios/OFTLY.xcodeproj`. Select the `OFTLY` scheme and an iPhone simulator. Build. Fix compiler errors (expected on first build: the new Swift was never compiled).
4. Product > Test (unit tests and the UI smoke tests).
5. Run on a real iPhone against the live site: sign in, walk every tab, add an item, log a look, delete test data.
6. Versions: `MARKETING_VERSION` 5.3.0, `CURRENT_PROJECT_VERSION` 10 in `ios/project.yml`. Increase the build number for every upload.
7. Archive: select "Any iOS Device (arm64)", Product > Archive (Release configuration; API base `https://oftly.onrender.com` from `ios/Config/Release.xcconfig`).
8. Organizer > Distribute App > App Store Connect > Upload. Wait for processing, then add the build to TestFlight and test on devices.
9. In App Store Connect fill in the listing, privacy answers and review notes from `docs/APP_STORE_SUBMISSION.md`, then submit for review only after TestFlight testing passes.

Command-line equivalent: `xcodebuild archive -project ios/OFTLY.xcodeproj -scheme OFTLY -configuration Release -destination 'generic/platform=iOS' -archivePath build/OFTLY.xcarchive` then `xcodebuild -exportArchive -archivePath build/OFTLY.xcarchive -exportOptionsPlist ExportOptions.plist -exportPath build/ipa` (create `ExportOptions.plist` with `method` = `app-store-connect` and your team ID; it is not in the repo because it carries account details).

Never commit certificates, provisioning profiles, API keys or `.p8` files. Secrets belong in your CI secret store.
