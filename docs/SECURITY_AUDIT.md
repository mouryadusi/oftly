# OFTLY security audit (code review pass, 2026-12-01)

Scope: backend (`backend/app`), web app, iOS app (`ios/`). Method: reading the code and the existing tests. **No penetration test, no dependency scan and no dynamic test was run in this pass** (the backend test suite could not run: see TESTING_GUIDE.md). Status labels: PASS = verified by an executed check, REVIEWED = read in code only, NOT TESTED, BLOCKED.

| # | Area | Finding | Severity | Status |
|---|---|---|---|---|
| 1 | Passwords | Argon2id via argon2-cffi, equal-cost hash for unknown emails (`auth.py`) | OK | REVIEWED |
| 2 | Sessions | Session cookie HttpOnly, SameSite=Lax, Secure on HTTPS, absolute lifetime; server-side revoke on sign-out | OK | REVIEWED |
| 3 | CSRF | Double-submit cookie `oftly_csrf` + `X-CSRF-Token` enforced by middleware for unsafe methods; the iOS client sends it | OK | REVIEWED |
| 4 | Authorization / IDOR | Each account has its own SQLite file and media folder; middleware binds the data directory to the authenticated user, so there is no cross-account id to guess | OK | REVIEWED (existing tests `test_security_30.py`, `test_integrity.py` NOT RE-RUN) |
| 5 | Photos | `/media/*` requires authentication, names validated against a strict pattern (no traversal), served `Cache-Control: private`, images re-encoded and location data stripped | OK | REVIEWED |
| 6 | Rate limiting | Registration, login (per IP and per account), reset, password change, delete-account, import-url, log-outfit | OK | REVIEWED |
| 7 | Headers | CSP, nosniff, no-referrer, frame deny, HSTS, no-store for API | OK | REVIEWED |
| 8 | Account deletion | Present in the web app and the iOS Settings screen (password re-entry). Residual-file cleanup is covered by existing tests that were NOT RE-RUN here | OK | REVIEWED |
| 9 | iOS secrets | No keys, tokens or third-party SDKs in the app (static test `test_ios_contract.py`) | OK | **PASS** (executed) |
| 10 | iOS transport | HTTPS only, no ATS exceptions in Release (static test) | OK | **PASS** (executed) |
| 11 | iOS session storage | The session cookie lives in the system cookie store (`HTTPCookieStorage`), not in app files; no token is written to disk or logged. Keychain is not used because no long-lived token is stored by the app | Low (design note) | REVIEWED |
| 12 | iOS image cache | In memory only; cleared when the app goes to the background | OK | REVIEWED |
| 13 | iOS display preferences | Text size and appearance stored in UserDefaults, device-only, declared in the privacy manifest (reason CA92.1) | Info | PASS (manifest check executed) |
| 14 | Weather | Opt-in, off by default; only a place name is sent by the server to Open-Meteo | Info | REVIEWED |
| 15 | Product-link import | Server fetches third-party pages on the person's behalf, capped at 30 per 10 minutes. `importer.py` allows only globally routable addresses (IPv4-mapped IPv6 included), re-checks every redirect (redirects are not auto-followed) and pins the connection to the checked address. Read in code; its tests were not re-run | OK | REVIEWED |
| 16 | Dependencies | No `pip-audit` / vulnerability scan run (no network to PyPI here) | Unknown | BLOCKED |
| 17 | `/media` Cache-Control | Server sends `private, max-age=3600`; older docs say no-store. Harmless but the privacy text should match | Low | REVIEWED |
| 18 | Image EXIF / privacy on log photos | Existing log pipeline re-encodes; not re-tested | Low | NOT TESTED |

No critical or high-severity issue was found by reading, but **this is not a substitute for a dynamic security test**. Item 16 (dependency scan) and a dynamic test on an isolated server must be done before public launch. Fixes made in this pass: none were needed in backend code; iOS changes were reviewed against the same list.
