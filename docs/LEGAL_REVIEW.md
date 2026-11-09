# Privacy Policy and Terms: what they claim, where it comes from, and what needs a lawyer

The in-app texts (`frontend/content.js`, shown at `#/privacy` and `#/terms`) were rewritten to describe what v0.5.0 actually does. They are **drafts. Nothing here is legal advice and nothing has been reviewed by a lawyer.** Every page carries a visible "Draft" banner.

## Where the privacy claims come from
| Claim | Implemented in |
|---|---|
| Each account has its own database and photo folder | `backend/app/db.py`, per-account `<data>/users/<uuid>/oftly.db` |
| Passwords hashed with Argon2id | `backend/app/auth.py` |
| Photos re-encoded, location metadata stripped | upload path in `main.py` (Pillow re-encode) |
| Weather off by default; only a place name sent to Open-Meteo | `weather.py`, `service.py` |
| No analytics, ads or AI services receive photos | no such code exists; verify again on every release |
| Offline cache holds only app files, never account data | `frontend/sw.js`, proven by `tests/frontend/pwa_check.py` |
| Account deletion removes the account's data | `main.py` delete route; see gap below |

## Known gaps the text states (or should keep stating)
* The audit log keeps rows (user id, IP, event) after an account is deleted and has no automatic expiry.
* No encryption at rest and no HTTPS from the app itself; the operator must provide HTTPS (`Caddyfile`).
* Backups made by the operator are outside the app's deletion.

## Needs a lawyer before public use
1. Governing law and venue (left deliberately unspecified in Terms §"Governing law").
2. Liability limits and warranty disclaimer wording per jurisdiction.
3. Age and children rules (GDPR Art. 8, COPPA and local equivalents); the drafts only say OFTLY is not directed at children.
4. Retention periods for audit logs and backups.
5. Who the "operator"/data controller is, and a real contact (`OFTLY_SUPPORT_CONTACT`; none is invented).
6. Rights requests (access, export, erasure) and breach-notification duties.
7. Cookie/consent wording (OFTLY sets only a session cookie and a CSRF cookie; confirm this is "strictly necessary" locally).
8. App-store privacy labels (Apple "nutrition label", Google Data safety) if native apps are ever published.
