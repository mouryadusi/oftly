# Deployment guide

**Status: configuration only. The Dockerfile, `Dockerfile.recognition`, `docker-compose.yml` and `Caddyfile` have never been built or run, and no live deployment (Render, Supabase, provider sign-in) has been verified.** Do a dry run on a staging host first.

## Local (Mac)
```bash
chmod +x scripts/*.sh && ./scripts/start.sh      # creates .venv, installs requirements.txt, serves http://127.0.0.1:8000
```
Accounts and photos live in `./data/` (never in Git). Copy `.env.example` to `.env` to configure.

## Production outline (details: `docs/DEPLOYMENT.md`, `docs/PRODUCTION_DEPLOYMENT.md`, `docs/ENVIRONMENT_VARIABLES.md`)
- Python 3.12+, `pip install -r requirements.txt` (ranges, not a lock file: commit `pip freeze` after your first good install), HTTPS in front.
- Required for production: `OFTLY_DATA` (persistent disk), `OFTLY_COOKIE_SECURE=1`, `OFTLY_PUBLIC_URL`, `OFTLY_ALLOWED_HOSTS`, mail settings for password reset. Leave `OFTLY_DEBUG` and `OFTLY_ENABLE_DEMO` unset.
- Compose: `docker compose up -d --build` (app + Caddy automatic HTTPS; edit the domain in `Caddyfile`).
- Health: `/api/health` (process), `/api/ready` (database). Logs are JSON with credentials, emails and IPs redacted.
- Backup/restore: `./scripts/backup.sh`, `python -m app.backup verify|restore` (`docs/BACKUP_AND_RECOVERY.md`). Rollback: redeploy the previous image or tag and restore the latest verified backup; schema migrations are forward-only, so take a backup before upgrading.

## AI recognition service (optional; recognition is OFF until configured)
- Needs about 3 GB RAM and a persistent disk for weights. Image: `Dockerfile.recognition` (CPU; `HF_HUB_OFFLINE=1`; fetch and checksum verification at build; healthcheck).
- Weights: run the `recognition` GitHub workflow (manual) or `scripts/fetch_models.py --pin` once, commit the resulting hashes in `deploy/recognition/models.json`, then builds verify them. Verification fails closed without hashes.
- Limits (env): `OFTLY_INFERENCE_CONCURRENCY` (1), `OFTLY_INFERENCE_TIMEOUT` (60 s), `OFTLY_INFERENCE_QUEUE_WAIT` (20 s); counters in `status()["inference"]`.
- Licences must be settled before commercial use: `MODEL_LICENCES.md`.
- Not measured: the five-second target, P50/P95 latency, memory under load.

## iOS
`brew install xcodegen && cd ios && xcodegen generate` (iOS 17.0, bundle `com.mouryadusi.oftly`, version 5.3.0 build 11), open `OFTLY.xcodeproj`, set your team, build. Archive, signing, validation and TestFlight need your Apple account (`docs/TESTFLIGHT_RUNBOOK.md`).
