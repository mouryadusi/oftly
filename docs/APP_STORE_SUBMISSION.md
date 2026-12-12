# App Store submission pack (draft for the owner to enter in App Store Connect)

Nothing here has been entered, uploaded or submitted. Apple's requirements change: re-read the current App Review Guidelines and App Store Connect help before submitting (this pass had no access to Apple's documentation, so treat the checklist as derived from the app's behaviour, not from a fresh reading of Apple's pages).

## Facts derived from the app
- Account: email, password, first name, age range (never a birth date; under 13 blocked). Account deletion is in-app (Settings > Delete my account, password required) and also deletes photos.
- Data held by the server (linked to the account): email, name, age range, wardrobe items and photos, outfits, diary, preferences, style feedback, optional home city. No advertising, no analytics SDK, no tracking, no third-party SDKs in the app.
- Third party: Open-Meteo receives only a **place name**, only if the person turns weather on (done by our server, not the app).
- Notifications: only an optional, on-device daily reminder (a local notification, no push entitlement, no server involved). The system permission prompt appears only when the person turns it on in Settings.
- Permissions: Camera (only when the person taps Take a photo). Photo library uses the system picker, no permission string. No location, contacts or microphone.
- Encryption: HTTPS only. `ITSAppUsesNonExemptEncryption` is false; confirm this answer yourself in App Store Connect.
- Payments, subscriptions, user-generated public content, messaging: none.

