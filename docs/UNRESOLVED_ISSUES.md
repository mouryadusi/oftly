# Unresolved issues at 4.0 (nothing hidden)

## Blockers to submission
1. iOS app has **never been compiled or run**. Expect compile errors and layout bugs on the first build.
2. No `.xcodeproj`; generate from `ios/project.yml` with XcodeGen on a Mac.
3. No signing, archive, IPA, TestFlight, or physical-device testing.
4. No App Store screenshots (need the running app).
5. Production host, domain, TLS, SMTP and monitoring do not exist; nothing deployed or load-tested.
6. Privacy Policy, Terms and age-gate design need owner and legal approval.
7. Release.xcconfig and project.yml hold placeholders (domain, bundle id, team).

## Product gaps in the iOS app
* No outfit planning calendar, collections, face-off, inspiration, insights, or photo-based outfit logging screens (they exist in the web app; photo logging also needs the missing model). Items cannot be edited after creation on iOS (add and delete only). The web app remains fully featured at the same server.
* Forgot-password opens the web page in Safari.
* App icon is the 512 px web icon enlarged; a designer's vector master is needed. Launch screen is a plain colour and logo.
* No iPad layout (iPhone only).

## Recognition
No licensed model; recognition disabled and not advertised.

## Security and back end
Source review only, no penetration test; HTTP suites not run here; dependencies unpinned and unscanned; in-memory rate limiter (one instance only); SQLite single node; registration reveals existing emails; no MFA or email verification; trusted-proxy handling and alert webhook untested on real infrastructure; teen band has no extra behaviour; non-neutral age screen.

## Verified this release
Offline tests and the browser suites listed in `TEST_RESULTS.md`; static iOS contract checks only.
