# OFTLY R4 UI transformation: status

**Honest status:** every change below is SwiftUI source. None of it has been compiled, run, or screenshotted (no macOS/Xcode in this environment).
Before/after screenshots, the Xcode build log and the iOS test results are **BLOCKED** until you run the steps in `docs/E2E_TEST_PLAN.md` on a Mac.
Source changes are not proof of visual improvement; judge the screens on the simulator.

## Design system ("Atelier")
- `ios/OFTLY/Core/Premium.swift` (new): `PageHeader` (tracked eyebrow, serif title, italic tail), `SectionHeader`, `SearchField`, `PremiumEmpty`, `PremiumError`, `StepIndicator`, `PaletteCover`, `softCard`, `photoFrame`.
- `Core/Theme.swift`: capsule Primary/Quiet buttons, soft-shadow cards (18pt radius), paper-tinted chips, translucent tab bar. All legacy `oftlyCard()` screens inherit the new card.
- Motion goes through `Motion` (Reduce Motion safe).

## Screen by screen (R4 corrected)
| # | Screen | What it is now (source) |
|---|--------|-------------------------|
| 1 | Home | Dated editorial greeting with a photographic band of your newest garments; ask-for-a-look search; four quick actions (Add clothes opens the Add Clothes hub, Log outfit, Ask stylist, Planner); serif-numeral wardrobe summary; Today's pick with refresh, occasion chips, forecast card and restyled look cards; rails of shared garment cards; restyled insight cards and palette bar; real empty state |
| 2 | Wardrobe | PageHeader with count, capsule segmented control (Clothes/Shoes/Accessories), in-page search field, category chips, serif group headers, new `GarmentCard` (studio-lit portrait, favourite/status badges, colour dot, wear count), floating "Add clothes" button, floating selection bar, skeleton/empty/error states |
| 3 | Add Clothes | Hub sheet with a hero "Photos" card (Find, Cut out, Sort) and rows for product link / by hand; garment editor rebuilt as photo card, product-link card and details card with labelled fields and a bottom Save button; welcome sheet redone |
| 4 | AI Photo Recognition | Dashed "Choose photos" drop card, photo grid with rotate/remove, 4-step indicator, progress card, review cards with selection ring, confidence bar labelled "model score", inline category check with alternatives, floating add bar with Undo, correction sheet rebuilt |
| 5 | Garment Details | 420 pt hero photo, eyebrow header, attribute chips, detail/wear-history/outfit cards, skeletons |
| 6 | Discover | search field, chips, masonry of palette covers, save heart, skeleton/empty/error |
| 7 | Collections | 2-column mosaic cards, create via alert, detail restyled, save-to-collection sheet rebuilt |
| 8 | Outfit Log | PageHeader, 3-step indicator, photo frames, rebuilt correction sheet |
| 9 | AI Stylist | own tab, no auto-run, suggestions, "Understood" card, restyled look cards |
| 10 | Profile | redesigned; profile editor rebuilt from Form to cards |
| 11 | Settings | redesigned; Accessibility rebuilt from Form to preset/row cards |
| 12 | Onboarding | AuthHero, age step, welcome sheet |
| + | Face-Off, Refresh, Forecast, Diary, Saved outfits, Style guides, Style memory | all rebuilt on the shared system (no default Form/List screens remain) |

Removed as inconsistent: `MagHero`, `SectionTitle`, `oftlyCard`/`CardStyle`, `MenuRow`, `MenuGroup`, `EmptyState`, `ErrorState`. `tests/test_design_system_consistency.py` fails if they come back (a source guard, not a visual check).

## Changed Swift files (correction round, on top of the first R4 list)
Core/Premium.swift (GarmentCard, SegmentPill, QuickAction, LabeledField, Rail added), Core/Theme.swift (legacy components removed), OFTLYApp.swift (Home Add opens the hub), Views/TodayView, HomeComponents, WardrobeView, ExtractView, RefreshView, FaceOffView, ForecastCard, DiaryView, SavedOutfitsView, StyleGuidesView, MemoryView, AccessibilityView, ProfileView, LogOutfitView, DiscoverView, AuthView; OFTLYUITests (Home quick actions, Discover and Stylist checks; "Add item" is now "Add clothes").

## Compiled / tested / blocked / untested
| Item | Status |
|------|--------|
| Xcode generate + build | BLOCKED (no macOS/Xcode here). Nothing in this release has been compiled. |
| iOS unit tests and UI tests | BLOCKED. New UI assertions are written, not run. |
| Screenshots (before/after) | BLOCKED |
| Static project validator (32 checks) | PASS. Static only. |
| Bracket balance of all Swift files | PASS (script check, not a compile) |
| Offline backend suite (stand-in HTTP library) | PASS. Not real HTTP verification. |
| Design-system source guard | PASS (source only) |
| Navigation audit | Done by reading the source: every NavigationLink/destination resolves to a type that exists; Home Add now opens the hub. Not exercised on a device. |
| Real FastAPI/argon2 suite, HTTP smoke, model weights, accuracy, device camera/photo/VoiceOver/Dynamic Type, Render/Supabase, CI, App Store validation | BLOCKED or NOT TESTED |

## Remaining defects and risks
- First compile will probably report errors (generics, ViewBuilder inference). Send `build.log` and they will be fixed.
- Layout is unverified: card sizes, floating button over the grid, 150 pt rails and masonry heights may need tuning on a device.
- Discover still has no photographs (looks are palettes); no "trending" is shown.
- Free-form crop, web batch screen and closet duplicate marker are not implemented.
- Recognition has never run with a real model; auto-add stays off until the accuracy gate passes.
