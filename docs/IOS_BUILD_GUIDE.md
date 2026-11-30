# iOS build guide

**Status: the iOS app is source code only. It has never been compiled, run, archived or signed**, because the authoring environment had no macOS, Xcode, Swift toolchain or iPhone. Do not describe it as App Store ready.

## What is in `ios/`
A SwiftUI app (iOS 17+, iPhone only, no WebView, no third-party packages) that talks to the same FastAPI back end over HTTPS with the session cookie and CSRF header the web app uses.
* `OFTLY/Core`: `APIClient` (cookies, CSRF, bounded retries with backoff for safe requests, idempotency keys on creates, multipart upload), `Session` (sign-in state, 401 handling, foreground re-check), `ImageCache` (memory only), `Models`.
* `OFTLY/Views`: sign-in and registration with age range, one-time age confirmation, wardrobe (search, add by camera or photo library or manually, delete), Style me (occasion, save, wear today), saved outfits (wear on a date, delete), diary (month), style memory (colour-pair switch, forget a pairing, clear learning), settings (export, wardrobe deletion, sign out, account deletion, policy links).
* `OFTLY/Resources`: asset catalog (icon, accent colour, launch colour and logo), `PrivacyInfo.xcprivacy`.
* `Config/*.xcconfig`, `project.yml` (XcodeGen), `OFTLYTests` (XCTest, unrun).

Not in the iOS app yet: planning calendar, collections, face-off, inspiration, insights, photo outfit logging (needs a recognition model), editing a garment after creation. These remain in the web app.

## Build steps (on a Mac with Xcode 26 or later)
See `TESTFLIGHT.md`. In short: `brew install xcodegen`, `cd ios && xcodegen generate`, set bundle id, team and your domain (`project.yml`, `Config/Release.xcconfig`), run tests, archive the Release configuration.

## What was verified without Xcode
`tests/test_ios_contract.py` (executed): every API path and HTTP method used by the Swift code exists in the back end route list; no WebView; no third-party SDK; no secrets; privacy manifest parses and matches the code; Release config is https-only with placeholders; 1024-pixel icon without alpha. These checks do not prove the Swift compiles.

## Sign in with Apple
Required by App Review Guideline 4.8 only when an app offers third-party or social login. OFTLY has its own email and password only, so it is not implemented. Re-check against the live guidelines if a social login is ever added.
