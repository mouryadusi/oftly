# Unresolved issues at 5.0 (nothing hidden)

1. **iOS has never been compiled.** All 5.0 Swift (Theme, sectioned wardrobe, hanger detail, editor, Home, Style Me reject/plan, diary grid, five-tab layout) is unbuilt. Expect compile and layout fixes on the first Xcode build.
2. Everything in the 4.0 blockers list still stands: no `.xcodeproj`, signing, IPA, TestFlight, device testing, iOS screenshots, production host, legal approval.
3. **Original photographs are not stored byte-for-byte.** The server keeps a re-encoded, metadata-stripped copy (privacy by design). The brief asked to preserve the original upload.
4. **Partly fixed in 5.1.** Style Me now adds one jacket or coat when the destination or season is cool or the occasion is dressy (never in summer), and treats traditional clothing as a complete one-piece look. Still open: "Other clothing" is not combined; two-piece traditional sets must be stored as one item; layering is one outer layer only, chosen by colour, tags and formality (no warmth or fabric data).
5. No real HTTP end-to-end run (register, login, CSRF, logout, account deletion) in this environment.
6. No licensed recognition model: automatic category suggestions do not exist; the person classifies every item.
7. The older item page `#/item/ID` still exists beside the new hanger view (kept so existing links keep working).
8. Web screenshots use generated placeholder photographs.
9. With "learn colour pairs" off, observations are still counted (never used); this is the 3.0 design, stated plainly in Style memory.
10. iOS: no Home-screen "today's outfit" picker, no editing of diary entries beyond removal; no iPad layout; accessibility on iOS unverified.
11. Browser coverage: Chromium only.
12. A cycle-2 failure pair (picker "previous" button, home overflow check) was seen once and never reproduced; see TEST_RESULTS.md. Watch for them on a slower machine.
13. Time zones: clients now send their own day, but nothing has been run with a device clock in another time zone. The server still uses UTC for "today" in the unworn-days filter and the weekly tracker.
