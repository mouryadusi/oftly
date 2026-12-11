# Known limitations and open items

Labels: BLOCKED = needs external access; NOT DONE = work not done; DECISION = chosen on purpose.

| Item | Status | Detail |
|---|---|---|
| iOS code has never been compiled or run | **BLOCKED** | No macOS/Xcode here. Expect small compiler errors on the first build. |
| Committed `.xcodeproj` is stale | **BLOCKED** | Run `xcodegen generate`; it does not list the new screens or the fonts until then. |
| Release archive, signing, IPA, TestFlight | **BLOCKED** | Needs your Mac and Apple account. |
| Backend test suite and browser suites | **BLOCKED** here | FastAPI and other packages could not be installed; run on your machine. |
| Clothing recognition model | **BLOCKED** | None is configured on the live server, so "Log outfit from a photo" and garment extraction report "not available" instead of guessing. Needs a licensed model file (see `docs/RECOGNITION_MODEL_EVALUATION.md`) and labelled photos for evaluation. |
| Garment cut-outs from a photo into the closet | **BLOCKED** (UI built) | `ExtractView` is implemented against `/api/extract` but cannot produce results until the operator configures a recognition model. Never run against a real model; accuracy unknown. |
| iPad | DECISION | iPhone only (`TARGETED_DEVICE_FAMILY: 1`). Layouts are phone-first; an intentional iPad design was not built. |
| Accessibility presets incl. colour vision | Implemented, NOT TESTED | 17 presets in `Core/Accessibility.swift`. Never compiled or checked with VoiceOver, Accessibility Inspector or colour-vision simulation. Not clinically validated; not a medical device. Colour changes apply when leaving the screen. |
| Notifications | PARTIAL | iOS has an optional on-device daily outfit reminder (local notification; written, not yet compiled or run on a device). There is NO remote push: nothing in the product has a server-side event to push, so no APNs key or push entitlement is requested. |
| Subscriptions / payments | DECISION | The product has none. |
| Get the app page | DECISION | Not needed inside the app itself. |
| Discover looks have no photos | Design | Looks are written recipes drawn from a colour palette, as on the website. |
| Planner | Partial | The diary plus planning from looks and saved outfits. There is no separate week-grid planner screen like the website's. |
| Sign in with Apple | Not required | Only email and password; no third-party login. Re-check before submission if one is added. |
| Dynamic dynamic-type / VoiceOver / contrast audit | NOT TESTED | Labels and traits were added in code; no device or Accessibility Inspector pass. |
| Dependency vulnerability scan, dynamic security test | BLOCKED / NOT TESTED | See SECURITY_AUDIT.md item 16. |
| Account UI tests (add item, Discover, collections, log outfit, sign out, account deletion) | Written, NOT TESTED | `OFTLYAccountUITests` skips without test credentials; never executed. Element labels were taken from the source and may need small selector fixes on the first run. |
| Networking unit tests | Written, NOT TESTED | `NetworkTests` covers CSRF, 401, retries, offline, error text. |
| Unpinned Python dependencies | OPEN (Low) | `requirements.txt` uses `>=` ranges. Pin after `pip-audit` on your machine (SECURITY_AUDIT item 19). |
| Importer tests (23) | BLOCKED here | They need real `httpx`; they failed only because a stand-in was used in the sandbox. Run on your machine. |
| Apple Vision on-device category hints | NOT DONE | Considered and not built: unevaluated accuracy; suggestion-only would be needed. |

| Sign in with Apple / Google / phone OTP / email verification | BLOCKED | Owner accounts needed; see AUTH_PROVIDERS.md |
| Persistent storage on the live host | UNKNOWN | Check the hosting disk; see DEPLOYMENT.md §5 |
| Colour accuracy on real photos | NOT MEASURED | scripts/eval_colour.py |
| Legal pages | Needs counsel review | Draft banner removed; not lawyer-reviewed |
| Xcode project is generated, not committed | By design | Run `bash ios/make_project.sh` first |
| Archive, export, IPA plist, upload, Apple validation | NOT TESTED | Needs your Mac; `docs/TESTFLIGHT_RUNBOOK.md` |
| iPad | Not supported (iPhone-only) | Layouts unverified; switching on needs the four orientations (prepared) and testing |
| Sign in with Apple | Implemented, unverified, off by default | Needs capability + `OFTLY_APPLE_SIGNIN=1`; token revocation on deletion not implemented |
| Supabase | SQL/adapter only; app not migrated | `docs/SUPABASE.md` |
| Premium redesign, logo, animations, stylist actions | NOT DONE | Needs a device to judge |
