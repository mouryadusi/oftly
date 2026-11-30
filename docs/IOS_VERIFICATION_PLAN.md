# iOS verification plan (nothing below has been run)

**Fact:** the SwiftUI app in `ios/` has never been compiled, launched or tested. This sandbox is Linux with no Xcode, simulator, signing identity or Apple account. Static checks only (`tests/test_ios_contract.py`: API paths, field names and Info.plist keys match the back end; brace balance).

## What is required, and who has it
| Need | Why |
|---|---|
| A Mac with the current Xcode and iOS SDK | `xcodegen generate` then build; Swift compiler errors are expected on the first compile because the code was written without one |
| Apple Developer Program membership | Signing, TestFlight, App Store Connect |
| A real HTTPS API host | Set `OFTLY_API_BASE` in `ios/Config/Release.xcconfig` (the app refuses to contact a server while it still contains the placeholder; whether a plain-http address is rejected in Release has not been checked) |
| At least one physical iPhone (and an iPad if iPad is to be supported; the project is iPhone-only today) | Camera, photo library, haptics, performance, Dynamic Type and VoiceOver cannot be judged in a simulator alone |

## Acceptance steps, in order (record each as PASS/FAIL with the Xcode version and device)
1. `cd ios && xcodegen generate && xcodebuild -scheme OFTLY -destination 'generic/platform=iOS Simulator' build`. Fix compile errors; treat warnings about real issues as defects.
2. `xcodebuild test` for `OFTLYTests` (6 decoding tests exist; they will need extending for the 5.x fields: `section`, `slot`, `story`, `advice`, `anchor`).
3. Run against a real staging server (not the stand-in API): register, age band, log in, add garments with camera and library photos, edit, delete, Style Me, Style around this piece, save, plan, diary, memory, learning off, forget pairing, export, logout, relaunch (session persists), expired session, delete account then confirm login fails.
4. Release build with signing; archive; validate; upload to TestFlight; install on a device; repeat step 3 on the device.
5. Accessibility: VoiceOver pass on every screen, largest Dynamic Type, Reduce Motion, light and dark.
6. Performance: Instruments (Time Profiler, Allocations, Leaks) on a 200-garment account; cold-start time; scroll smoothness of the stand.
7. App Store Connect: privacy answers from `docs/PRIVACY_COMPLIANCE.md` and `docs/APP_STORE_SUBMISSION_CHECKLIST.md` (verify they still match), screenshots from the running app, review notes with a demo account.

## Feature parity with the web app (from a source search, not from running anything)
| Feature | iOS source | Web |
|---|---|---|
| Stand, rack, accessories, hanger detail, edit, delete | present | present |
| Style Me, Not for me, plan | present | present |
| Style around this piece | present | present |
| Layering display (jackets/coats in outfits) | no layer-specific UI; layered pieces would appear as ordinary outfit pieces | present |
| Price per wear | **absent** (no occurrence in the iOS source) | present |
| Interactive 3D clothes rail | **absent** | present (web) |
| Photo recognition suggestion | the response field is decoded; no model exists on any platform | slot only |

## 3D on iOS: assessment
SceneKit or RealityKit can render a rail with hangers; the open questions are device performance and, above all, what the garments are textured with. A flat photo on a hanging plane is honest; a 360-degree turn is not available from one photograph and OFTLY will not fake it. Genuine rotation needs either multi-angle photos taken by the person (a guided capture flow, then a turntable viewer of the real photos) or licensed 3D garment assets. Recommended next step on iOS, after the app compiles: a SceneKit rail with photo-textured hangers, measured on a mid-range device, with a plain list fallback when Reduce Motion is on or the frame rate drops.
