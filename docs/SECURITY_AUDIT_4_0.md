# Security review for 4.0 (source review, not a penetration test)

**This is not a penetration test and the application must not be called penetration-tested.** One engineer-style pass over the code, plus the automated tests that exist. Nothing was attacked over a network and no production data was touched.

## Scope reviewed
`auth.py` (sessions, login, register, reset, age, deletion), `security.py`, `idempotency.py`, `netinfo.py`, `seclog.py`, all SQL in `main.py`, `service.py`, `outfit_log.py`, `outfit_extract.py`, upload handlers, `/media`, export and deletion routes, proxy handling, and the new iOS client (`ios/OFTLY/Core`).

## Findings
| ID | Topic | Result |
|---|---|---|
| S1 | SQL injection | Every query with user values is parameterised. The few f-string SQL spots interpolate only fixed lists or generated `?` placeholders (`facets`, item filters, `SORTS` lookup, export/delete table lists). Tested with hostile strings |
| S2 | Cross-account access / IDOR | Account data is chosen by session (separate database file and photo folder), so there is no id-based lookup across accounts. `/media/{name}` validates the name and reads only the caller's folder. Original outfit photos sit in a folder no route serves. Tested at handler and folder level; HTTP-level isolation suite **not run here** |
| S3 | Authentication bypass / fixation | A new random session token is issued at each login; only its hash is stored. No path accepts a client-chosen token. Not fuzzed |
| S4 | CSRF | Cookie clients need a double-submit header; Origin is checked when present. The iOS app sends no Origin and the CSRF header from the cookie. A request with neither cookie nor Bearer token gets 401. Over-HTTP behaviour not run here |
| S5 | Uploads | Decode-verified, size and pixel caps, re-encoded, EXIF/GPS stripped, random names, quotas. iOS client also down-scales to 1600 px |
| S6 | Information leakage | Errors are generic, logs redacted, no IPs in responses (tested) |
| S7 | Secrets | None in the repository or iOS app (tested statically). Production values come from an environment file kept out of the repo |
| S8 | CORS | No CORS middleware: browsers on other origins cannot read responses. The native app is not affected |
| S9 | Dependencies | `requirements.txt` uses `>=` ranges, not pins. A vulnerability scan could not run (no network). **Open** |
| S10 | Rate limiting | In-memory, per process. Correct for a single instance only. **Open** if scaled out |
| S11 | Account enumeration | Registration returns 409 for an existing email. Accepted trade-off, rate limited. **Open** |
| S12 | Password reset | Hashed single-use 30-minute tokens, newest only. Needs working SMTP in production; delivery untested |
| S13 | Transport | The app does not terminate TLS. iOS App Transport Security is left at its HTTPS-only default in Release |
| S14 | On-device storage | The session cookie sits in the system cookie store inside the app sandbox (cleared on sign-out); no photos or other tokens are written to app storage; in-memory image cache cleared on background and sign-out; exports written to the temporary directory with file protection |

## Not done
No dynamic testing, fuzzing, TLS scan, or third-party review. No certificate pinning (not needed for the threat model, and pinning risks lockouts). Accounts have no MFA or email verification.

## Recommended before launch
Pin and scan dependencies (`pip freeze`, `pip-audit`), run `./scripts/test.sh`, run an OWASP ZAP baseline against staging, and commission an independent review.
