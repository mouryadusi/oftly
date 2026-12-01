# App Store submission pack (draft for the owner to enter in App Store Connect)

Nothing here has been entered, uploaded or submitted. Apple's requirements change: re-read the current App Review Guidelines and App Store Connect help before submitting (this pass had no access to Apple's documentation, so treat the checklist as derived from the app's behaviour, not from a fresh reading of Apple's pages).

## Facts derived from the app
- Account: email, password, first name, age range (never a birth date; under 13 blocked). Account deletion is in-app (Settings > Delete my account, password required) and also deletes photos.
- Data held by the server (linked to the account): email, name, age range, wardrobe items and photos, outfits, diary, preferences, style feedback, optional home city. No advertising, no analytics SDK, no tracking, no third-party SDKs in the app.
- Third party: Open-Meteo receives only a **place name**, only if the person turns weather on (done by our server, not the app).
- Permissions: Camera (only when the person taps Take a photo). Photo library uses the system picker, no permission string. No location, contacts, notifications or microphone.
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
