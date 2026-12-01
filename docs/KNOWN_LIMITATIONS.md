# Known limitations and open items

Labels: BLOCKED = needs external access; NOT DONE = work not done; DECISION = chosen on purpose.

| Item | Status | Detail |
|---|---|---|
| iOS code has never been compiled or run | **BLOCKED** | No macOS/Xcode here. Expect small compiler errors on the first build. |
| Committed `.xcodeproj` is stale | **BLOCKED** | Run `xcodegen generate`; it does not list the new screens or the fonts until then. |
| Release archive, signing, IPA, TestFlight | **BLOCKED** | Needs your Mac and Apple account. |
| Backend test suite and browser suites | **BLOCKED** here | FastAPI and other packages could not be installed; run on your machine. |
| Clothing recognition model | **BLOCKED** | None is configured on the live server, so "Log outfit from a photo" and garment extraction report "not available" instead of guessing. Needs a licensed model file (see `docs/RECOGNITION_MODEL_EVALUATION.md`) and labelled photos for evaluation. |
| Garment cut-outs from a photo into the closet | NOT DONE | Only the outfit **log** flow exists in the app; the web "extract" flow needs the same model. |
| iPad | DECISION | iPhone only (`TARGETED_DEVICE_FAMILY: 1`). Layouts are phone-first; an intentional iPad design was not built. |
| Web accessibility presets (colour vision, dyslexia, tremor, ...) | DECISION | Replaced on iPhone by the system settings plus an in-app Appearance and minimum text-size screen. |
| Notifications | DECISION | The product has no push notifications; none are claimed or requested. |
| Subscriptions / payments | DECISION | The product has none. |
| Get the app page | DECISION | Not needed inside the app itself. |
| Discover looks have no photos | Design | Looks are written recipes drawn from a colour palette, as on the website. |
| Planner | Partial | The diary plus planning from looks and saved outfits. There is no separate week-grid planner screen like the website's. |
| Sign in with Apple | Not required | Only email and password; no third-party login. Re-check before submission if one is added. |
| Dynamic dynamic-type / VoiceOver / contrast audit | NOT TESTED | Labels and traits were added in code; no device or Accessibility Inspector pass. |
| Dependency vulnerability scan, dynamic security test | BLOCKED / NOT TESTED | See SECURITY_AUDIT.md item 16. |
| UI tests beyond the smoke set; networking unit tests | NOT DONE | See TESTING_GUIDE.md. |
