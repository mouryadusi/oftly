# Production deployment guide

**Nothing has been deployed.** Deployment was not authorised and no host, domain or credentials exist. This guide and `deploy/production.env.template` are written from the code; follow `DEPLOYMENT.md` for the base steps and run the verification list below on a staging host first.

## Decisions
* **Database:** keep SQLite for **one** application instance (one file per account, online-backup API, tested backup and restore). It cannot be shared safely by several instances and the rate limiter is per process. If you need more than one instance or higher availability, migrate to PostgreSQL first; that is a real migration (replace `db.py`, per-account schema or `user_id` columns, re-test isolation) and is **not done**. Treat it as a launch-scale decision, not a launch blocker for a small first release.
* **Hosting shape:** one small VM, Docker Compose (app + Caddy), volume for `/data`, nightly encrypted backup copied off the host.

## Steps
1. Domain and DNS: an A/AAAA record to the host; ports 80 and 443 open; 8000 not published.
2. Copy `deploy/production.env.template` to a root-only file outside the repo, fill it in. Leave `OFTLY_INVITE_CODES`, `OFTLY_DEBUG`, `OFTLY_ENABLE_DEMO` unset. Set `OFTLY_TRUSTED_PROXIES` to the proxy network only.
3. `docker compose up -d --build`. Caddy obtains the certificate. Check `https://DOMAIN/api/health` (200), `/api/ready` (200), headers with `curl -sI`, and that the HTTP port redirects.
4. Create the App Review demo account (see `APP_REVIEW_NOTES.md`).
5. Backups: set `OFTLY_BACKUP_PASSPHRASE_FILE`, schedule `scripts/backup.sh` daily, copy off the host, and **perform a restore drill** (`BACKUP_AND_RECOVERY.md`) before launch.
6. Monitoring: ship container logs (JSON, redacted) to a log service of your choice; alert on `account_locked`, 5xx bursts and `/api/ready` failing (any uptime monitor can poll it); set `OFTLY_ALERT_WEBHOOK` if you have a receiver.
7. Migrations: database changes run automatically per account on first access (`db.py` `MIGRATIONS`, currently 7, covered by a migration test). Always take a backup first.

## Rollback
Keep the previous image tag. Roll back with `docker compose` pinned to it. Migrations only add tables or columns, so an older version keeps working on a newer database in practice, but that is **not tested**; restoring the pre-upgrade backup is the reliable rollback.

## What must be tested on the real deployment before submitting
TLS grade, headers, `/api/ready`, register/login/logout, password-reset email, upload, export, account deletion, backup and restore, trusted-proxy behaviour (the address the app sees must be the client's, not the proxy's), rate limiting over HTTP. None of this has been run.
