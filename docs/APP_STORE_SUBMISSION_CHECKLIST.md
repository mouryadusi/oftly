# App Store submission checklist (updated for 4.0; see RELEASE_GATE.md for statuses)

> 4.0 adds a SwiftUI source tree in `ios/`, a privacy manifest, a camera permission string and drafted listing and review notes. It still has no verified build, so every build-dependent row below stays unchecked.

Every box is **unchecked on purpose** unless the evidence exists in this repository. OFTLY is **not App Store ready**.

| Item | State | Note |
|---|---|---|
| Xcode project / Capacitor wrap | not started | `IOS_BUILD_GUIDE.md` |
| Signing and provisioning | not started | Operator's Apple account; never put certificates in the repo |
| Verified Release build and archive | not done | The only evidence that counts |
| App icon (1024 px) and launch screen | web icons exist; native set not made | |
| Camera and photo-library usage strings | not written | Needed in `Info.plist` |
| Camera/photo permission handling | web file inputs only | Re-test inside a native web view |
| Privacy policy URL | draft text in app, needs legal review | `PRIVACY.md` describes behaviour |
| App Privacy "nutrition label" answers | draft below, not submitted | |
| In-app account deletion | exists (password-confirmed) | Guideline 5.1.1(v) |
| Age rating | not assessed | Under-13 sign-up is refused; answer the questionnaire honestly |
| Sign in with Apple | not required today | Only needed if another social login is added |
| Accessibility | custom audit only | Not VoiceOver- or device-tested |
| Support URL / contact | `OFTLY_SUPPORT_CONTACT` | Operator must set it |
| Screenshots and metadata | not prepared | |
| Crash-free release configuration | unknown | No native build, no crash data |
| Review notes and test account | not prepared | Do not put real credentials in the repo |

## Draft App Privacy answers (verify against your deployment)
Contact info (email, name): collected, linked to the user, for app functionality. User content (photos, wardrobe data): collected, linked, for app functionality. Identifiers/diagnostics: security logs only, IP kept as a keyed hash. Tracking: none. Third parties: none unless weather is enabled by the user (place name to Open-Meteo).
