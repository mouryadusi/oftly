# Troubleshooting

| Symptom | Likely cause | What to do |
|---|---|---|
| Accounts or photos vanish after a deploy | `OFTLY_DATA` is on an ephemeral filesystem | Attach a persistent disk and point `OFTLY_DATA` at it (docs/DEPLOYMENT.md). Check with a deploy, then sign in again. |
| Request returns 400 on a deployed host | Host not in `OFTLY_ALLOWED_HOSTS` | Add the public host name. |
| 429 "Too many attempts" | Rate limit or account lockout | Wait for `Retry-After`, or reset the password. Lockout events can alert via `OFTLY_ALERT_WEBHOOK`. |
| Google or Apple button missing on web | Provider not configured | Buttons show only when `GOOGLE_CLIENT_ID` / `OFTLY_APPLE_WEB_CLIENT_ID` and an https `OFTLY_APPLE_WEB_REDIRECT` are set (docs/WEB_SIGN_IN.md). |
| Provider button says it could not load | The browser cannot reach the provider script, or the CSP blocks it | Check network and that a provider is configured so the relaxed CSP applies. |
| Sign in with Apple fails on iOS | Capability or service not set up | See docs/APPLE_SIGN_IN.md; set `OFTLY_APPLE_SIGNIN=1` only after it works. |
| Colour filter returns "no outfits" | You own no core piece of that colour | Expected; the message says so. Add one or choose another colour. |
| Style option had no effect | Style is a nudge only | The response reports when it did not change the result. |
| Recognition returns nothing | Detector not installed or configured | Recognition is unverified; see docs/AI_RECOGNITION.md for install and `scripts/smoke_detector.py`. |
| Old UI after update | Service worker cache | Hard reload; the shell cache version is bumped on each release. |
| Docs test fails | Generated docs are stale | Run `python scripts/gen_docs.py`. |
| Xcode build fails | iOS code has not been compiled by me | Send `build.log` from docs/release/BUILD_AND_TEST_RESULTS.md. |
| Archive/upload error 90474 | Not reproduced | Needs an Archive on your Mac; commands are in docs/release/BUILD_AND_TEST_RESULTS.md. |
