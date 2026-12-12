# App Store submission checklist (current)

Checked = evidence exists in this repository AND was verified as stated. Everything else stays unchecked.

## Project configuration (static, from `ios/project.yml`; NOT compile-verified)
- [x] Bundle id `com.mouryadusi.oftly`, display name OFTLY, version 5.3.0 build 11, iOS 17.0+, iPhone only (`TARGETED_DEVICE_FAMILY: 1`), orientations declared only in Info.plist (error 90474 cause addressed in config; **archive validation not run**)
- [x] Privacy manifest `PrivacyInfo.xcprivacy` present; Camera usage string present; no photo-library string needed (system picker); no location, contacts, microphone, tracking
- [x] Entitlements minimal (Sign in with Apple only; no push, no associated-domains claim unverified)
- [x] `ITSAppUsesNonExemptEncryption=false` (standard HTTPS only) — **you must confirm this answer in App Store Connect**
- [ ] Verified Debug and Release **builds**
- [ ] Verified **archive**, validation, signing, IPA, TestFlight upload

## Features Apple reviews
- [x] In-app account deletion exists (password route; Apple route) — executed only through offline tests, not on a device
- [x] Sign in with Apple offered natively; Google is web-only so guideline 4.8 does not require more on iOS
- [x] Notifications: optional on-device reminder only; permission asked at the moment it is turned on
- [x] Diagnostics: Apple MetricKit, on device, no third-party SDK, not uploaded
- [ ] Reviewed on a real device: camera, VoiceOver, Dynamic Type, dark mode

## Metadata (drafts in `docs/APP_STORE_LISTING.md`, `docs/APP_REVIEW_NOTES.md`)
- [ ] Privacy policy URL (real, owner-approved) — **needed**
- [ ] Support URL — **needed**
- [ ] Age rating questionnaire — owner answers
- [ ] App Privacy nutrition label — drafted in `docs/APP_STORE_SUBMISSION.md`; owner confirms. Diagnostics are **not collected** by the developer (nothing leaves the device).
- [ ] Screenshots from a real device/simulator for 6.7" and 6.1" iPhone — **none made** (no fabricated screenshots)
- [ ] Review notes with a demo account — create the account yourself; never commit credentials
- [ ] Description, subtitle, keywords, promotional text: drafts exist; approve wording

## Release steps (on your Mac)
See `BUILD_AND_TEST_RESULTS.md`, `docs/BUILD_AND_RELEASE.md`, `docs/E2E_TEST_PLAN.md`.
