# Remaining blockers

OFTLY is **not submission-ready**. Gate status:

| Gate | State |
|---|---|
| iOS app compiles | **BLOCKED** (no Xcode here) |
| Unit and UI tests executed | **BLOCKED** |
| Release archive validates, signing verified, error 90474 checked | **BLOCKED** |
| Live backend verified (Render, disk, Supabase, HTTP/CSRF/CORS) | **BLOCKED** |
| Critical security issues resolved | no critical issue is known; a live security review is **not done** |
| Privacy declarations accurate | drafted; owner and legal approval required |
| App Store metadata complete | drafted; URLs, age-rating answers and screenshots need you |

## Needs your Mac
1. Run the commands in `BUILD_AND_TEST_RESULTS.md`; send `build.log` and `test.log`. I fix genuine compile errors from them.
2. Run the UI tests on a simulator; archive; validate; export (needs your team `22S2U95C2M` signing).
3. Real-device test: camera, photo picker, VoiceOver, Dynamic Type, launch time, memory.

## Needs your accounts or credentials
- Apple Developer account: signing, App Store Connect record, TestFlight. The ASC key stays on your machine.
- Render and Supabase: staging URL and a test account for live HTTP and persistence checks.
- Google OAuth web client id; Apple Services ID and https return URL (`docs/WEB_SIGN_IN.md`).

## Needs your decisions or content
- Privacy policy URL and support URL (real, owner-approved); privacy nutrition-label answers; age-rating answers; export-compliance confirmation (`ITSAppUsesNonExemptEncryption=false` is set; confirm it).
- DM Serif Display font files and licensed photography (the web uses Fraunces and drawn art until then).
- Labelled garment photos for a genuine recognition evaluation.

## Known gaps in the product
- No cart, no remote push (nothing in the product would trigger it), no web notifications.
- Local daily reminder and MetricKit diagnostics are written but never compiled or run on a device.
- Legacy page functions remain in `frontend/app.js` (overridden, unreachable); not deleted.
