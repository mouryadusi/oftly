# Security audit addendum, 5.0 (source review only)

Read with SECURITY_AUDIT_4_0.md. 5.0 added no authentication, session, upload or crypto code. It is **not** a penetration test and nothing was run against a live server (FastAPI is not installable here).

| Change | Review | Evidence |
|---|---|---|
| `GET /api/items?section=` | Value restricted by a regex (`clothes|shoes|accessories`), mapped to slots from a server constant, passed to SQL only as bound parameters | `tests/test_wardrobe_50.py` |
| `GET /api/items/{id}/usage` | Same `get_item` check as every item route (404 if unknown); runs inside the signed-in account's own SQLite file, so another account's ids do not exist there; bound parameters; results capped at 60 | `tests/test_wardrobe_50.py`; route listed in API_DOCUMENTATION.md and covered by `tests/test_ios_contract.py` |
| Migration 8 (new categories) | `INSERT OR IGNORE`, no deletes, custom categories untouched, runs per account database | old-database migration test |
| `CategoryIn.slot` now allows `outer`, `other` | Literal list, still validated | test_categories |
| Web: Hanger/Delete dialog text built from server data | Escaped with the app's `E()` helper; no `innerHTML` with unescaped values in `wardrobe.js` (review, plus no-page-error browser checks) | wardrobe_ui |
| iOS: new screens | Use the existing cookie+CSRF client; no new storage; no secrets; `tests/test_ios_contract.py` checks every route/method and the absence of keys | contract test |

Unchanged and still **NOT VERIFIED over HTTP**: CSRF, cookie flags, security headers, rate limits, account deletion, per-account isolation over HTTP. Dependency vulnerability scan not run (no network).
