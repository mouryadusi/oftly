# Deploying OFTLY 3.0

**Status:** the steps below are written from the code and config in this repository. The Dockerfile, docker-compose.yml and Caddyfile have **never been built or run** (the authoring sandbox had no Docker, no PyPI and no internet). Do a dry run on a staging host before real users.

## 1. Requirements
Python 3.12+, `pip install -r requirements.txt` (dependencies are `>=` ranges, not a lock file; generate and commit one with `pip freeze` after your first good install), HTTPS in front of the app.

## 2. Environment (`.env`, see `.env.example`)
| Variable | Production value |
|---|---|
| `OFTLY_DATA` | a persistent directory (holds `accounts.db` and `users/<id>/`) |
| `OFTLY_COOKIE_SECURE=1` | always, once served over HTTPS |
| `OFTLY_PUBLIC_URL` | `https://your-domain` (password-reset links) |
| `OFTLY_ALLOWED_HOSTS` | your domain (Host header allow-list) |
| `OFTLY_INVITE_CODES` | set while in private beta |
| `OFTLY_MAIL=smtp` + `OFTLY_SMTP_*` | needed for password-reset email; without it reset links are not delivered |
| `OFTLY_DEBUG`, `OFTLY_ENABLE_DEMO` | leave **unset** (they expose /docs and sample endpoints) |

## 3. Run
Direct: `cd backend && uvicorn app.main:app --host 127.0.0.1 --port 8000` behind a TLS reverse proxy.
Compose: `docker compose up -d --build` starts the app plus Caddy (automatic HTTPS). Edit the domain in `Caddyfile` first. The image runs uvicorn with `--no-proxy-headers`; the app itself reads `X-Forwarded-For` only from peers listed in `OFTLY_TRUSTED_PROXIES` (compose sets the private ranges). Do not publish port 8000, or anyone who can reach it from a private range can spoof their address.

Check: `curl https://your-domain/api/health` → 200 (process up) and `/api/ready` → 200 (database reachable; point the load balancer at this). Logs are JSON on stdout with credentials, tokens, emails and IPs redacted. Set `OFTLY_ALERT_WEBHOOK` (https) to receive lockout alerts. Shutdown: SIGTERM lets uvicorn finish in-flight requests. Logs go to stdout/stderr (`docker compose logs oftly`); unhandled errors are logged under the `oftly` logger and users only see a generic 500. Passwords are never logged.

## 4. Backups and recovery (see `BACKUP_AND_RECOVERY.md`; use `OFTLY_BACKUP_PASSPHRASE_FILE` for encryption)
```
./scripts/backup.sh                       # or: python -m app.backup backup --data $OFTLY_DATA --to /backups
python -m app.backup verify /backups/<stamp>
python -m app.backup restore /backups/<stamp> --data $OFTLY_DATA --replace   # stop the app first
```
Backup uses SQLite's online-backup API (safe while the app runs), copies photos, and verifies with `PRAGMA integrity_check`. Restore verifies first, refuses a non-empty target without `--replace`, and moves the old data to `.before-restore-<time>` instead of deleting it. Schedule it (cron) and copy backups off the host.
**Retention note:** a deleted account is removed from live data immediately but remains in older backups until they expire. State your backup retention in your privacy policy and rotate accordingly.

## 5. Admin
`python -m app.admin list-users | reset-link | revoke-sessions | delete-user | new-invite`.

## 6. Upgrades
Database migrations run automatically per account database on first access. Back up before upgrading. The service worker uses a versioned cache name (`oftly-shell-v8`); bump it when shipping shell changes.

## 7. Native apps
Not built. No iOS/Android project could be produced or tested in the authoring environment. See `IOS_PREPARATION.md`, `ANDROID_READINESS.md`. The PWA install path is the only supported route today.

## 5. Persistent storage: why wardrobes can vanish (read this first)
OFTLY keeps everything in files under `OFTLY_DATA` (`accounts.db`, `users/<id>/oftly.db`, `users/<id>/media`). **If that folder is not on durable storage, every account and wardrobe is deleted whenever the host replaces the container (each deploy, restart, or an idle instance being recycled).** Symptoms match the reported bug: sign up, add clothes, come back later, everything is gone.
- Hosted platforms (Render, Fly, Heroku-style): attach a **persistent disk/volume** and mount it at the data path; see `deploy/render.example.yaml` (unverified example). On Render a disk requires a paid instance type.
- The server now **detects** this: at start it logs `startup: storage=<persistent|unverified|local> accounts=<n>` and, on a hosting platform where the folder is not a mount point, a loud warning. `/api/ready` returns `"storage"` too. A sudden `accounts=0` after a deploy proves the data was wiped.
- `OFTLY_STORAGE_PERSISTENT=1` confirms durable storage that is not itself a mount point (for example a sub-folder of a mounted disk). `OFTLY_REQUIRE_PERSISTENT_STORAGE=1` makes `/api/ready` return 503 until storage is durable, so a deploy with no disk never goes live.
- Whether the current live site (`https://oftly.onrender.com`) has a disk **could not be checked from the authoring sandbox**. Check the Render dashboard (Disks), then the startup log line above.
- Logging out never deletes data; only "Delete all my data" and "Delete account" do (covered by tests).
