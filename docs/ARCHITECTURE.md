# OFTLY architecture

```
frontend/ (static, no build step)      index.html · styles.css · a11y.css · a11y.js · fx.js · ui-auth.js · app.js · manifest.webmanifest · icons/ · fonts/
backend/app/
  main.py        routes (wardrobe, outfits, planner, insights, weather, export); middleware stack; serves the frontend
  auth.py        accounts DB, Argon2id, sessions, CSRF, rate limits, recovery, deletion, AuthGuard middleware
  security.py    LocalGuard (host/origin/headers/HSTS) and BodyLimit (request size)
  config.py      env settings and the per-request user context (selects the account's data folder)
  db.py          per-account SQLite schema + migrations (created on first use)
  engine.py / stylist.py / weather.py / images.py / importer.py   recommendation, narration, forecast, uploads, product import
  intelligence/  optional, loopback-only provider boundary (contract oftly.intelligence/1)
  admin.py       operator CLI
data/            accounts.db · users/<uuid>/oftly.db · users/<uuid>/media/*.jpg      (git-ignored)
tests/           pytest (backend, security, isolation, branding) · tests/frontend (real-browser + axe)
```
**Request path:** `LocalGuard → BodyLimit → AuthGuard → route`. AuthGuard resolves the session cookie (or Bearer token), enforces the CSRF header on state-changing calls, then sets the user context so `db.conn()` and `media_dir()` can only open **that account's** files. Routes outside `/api/auth/*`, `/api/health`, `/api/engine` and the static frontend return 401 without a session.
**Why SQLite per account:** isolation by construction and zero-ops for a small beta. Trade-offs (scale, backups, cross-account analytics) are in `SECURITY_REPORT.md` §3 and `LAUNCH_CHECKLIST.md`.
**Offline / failure behaviour:** network errors become a clear message and a banner; weather or intelligence failures degrade to the deterministic engine and never fabricate data.
**Mobile:** installable web app today (manifest, Home-Screen icons, safe areas). A native app is not started; a Capacitor wrap of this UI is the suggested first step (needs hosted HTTPS and an Apple Developer account).

## v0.5.0 additions
* `backend/app/service.py`: framework-free data layer and `style_me()`; `engine.diagnose()` explains empty results; `/api/outfits/generate` returns `diagnosis`.
* `frontend/content.js` (all Help/Privacy/Terms/Community/App text as data) and `frontend/pages.js` (renders it; no HTML is taken from content). `frontend/sw.js`: app-shell-only service worker.
* `config.support_contact()` validates `OFTLY_SUPPORT_CONTACT` (email or https URL); it is exposed via `public_config()`.

## 3.0 additions
* `netinfo.py` (trusted-proxy client IP, keyed IP tag), `seclog.py` (redacted JSON logs, alerts), `idempotency.py` (Idempotency-Key storage, migration 7), `/api/ready` (public readiness check, database reachable), age band on accounts (`POST /api/auth/age`).
* Request path is unchanged: `LocalGuard → BodyLimit → AuthGuard → route`. The Docker image runs uvicorn with `--no-proxy-headers`; the app trusts `X-Forwarded-For` only from `OFTLY_TRUSTED_PROXIES`.
* Features: photo outfit logger and diary (`docs/OUTFIT_LOGGER.md`), colour-pair learning, encrypted backups.
* **Deliberate non-goals, because they would add complexity with no benefit at this scale:** no connection pool (SQLite opens a short-lived connection per request, one file per account), no message queue (background work is request-scoped), no in-app load balancer (run several instances only after replacing the in-memory rate limiter; see ISSUES). Feature flags are plain environment switches (`OFTLY_ENABLE_DEMO`, `OFTLY_INTELLIGENCE`, `OFTLY_INVITE_CODES`, recogniser/segmenter model paths), not a flag service.
