# OFTLY security audit (code review + executed offline tests, 2026-12-02)

Scope: backend (`backend/app`), web app, iOS app (`ios/`). Method: reading the code and the existing tests. **Executed in this pass:** 385 offline backend tests pass (incl. `test_security_30`, `test_security_middleware`, `test_integrity`, `test_backup_encryption`, `test_outfit_extract`, `test_outfit_log`; 23 importer tests need real httpx and were not runnable). **Not run:** HTTP-level suites (need FastAPI/argon2), penetration test, dependency scan. Status labels: PASS = verified by an executed check, REVIEWED = read in code only, NOT TESTED, BLOCKED.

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
| 16 | Dependencies | No `pip-audit` / vulnerability scan run (no network to PyPI here). Mitigation for the owner: `pip install pip-audit && pip-audit -r requirements.txt` | Unknown | BLOCKED |
| 17 | `/media` Cache-Control | Server sends `private, max-age=3600`; older docs say no-store. Harmless but the privacy text should match | Low | REVIEWED |
| 18 | Image EXIF / privacy on log photos | Existing log pipeline re-encodes; not re-tested | Low | NOT TESTED |

| 19 | Dependency pinning | `requirements.txt` has lower bounds only (`fastapi>=0.110` ...), so builds are not reproducible and a vulnerable or breaking release could be pulled in. **Remediation (owner):** run pip-audit, then pin exact versions (and hashes) in a lock file. Not changed here because versions cannot be resolved without PyPI | Low | OPEN |
| 20 | Account deletion (re-read 2026-12-02) | `DELETE /api/auth/account` requires the password, is throttled (5 per 15 min), deletes the account row (cascading sessions/reset tokens), then `purge_user_dir` removes the whole per-account folder (database, media, private originals) and verifies it; failure is logged as `account_deleted_residue`, never silent; cookies cleared; audit log keeps no id | OK | REVIEWED (tests NOT RE-RUN over HTTP) |
| 21 | Auth boundary (re-read) | Pure-ASGI middleware authenticates every `/api/*` (except health/ready/config/engine/auth) and every `/media/*`, enforces CSRF for cookie sessions, binds the per-account data directory; static files are public and contain no user data | OK | REVIEWED |
| 22 | iOS debug base override | `OFTLY_UI_BASE` environment override exists **only under `#if DEBUG`** and only accepts https or localhost, so a Release build cannot be redirected | Info | REVIEWED |
| 23 | Accessibility settings storage | UserDefaults on device only, nothing sent to the server | Info | REVIEWED |

No critical or high-severity issue was found by reading, but **this is not a substitute for a dynamic security test**. Item 16 (dependency scan) and a dynamic test on an isolated server must be done before public launch. Fixes made in this pass: none were needed in backend code. Findings 16 and 19 remain open for the owner. A dynamic test on an isolated server with real dependencies is still required before public launch.

| 24 | Session persistence (2026-12-03) | Session cookie mirrored into the iOS Keychain (`AfterFirstUnlockThisDeviceOnly`), cleared on sign-out/401/deletion; never the password; only a 401 signs out | Info | REVIEWED (NOT TESTED) |
| 25 | Storage durability | Non-durable data folder on a hosted platform is now logged loudly; optional readiness gate | Medium (operational) | MITIGATED, owner must verify disk |
| 26 | First name validation | Server-side, control characters rejected, whitespace normalised | Info | DONE (HTTP tests NOT RUN here) |

## Addendum 2026-12-06 (batch recognition, auth, classification)
| # | Area | Finding | Status |
|---|---|---|---|
| A1 | Authorization | Batch jobs/drafts are per-account folders; a foreign job id is 404, a foreign token is rejected (`test_batch_extract`) | PASS (offline, route functions) |
| A2 | Abuse | 20 photos / 60 MB / 2 active jobs; throttles on create and confirm; 24 h purge | PASS (offline) |
| A3 | Data integrity | Idempotent confirm; duplicates re-checked against the closet; uncertain categories cannot be saved unconfirmed | PASS (offline) |
| A4 | Secrets | No ASC credentials, service-role key or model keys in the repo/iOS app; scan to be repeated on the ZIP | PASS (scan) |
| A5 | Logging | Diagnostics record endpoint/kind/status only, query and numeric ids stripped; no tokens or personal data | REVIEWED + iOS test written, not run |
| A6 | Swift safety | No `try!`/force-unwrap except a static regex and a type-guarded cast | REVIEWED |
| A7 | HTTP-level behaviour | Real FastAPI/argon2/httpx runs | BLOCKED |
| A8 | Dependency audit | `pip-audit` | BLOCKED (no PyPI) |
