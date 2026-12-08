# OFTLY R4 UI transformation: status

**Honest status:** every change below is SwiftUI source. None of it has been compiled, run, or screenshotted (no macOS/Xcode in this environment).
Before/after screenshots, the Xcode build log and the iOS test results are **BLOCKED** until you run the steps in `docs/E2E_TEST_PLAN.md` on a Mac.
Source changes are not proof of visual improvement; judge the screens on the simulator.

## Design system ("Atelier")
- `ios/OFTLY/Core/Premium.swift` (new): `PageHeader` (tracked eyebrow, serif title, italic tail), `SectionHeader`, `SearchField`, `PremiumEmpty`, `PremiumError`, `StepIndicator`, `PaletteCover`, `softCard`, `photoFrame`.
- `Core/Theme.swift`: capsule Primary/Quiet buttons, soft-shadow cards (18pt radius), paper-tinted chips, translucent tab bar. All legacy `oftlyCard()` screens inherit the new card.
- Motion goes through `Motion` (Reduce Motion safe).

## Screen by screen
| # | Screen | Changed in source | State |
|---|--------|-------------------|-------|
| 1 | Home | hero/summary/tiles from R3, new card style | partly redesigned; sections still use legacy headers |
| 2 | Wardrobe | PageHeader with count, serif group headers, PremiumEmpty/PremiumError | partly redesigned; grid card unchanged from R3 |
| 3 | Add Clothes | hub from R3, new buttons | R3 layout + new button/card style |
| 4 | AI Photo Recognition | PageHeader, 4-step indicator, PremiumError/Empty, photo frames | restyled; flow logic unchanged |
| 5 | Garment Details | 420pt hero, eyebrow header, attribute chips | restyled |
| 6 | Discover | search field, chips, two-column masonry of palette covers, save heart, skeleton/empty/error | rebuilt |
| 7 | Collections | 2-column grid of mosaic cards, create via alert, empty/error | rebuilt |
| 8 | Outfit Log | PageHeader, 3-step indicator, photo frames, PremiumEmpty when unavailable | restyled |
| 9 | AI Stylist | own tab; no auto-run on open; suggestions, "Understood" card, restyled look cards | rebuilt (rule-based, not a language model) |
| 10 | Profile | redesigned | done in source |
| 11 | Settings | redesigned | done in source |
| 12 | Onboarding | AuthHero + welcome sheet | done in source |

Navigation is now Home / Closet / Discover / Stylist / You. Face-Off and Refresh moved under You > Tools. The tab-name assertions in `tests/test_ios_contract.py` and `OFTLYUITests` were changed to match this deliberate navigation change (not weakened).

## Changed Swift files
Core/Premium.swift (new), Core/Theme.swift, OFTLYApp.swift, Views/AskView, AuthView, DiscoverView, ExtractView, LogOutfitView, LooksView, ProfileView, SettingsView, WardrobeView.

## Remaining defects / not done
- Not compiled: expect some compile errors on first build; send `build.log`.
- No screenshots. Discover has no photographs (looks are palettes); no "trending" data is shown because none exists.
- Home section headers, closet grid card, FaceOff, Refresh, Forecast, Diary still use legacy headers (cards already inherit the new style).
- Free-form crop, web batch screen and closet duplicate marker are not implemented.
- Recognition: no real model has run; accuracy is unmeasured; auto-add stays off until the evaluation gate passes.
- Crash reporting, Render/Supabase checks, CI runs, device camera/VoiceOver/Dynamic Type tests, App Store validation: BLOCKED / NOT TESTED.
