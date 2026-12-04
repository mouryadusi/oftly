# Supabase

## Honest status
| Piece | Status |
|---|---|
| Schema, Row Level Security, private bucket + folder policies (`supabase/migrations/0001_oftly_schema.sql`) | **Written, linted statically (6 tests). NEVER RUN against Postgres.** |
| Server-side Storage adapter (`backend/app/supabase_storage.py`: upload, signed URL, delete, delete-a-person's-folder) | **Implemented, tested with a fake transport (11 tests). NOT wired into uploads. Never run against a real project.** |
| Secret-key hygiene (no secret in iOS, frontend or repo; adapter refuses a publishable key; errors never echo keys) | PASS (static tests) |
| Supabase Auth, Supabase Postgres as the app's database, the iOS app talking to Supabase | **NOT DONE.** See "Why" |
| Live connection to `https://gubwzcawhmowjcmhjiao.supabase.co`, upload/retrieve/delete, policy behaviour with two accounts | **NOT TESTED** (no keys, no project access from here) |

## Why Supabase is not "integrated" end to end
OFTLY already has a working account system and data layer: its own sessions (HttpOnly cookie, CSRF token, Keychain mirror on iOS) and one SQLite database plus photo folder per account on the server. Replacing that with Supabase Auth and Postgres is a **migration of every endpoint, the session model, the iOS sign-in code and all existing accounts**. It cannot be done correctly without a real project to run against, and a half-migrated app (two logins, two databases) would be worse than either. I did not fake a connection. What is here is the part that can be reviewed and unit-checked now, designed so the migration can proceed in safe steps.

## Two ways to get durable data (pick one)
1. **Fix hosting (smallest, recommended first):** a persistent disk for `OFTLY_DATA`, as in `docs/DEPLOYMENT.md` section 5. This is the likely cause of vanished accounts. No migration.
2. **Move photos to Supabase Storage (then optionally data to Postgres):** the adapter and policies exist for the photo step. The database step needs Auth first.

## Migration plan if you choose option 2 (each step is independently shippable)
1. Create a **non-production** Supabase project. Apply the SQL migration. Create two test users (SQL editor or dashboard). Run the isolation test in "Verifying RLS" below. Fix anything it finds.
2. Add the three server variables (below). Wire `supabase_storage` into the upload and media routes behind a flag (`OFTLY_STORAGE_BACKEND=supabase`, not written yet) with a one-time copy of existing photos. The `/media` route would redirect to a 5-minute signed URL after OFTLY's own session check.
3. Only then consider moving accounts/garments to Supabase Auth + Postgres (Sign in with Apple maps to Supabase's `signInWithIdToken`; the iOS Keychain session would hold Supabase's tokens; email addresses need a re-verification or password-reset step because password hashes are not portable to a different system unless you export Argon2 hashes, which Supabase Auth cannot import).

## Configure (server only)
In the **Render dashboard > Environment** (or your server's secret store), never in a file you commit or zip:
```
# TERMINAL (local checking only; this file is .gitignored)
cp .env.example .env
```
Then edit `.env` in an editor and fill `SUPABASE_PUBLISHABLE_KEY` (client-safe) and `SUPABASE_SERVICE_ROLE_KEY` (**secret**). The secret key bypasses RLS: it must exist only in the trusted server environment. The iOS app contains no Supabase key and no Supabase URL; a test fails the build if either appears.

## Verifying RLS (do this before any real user)
Using the dashboard SQL editor or `psql`, as user A and then user B (set `request.jwt.claims` / use two real sessions):
1. A inserts a garment; B `select`s `public.garments`: expect **zero rows**.
2. B `update`/`delete`s A's garment id: expect **0 rows affected**.
3. B inserts an `outfit_items` row pointing at A's garment: expect a **policy violation**.
4. B uploads to `wardrobe-photos/<A's id>/x.jpg`: expect **denied**; B downloads A's object: expect **denied**; anonymous access: **denied**.
5. Delete a user with the secret key: all their rows cascade; confirm the bucket folder is empty (`delete_account_folder` first).
Record the results here. Until then these policies are **unverified**.

## Account deletion
Rows cascade from `auth.users`. Storage objects do **not**: the trusted server must call `delete_account_folder(user_id)` and then `auth.admin.deleteUser(id)` with the secret key. Not wired yet.
