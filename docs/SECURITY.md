# OFTLY security

This document describes the controls that exist in the code and how each was checked. **It is not a security audit.** No independent assessment or penetration test has been done. Automated tests show that specific behaviours work; they do not show that nothing else is wrong. The older, longer `SECURITY_REPORT.md` (v0.4) is kept for its control-by-control test mapping.

## Verification status in plain terms
* **Executed here:** engine, service, handler-level and file-level tests (`scripts/test_offline.sh`) and real-Chromium browser suites against a stand-in API (`scripts/test_browser_offline.sh`). Handler tests call route functions directly with stubbed FastAPI and a stubbed password hasher.
* **Not executed here:** the HTTP-level suites (`tests/test_auth.py`, `test_api.py`, `test_v2_api.py`, ...) because FastAPI, uvicorn and argon2 could not be installed. That includes real middleware, CSRF, rate-limit-over-HTTP and header tests. **Run `./scripts/test.sh` on a machine with the dependencies before trusting a deployment.**
* **Never verified:** behaviour behind a real reverse proxy and TLS certificate, a real alert webhook, a real SMTP server, a physical phone.

## Request path
`LocalGuard` (host allow-list, cross-site write refusal, headers) → `BodyLimit` (1 MB JSON, 10 MB uploads, length-less bodies refused) → `AuthGuard` (session, CSRF, binds the account's data folder) → route. Authorisation is decided on the server from the session; nothing relies on the front end.

## Controls
| Area | What exists | Where |
|---|---|---|
| Passwords | Argon2id, 12–128 characters, common-password and email-name checks, equal-cost hash for unknown emails | `auth.py` |
| Sessions | 256-bit random token, only its SHA-256 stored, HttpOnly + SameSite=Lax cookie (Secure with `OFTLY_COOKIE_SECURE=1`), 7-day idle and 30-day absolute expiry, revoked on logout, logout-all, password change, reset, deletion | `auth.py` |
| CSRF | SameSite cookie, Origin check, double-submit header on every state-changing `/api` call | `auth.py`, `security.py` |
| Isolation | One SQLite file and one photo folder per account, chosen from the session; there is no `WHERE user_id` to forget. Original outfit photos live in a folder no route serves | `config.py`, `db.py` |
| Brute force | Per-IP and per-account sliding windows, 15-minute lockout persisted in the database, registration and reset limits. Windows are in memory (single process) | `auth.py` |
| SQL injection | Parameterised queries; identifiers (table names) come from fixed lists only. Hostile search strings are tested | `tests/test_security_30.py` |
| XSS | Strict CSP (`script-src 'self'`), user text rendered as text | `security.py`, browser tests |
| Uploads | Decode-verified images only, size and pixel caps, re-encode, EXIF/GPS stripped, random file names, per-account quota | `images.py`, `main.py` |
| Idempotency | `Idempotency-Key` header on item creation, outfit creation and wear logging: same key and body returns the stored result for 24 h, same key with a different body is 409, a request still running is 409, failures are not cached | `idempotency.py` |
| Retries | The browser retries only GETs and idempotent creates, at most 3 attempts, exponential backoff with jitter | `frontend/app.js` |
| Age | Age band (`under_13`, `13_17`, `18_plus`) stored, never a birth date. Under-13 sign-up is refused. Existing accounts are asked once | `auth.py` |
| Logging | JSON logs with credential, token, cookie, email and IP-like fields redacted by key and by pattern. Request bodies are never logged | `seclog.py` |
| Alerts | Account lockout and invite guessing emit a log event and, if `OFTLY_ALERT_WEBHOOK` (https only) is set, a small JSON POST with no email or IP, rate-limited per event | `seclog.py` |
| Audit log | Event, time and a keyed HMAC tag of the IP (not the IP), deleted after `OFTLY_AUDIT_RETENTION_DAYS` (90) | `auth.py`, `netinfo.py` |
| Export / deletion | `GET /api/export` returns account details (never the password hash), wardrobe, outfits, diary, photo logs and preferences; `GET /api/export/backup` adds photos including originals; `DELETE /api/data` clears wardrobe data and photos; account deletion removes the whole account folder, sessions and tokens | `main.py`, `auth.py` |
| Backups | `scripts/backup.sh` encrypts with gpg (AES-256, symmetric) when `OFTLY_BACKUP_PASSPHRASE_FILE` is set; without it a plain backup is made and a warning printed | `scripts/` |

## Trusted proxies and IP addresses
See `PRIVACY.md`. Short version: the app uses the connecting address, and trusts `X-Forwarded-For` only when the connecting peer is in `OFTLY_TRUSTED_PROXIES` (right-most untrusted hop). The Docker image starts uvicorn with `--no-proxy-headers` so the app, not uvicorn, decides. **This was tested with unit tests on `netinfo.client_ip`, not on real infrastructure.** If you run it wrongly (e.g. publish the app port directly while trusting private ranges) clients can spoof their address and dodge rate limits.

## Database least privilege
SQLite has no users or roles. The mitigation is operating-system level: run the service as an unprivileged user that owns only the data folder (the Docker image does), keep the folder mode 700, and keep backups off the data volume. Do not claim database-level role separation; it does not exist.

## Known gaps
See `ISSUES.md`. The important ones: no independent audit; no email verification, MFA or passkeys; in-memory rate limiter (one process only); registration reveals whether an email exists; CSP allows inline styles; no encryption at rest beyond disk encryption; teen accounts get no extra restrictions beyond the age band being stored; the alert webhook has not been tried against a real service.

## Reporting a problem
Use `OFTLY_SUPPORT_CONTACT` (shown on the Help page). Handling steps are in `INCIDENT_RESPONSE.md`.
