# OFTLY iOS: website parity (branch `ios/web-parity`)

The native SwiftUI app was an independent re-implementation with its own tabs, palette and components. This change brings it in line with the live website (https://oftly.onrender.com/). It is **not** a WebView; every screen is native and uses the same backend API.

## What changed

| Website | iOS now |
|---|---|
| Header (wordmark, Add item), nav: Style Me, Closet, Face-Off, Refresh, You | Same five tabs and the same header on each tab |
| Maison palette (ivory, Deep Plum, Dusty Rose), light and dark | `Theme.swift` tokens, same hex values; dark mode follows the system |
| Fraunces headings, system body font | Fraunces bundled (OFL) and registered via `UIAppFonts` |
| Today: greeting, ask bar, occasion chips, outfits, insights, editorial rails | `TodayView` |
| Ask the stylist | `AskView` (rule-based, not a language model, labelled as such) |
| Closet grid with category groups, favourites, status | `WardrobeView` + `GarmentGrid`, restyled detail and editor |
| Face-Off with past picks | `FaceOffView` |
| Closet Refresh (underused, style differently, missing pieces, duplicates) | `RefreshView` |
| Profile (style profile, looks you loved, menus) | `ProfileView`, `PreferencesView` |
| Planner / diary | `DiaryView` ("Planner & diary"), plus Plan on saved outfits and on every look |
| Discover, look detail (what your closet can make), collections | `DiscoverView`, `LookDetailView`, `CollectionsView` |
| Add item from a product link | field in the Add item screen (fills empty fields only) |
| Log outfit from a photo (confirm, correct, undo) | `LogOutfitView` (needs the server's recognition model; says so when it is off) |
| Weather and destination/day planner | `ForecastCard` on Today; city and weather opt-in in Edit profile |
| Accessibility presets (low vision, cataracts, presbyopia, AMD, visual fatigue, protan/deutan/tritan/achroma colour vision, dyslexia, simple & calm, photosensitivity, tremor, Parkinson’s, arthritis, night, bright) | `AccessibilityView` + `Core/Accessibility.swift`: 17 presets that combine, temporary durations, fine-tune pickers, live preview, reset. Colour-vision palettes swap the interface colours and show colour names on closet items. Presets are comfort aids, not medical advice or clinically validated. Web options that only exist for mouse/keyboard (focus outline, steady clicks, dragging) are not needed on iPhone |
| Add garments from outfit photos (cut-outs) | `ExtractView` (You > Add garments from photos; Closet menu > Add from photos): 1 to 6 JPEG/PNG photos to `/api/extract`, results grouped added / already owned / failed. **Needs the server’s recognition model**; says “not available” without one |
| Style guides (8) | `StyleGuidesView`, generated from `frontend/guides.js` |
| Settings, Style memory, Saved outfits | restyled, unchanged behaviour |
| Help, Privacy, Terms, Community, Forgot password | the website's own pages in an in-app browser sheet |
| Sign in / create account | restyled; age range, forgot password, legal links |

## Not in the app yet (honest list)

A separate week-grid planner and the Get-the-app page. Cut-outs and outfit logging are built but only work once the server has a recognition model (none is configured today). See KNOWN_LIMITATIONS.md.

## Fixed configuration problems

- `Config/Release.xcconfig` pointed at a Supabase host and `YOUR_WEBSITE` placeholder URLs. It now points at https://oftly.onrender.com. `Legal` no longer falls back to apple.com; it falls back to the live website.
- `Info.plist` hard-coded version 1.0 / build 1. It now reads `MARKETING_VERSION` (5.3.0) and `CURRENT_PROJECT_VERSION` (11). Raise the build number for every upload.
- `build.log` and Xcode `xcuserdata` were committed; they are now ignored.
- A decoding test lacked the `section` field the server always sends; fixed.
- Bundle ID `com.mouryadusi.oftly`, team `22S2U95C2M` and automatic signing are unchanged.

## Verification status (read this)

Executed here: `tests/test_ios_contract.py` (7 checks, PASS) and `scripts/validate_ios_project.py` (31 static checks, PASS: bracket balance of every Swift file, no duplicate type names, fonts/assets/xcconfig/privacy manifest, every `/api` path matches a backend route, CI YAML parses, no TODO/print). Reviewed by reading: source review, brace/paren balance of every Swift file, every referenced type exists, JSON shapes checked against the backend code.
**Not verified (no macOS, Xcode or Swift compiler was available): compile, unit tests, simulator, device, Release archive, signed IPA.** Expect to fix a few small compiler errors on the first build.

## Build, test, archive (on your Mac)

1. `brew install xcodegen`, then `cd ios && xcodegen generate` (required: the committed `.xcodeproj` does not list the new files or fonts).
2. Open `OFTLY.xcodeproj`, choose an iPhone simulator, Product > Test. Fix any compiler errors.
3. Run the app in the simulator against the live site; walk each tab.
4. Product > Destination > Any iOS Device, Product > Archive (Release), then Distribute App > App Store Connect > Upload.
