# App Store release (read before shipping)

**This build is NOT verified as App-Store-ready.** It has never been compiled, archived or validated in this work (no macOS/Xcode). Treat it as source ready for a first Xcode build.

On a Mac with Xcode: 
1. `brew install xcodegen` then `./ios/make_project.sh` (generates `OFTLY.xcodeproj`; the project is not committed).
2. Run the unit tests: `xcodebuild test -project ios/OFTLY.xcodeproj -scheme OFTLY -destination 'platform=iOS Simulator,name=iPhone 15'`. Fix any compile errors first (none of the Swift was compiled here).
3. Archive: `xcodebuild archive -project ios/OFTLY.xcodeproj -scheme OFTLY -configuration Release -destination 'generic/platform=iOS' -archivePath build/OFTLY.xcarchive`.
4. Export and upload with Xcode Organizer or `scripts/testflight_release.sh`, which reads the App Store Connect API key from your own environment/`~/.private_keys`. Bundle ID `com.mouryadusi.oftly`, team `22S2U95C2M`.

Credentials: the key ID, issuer ID and `.p8` are **never** stored in the repo or ZIP; export them in your shell session only. Error 90474 and any other validation error must be re-checked on a real archive. Sign in with Apple needs the capability enabled for the bundle ID and a device test. Production needs a persistent disk on the host (otherwise accounts and sessions are lost on restart) and a privacy-policy URL. See [TESTFLIGHT_RUNBOOK.md](TESTFLIGHT_RUNBOOK.md), [APP_STORE_SUBMISSION_CHECKLIST.md](APP_STORE_SUBMISSION_CHECKLIST.md).