## App Privacy answers (derived; verify)
Data **collected and linked to the user**, not used for tracking: Contact Info > Email Address; Contact Info > Name; User Content > Photos or Videos; User Content > Other User Content (garment details, outfits, notes). Purpose: App Functionality. Optional city name: treat as Coarse Location > App Functionality if the person enables weather (decide with your own counsel; the app's privacy manifest currently lists the four types above only). Tracking: No. Privacy manifest: `ios/OFTLY/Resources/PrivacyInfo.xcprivacy` (UserDefaults CA92.1 declared).

## Metadata (draft)
- Name: OFTLY. Subtitle (30 chars): `Your digital wardrobe stylist`
- Promotional text: `Outfits from the clothes you already own. Plan, log and refresh your wardrobe.`
- Description: OFTLY is a digital wardrobe and outfit-planning app. Photograph or add your clothes, and OFTLY suggests outfits only from what you actually own, using colour, formality, occasion, season and your own feedback. Plan a look for a day or a trip, compare two looks in Face-Off, see which pieces you never wear, and keep a diary of what you wore. Weather is optional and off by default. Your photos stay private to your account, and you can delete everything at any time. OFTLY does not sell your data and has no advertising.
- Keywords (100 chars): `wardrobe,outfit,closet,stylist,fashion,planner,capsule,lookbook,clothes,style`
- Do **not** claim AI recognition or brand detection: no recognition model is configured on the server today.
- Age rating: no objectionable content; user data stays private. Answer the questionnaire from that.
- Support URL: https://oftly.onrender.com/#/help. Privacy URL: https://oftly.onrender.com/#/privacy. Terms: https://oftly.onrender.com/#/terms. **Check that these pages load without signing in and contain real, final text before submitting.**

## Screenshot storyboard (6.9" and 6.5" iPhone; capture from a real build)
1. Style Me: "Outfits from what you own". 2. Closet: "Your whole wardrobe, in one place". 3. Look detail: "See what you can already wear". 4. Face-Off: "Teach it your taste". 5. Refresh: "Wear more of what you own". 6. Planner and diary: "Plan it. Log it."
Use a demo account with realistic, non-personal photos. Screenshots were NOT produced here (no simulator).

## Review notes
Provide a demo account (email and password you create on the live server; do not put it in the repo). Notes: "OFTLY is a native wardrobe app. Sign in with the demo account. Camera is used only for Take a photo. Account deletion: You > Settings > Delete my account. Weather is optional and off by default. Clothing recognition is not enabled in this version."

## Checklist
| Item | Status |
|---|---|
| App completeness, no placeholders | IN PROGRESS (not verified on device) |
| Account deletion in app | REVIEWED in code; NOT TESTED on device |
| Privacy policy / terms / support pages public and final | NOT TESTED |
| Camera usage string | PASS (present, updated for outfit log) |
| Privacy manifest | PASS (static test) |
| App icon 1024 no alpha | PASS (static test) |
| Launch screen | REVIEWED (colour + logo in project.yml); NOT TESTED visually |
| Export compliance answer | Owner to confirm |
| Sign in with Apple | Not applicable (no third-party login) |
| Screenshots, metadata entry, demo account, age rating | NOT DONE (owner) |
| TestFlight test | BLOCKED |

## Icon and screenshot specifications (check Apple’s current sizes in App Store Connect before capture)
- App icon: one 1024 × 1024 px PNG, no alpha, no rounded corners (the system rounds it). Present at `ios/OFTLY/Resources/Assets.xcassets/AppIcon.appiconset/icon-1024.png`; checked by a static test (PASS). Looks on a real device: NOT TESTED.
- Screenshots: capture from a Release or Debug build in the simulator or on a device. iPhone only (the app is iPhone-only). Provide the largest iPhone size class App Store Connect requires (currently 6.9"; the 6.5" set is accepted as the fallback). 2 to 10 screenshots, PNG or JPEG, no alpha, portrait. Use a demo account with realistic non-personal photos; show no real e-mail address.
- Suggested capture order is the storyboard above, plus Accessibility (colour-vision presets) and Add from photos only if a recognition model is live (otherwise do **not** show cut-outs: the app would say “not available”).
- Status: icon PASS (static); screenshots NOT DONE (no simulator here).

## Privacy disclosures (App Privacy questionnaire + privacy policy)
- Collected, linked to the user, not for tracking: e-mail, name, age range, photos, garment/outfit content, optional city. Purpose: app functionality. No third-party analytics or advertising SDK; no tracking; `NSPrivacyTracking` is false.
- Accessibility settings stay on the device (UserDefaults, reason CA92.1 declared in `PrivacyInfo.xcprivacy`); they are not sent to the server and are not health data collected by OFTLY. The presets are named after conditions for convenience only; the privacy text must not imply diagnosis or medical use.
- Server-side recognition (if the operator enables it) processes the photo on the operator’s own server; no third-party recognition API is called. Describe this accurately in the policy only once a model is actually configured.
- The policy pages must load unauthenticated and be final before submission (NOT TESTED).

## How a reviewer verifies account deletion
1. Create a throw-away account in the app (age range required). 2. Add one item with a photo. 3. You > Settings > Delete my account, enter the password, confirm “Delete forever”. 4. The app returns to the sign-in screen. 5. Try to sign in again with the same e-mail and password: it must fail. 6. (Operator) confirm the folder `data/users/<id>` is gone; the server logs `account_deleted_residue` if anything was left. Automated version: `OFTLYAccountUITests.testAccountDeletionRemovesTheAccount` (disposable account; NOT TESTED).

## TestFlight checklist
- [ ] `xcodegen generate`, clean build, all unit tests pass on a Mac
- [ ] `OFTLYAccountUITests` pass against a test server and test account
- [ ] Build number incremented; archive Release; upload to App Store Connect; processing finished
- [ ] Export compliance answered (HTTPS only; `ITSAppUsesNonExemptEncryption` false)
- [ ] Internal testers: sign up, add item (hand and link), Style Me, Face-Off, Refresh, Discover, Collections, Planner/diary, Accessibility presets incl. colour vision, Settings export, sign out, account deletion
- [ ] Device matrix: smallest and largest supported iPhone, light/dark, Dynamic Type at the largest sizes, VoiceOver, Reduce Motion
- [ ] Privacy and support URLs load; demo account for review created and noted in App Review notes
- [ ] No claim of AI recognition in the listing unless a model is live and evaluated (see `scripts/eval_recognition.py`)
