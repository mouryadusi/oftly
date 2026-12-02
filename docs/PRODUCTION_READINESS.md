# Production readiness (honest status as of 2026-12-02)

**Verdict: NOT submission-ready. Ready to be built and tested in TestFlight by the owner.**

| Criterion (from the directive) | Status |
|---|---|
| All required screens implemented | IN PROGRESS: see IOS_WEB_PARITY.md; recognition-dependent screens show "not available" while no model is configured |
| Core features end to end | NOT TESTED (iOS never run) |
| No known critical/high security issue | None found by review and offline tests; dependency scan BLOCKED, pinning OPEN, dynamic test NOT TESTED (SECURITY_AUDIT.md) |
| Backend and iOS integration verified | PARTIAL: static contract test **PASS** (every iOS call matches a documented route/method); live calls NOT TESTED |
| Authentication and account deletion work | REVIEWED in code; NOT TESTED |
| Image workflows | NOT TESTED |
| Recognition operational | BLOCKED (no licensed model configured) |
| Unit / integration / UI tests pass | iOS: NOT TESTED (never compiled). Backend offline: 385 PASS / 23 BLOCKED (httpx). Static iOS checks: PASS (31/31 + 7) |
| Debug / Release build, archive, signing | BLOCKED (needs Xcode) |
| TestFlight | BLOCKED |
| App Store privacy info and assets | Draft only (APP_STORE_SUBMISSION.md); screenshots NOT DONE |

Distinctions kept: a code review is not a build; a build is not a TestFlight run; TestFlight is not App Store approval.

## Work completed in this branch (`ios/web-parity`)
Design system and Fraunces fonts; five website tabs; Today (insights, editorial, ask bar, weather and destination planner); Closet grid/detail/editor; Add from product link; Face-Off; Refresh; Discover, look detail, collections; photo outfit log; accessibility presets incl. colour vision; add garments from photos (cut-outs, needs server model); account UI tests (not run); static project validator; You hub with profile editing, style guides, planner and diary, saved outfits, style memory, accessibility and display, settings and account deletion; in-app pages for Help/Privacy/Terms/Community; Release config fixed (live URL, versions, fonts); UI-test target and CI workflow added; privacy manifest updated.

## Next actions, in order
1. `xcodegen generate`, build, fix compile errors, run tests (send errors back for fixes).
2. Test every screen on a real iPhone against a test account.
3. Run the backend suites and a dependency scan on your machine; close SECURITY_AUDIT item 16.
4. Confirm the public Privacy/Terms/Help pages; enter the metadata; take screenshots.
5. Archive, upload to TestFlight, test, then submit.
