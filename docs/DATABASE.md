# Database

The authoritative schema is generated from the real migrations: [DATABASE_SCHEMA.md](DATABASE_SCHEMA.md) (regenerate with `python scripts/gen_docs.py`; a test fails if it is stale). Supabase work is described in [SUPABASE.md](SUPABASE.md); backups in [BACKUP_AND_RECOVERY.md](BACKUP_AND_RECOVERY.md).

## Model
* SQLite, WAL, foreign keys enforced.
* One **accounts database** (`accounts.db`): users, sessions (token hashes), reset tokens, audit log, `apple_identities`, `google_identities`, `apple_nonces`.
* One **private database and photo folder per account**, so one account's queries cannot reach another's rows or images.
* Location is `OFTLY_DATA`. On a host with an ephemeral filesystem (for example Render without a disk) data disappears on redeploy; mount a persistent disk (docs/DEPLOYMENT.md).

## Migrations
Ordered list `MIGRATIONS` in `backend/app/db.py`; each runs once in a transaction and is recorded in `PRAGMA user_version`. Never edit an old migration; add a new one. Provider-identity tables are created idempotently by `auth.py`.

## Permissions and deletion
* Passwords are Argon2 hashes; session and reset tokens are stored only as hashes.
* Deleting an account removes its rows (`ON DELETE CASCADE`) and its private database and photo folder. Provider identities are removed with the user.
* Audit rows older than `OFTLY_AUDIT_RETENTION_DAYS` (default 90) are deleted.

## Supabase (not live)
`supabase/migrations/0001_oftly_schema.sql` (schema, row-level security, private bucket policies) and a server-side storage adapter exist. The SQL has **never been run against Postgres** and the adapter has never touched a real project; neither is wired into the app. The running app uses SQLite only.

## Not verified here
Live disk persistence on Render, restore from backup on a real host, and performance under load.
