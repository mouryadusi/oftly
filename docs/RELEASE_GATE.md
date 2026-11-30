# OFTLY 4.0 release gate

Statuses: **PASS** implemented and verified; **FAIL** confirmed defect or blocker; **NOT VERIFIED** evidence insufficient; **OWNER ACTION REQUIRED** needs the developer's credentials, legal approval or external action. Nothing was moved to PASS without a command that actually ran in the authoring sandbox (Linux, no Xcode, no network package installs, no iPhone).

**Overall: NOT READY TO SUBMIT.** The iOS source exists but has never been compiled. Items below that say NOT VERIFIED stay that way until a Mac build and a device test happen.

| # | Area | Status | Evidence / what is missing |
|---|---|---|---|
| 1 | Existing 3.0 features preserved | PASS (web/back end) | 364 offline tests + 21 browser suites passed on 3.0; 4.0 changed no backend feature code. Re-run listed in TESTING.md |
| 2 | Native iOS app source (SwiftUI, no WebView) | NOT VERIFIED | `ios/` written; static contract test passes (`tests/test_ios_contract.py`, 5 checks); **never compiled** |
| 3 | iOS features: sign-in, register with age band, age confirmation, wardrobe, photo/camera add, Style me, saved outfits, wear, diary, style memory, colour-pair controls, export, wardrobe/account deletion | NOT VERIFIED | Present in source; not built or run. Outfit-log-by-photo (needs a model), calendar planning, collections, face-off, inspiration and insights screens are **not in the iOS app yet** (see UNRESOLVED_ISSUES) |
| 4 | Xcode project | FAIL (blocker) | Only an XcodeGen spec (`ios/project.yml`); no `.xcodeproj` could be produced or opened here |
| 5 | Release build, archive, signing, IPA | OWNER ACTION REQUIRED | Needs a Mac, Xcode 26+, Apple Developer Team |
| 6 | Physical iPhone testing, TestFlight | OWNER ACTION REQUIRED | No device; see DEVICE_TESTING_REPORT.md |
| 7 | Dynamic Type, VoiceOver, contrast on iOS | NOT VERIFIED | Labels set in code; nothing run. Web accessibility audit (custom, not WCAG) passed on 3.0 |
| 8 | App icon, launch screen | NOT VERIFIED | 1024 icon upscaled from the 512 web icon (needs a designer's master); launch uses `UILaunchScreen` |
| 9 | Privacy manifest | NOT VERIFIED | `PrivacyInfo.xcprivacy` parses and matches the code by test; Xcode's privacy report not run |
| 10 | Sign in with Apple | PASS (decision) | Not required: only first-party email+password exists. Re-check if any social login is added |
| 11 | In-App Purchase | PASS (decision) | Code search found no paid features, subscriptions or payment links; none introduced |
| 12 | Recognition model | OWNER ACTION REQUIRED | No licensed model supplied; manual entry works; no recognition is advertised (RECOGNITION_REPORT.md) |
| 13 | Back end security controls | NOT VERIFIED over HTTP | Handler-level tests passed; HTTP suites, headers, CSRF over a real server not run (FastAPI not installable here) |
| 14 | Security audit | NOT VERIFIED | Source review only, no penetration test (SECURITY_AUDIT_4_0.md) |
| 15 | PostgreSQL | PASS (decision) | Not needed for one instance; migrate before running several (PRODUCTION_DEPLOYMENT.md) |
| 16 | Production deployment, TLS, DNS, monitoring, restore drill | OWNER ACTION REQUIRED | Package and guide written; nothing deployed (not authorised, no host) |
| 17 | Privacy policy, Terms | OWNER ACTION REQUIRED | Drafts; legal approval required (PRIVACY_COMPLIANCE.md) |
| 18 | Age gate legal review | OWNER ACTION REQUIRED | Raised issues in PRIVACY_COMPLIANCE.md section 4 |
| 19 | App Store listing copy, review notes | PASS (drafted) / OWNER ACTION REQUIRED | Accurate drafts; demo account must be created on the real server |
| 20 | App Store screenshots | FAIL | Cannot be made without a running iOS app |
| 21 | Dependency vulnerability scan | NOT VERIFIED | `pip-audit` needs network; requirements are unpinned ranges |
| 22 | Crash reporting | PASS (decision) | None included, so no extra disclosure |
