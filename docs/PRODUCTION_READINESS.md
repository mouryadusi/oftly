# Production readiness (honest status as of 2026-12-01)

**Verdict: NOT submission-ready. Ready to be built and tested in TestFlight by the owner.**

| Criterion (from the directive) | Status |
|---|---|
| All required screens implemented | IN PROGRESS: see IOS_WEB_PARITY.md; recognition-dependent screens show "not available" while no model is configured |
| Core features end to end | NOT TESTED (iOS never run) |
| No known critical/high security issue | REVIEWED only; dependency scan and dynamic test outstanding (SECURITY_AUDIT.md) |
| Backend and iOS integration verified | PARTIAL: static contract test **PASS** (every iOS call matches a documented route/method); live calls NOT TESTED |
| Authentication and account deletion work | REVIEWED in code; NOT TESTED |
| Image workflows | NOT TESTED |
| Recognition operational | BLOCKED (no licensed model configured) |
| Unit / integration / UI tests pass | iOS: NOT TESTED. Backend: BLOCKED here. Static iOS contract suite: PASS |
| Debug / Release build, archive, signing | BLOCKED (needs Xcode) |
| TestFlight | BLOCKED |
| App Store privacy info and assets | Draft only (APP_STORE_SUBMISSION.md); screenshots NOT DONE |

Distinctions kept: a code review is not a build; a build is not a TestFlight run; TestFlight is not App Store approval.

## Work completed in this branch (`ios/web-parity`)
Design system and Fraunces fonts; five website tabs; Today (insights, editorial, ask bar, weather and destination planner); Closet grid/detail/editor; Add from product link; Face-Off; Refresh; Discover, look detail, collections; photo outfit log; You hub with profile editing, style guides, planner and diary, saved outfits, style memory, accessibility and display, settings and account deletion; in-app pages for Help/Privacy/Terms/Community; Release config fixed (live URL, versions, fonts); UI-test target and CI workflow added; privacy manifest updated.

## Next actions, in order
1. `xcodegen generate`, build, fix compile errors, run tests (send errors back for fixes).
2. Test every screen on a real iPhone against a test account.
3. Run the backend suites and a dependency scan on your machine; close SECURITY_AUDIT item 16.
4. Confirm the public Privacy/Terms/Help pages; enter the metadata; take screenshots.
5. Archive, upload to TestFlight, test, then submit.
