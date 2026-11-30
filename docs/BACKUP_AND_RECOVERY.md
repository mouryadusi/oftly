# Backup and recovery

## What a backup contains
Everything under `OFTLY_DATA`: `accounts.db` (users, hashed sessions, audit log) and each account's `oftly.db`, `media/` and private originals. It contains personal data and password hashes. Treat it as sensitive.

## Make a backup
```bash
printf '%s' "a long random passphrase" > ~/oftly-backup.pass && chmod 600 ~/oftly-backup.pass   # keep this OFF the data volume
OFTLY_BACKUP_PASSPHRASE_FILE=~/oftly-backup.pass ./scripts/backup.sh /path/to/backups
```
The script uses SQLite's online backup API (safe while running), verifies each database with `PRAGMA integrity_check`, then packs the folder into `oftly-backup-<UTC time>.tar.gpg` (gpg symmetric AES-256) and deletes the plain copy. Without the passphrase variable it leaves a plain folder and prints a warning. Needs `gpg`. Verified here with real gpg in `tests/test_backup_encryption.py` (round trip, wrong passphrase fails, no plain text in the file).
**You must keep the passphrase.** Without it the backup cannot be opened and OFTLY cannot recover it. Store it in a password manager or secret store, separately from the backups.

## Restore
```bash
sudo systemctl stop oftly   # or: docker compose stop oftly
OFTLY_BACKUP_PASSPHRASE_FILE=~/oftly-backup.pass ./scripts/restore_encrypted.sh /path/oftly-backup-<time>.tar.gpg /tmp/restore
cd backend && python -m app.backup verify /tmp/restore/oftly-backup-<time>
python -m app.backup restore /tmp/restore/oftly-backup-<time> --data "$OFTLY_DATA" --replace   # old data is moved to .before-restore-<time>
```
Start the app and sign in with a test account. Do a restore drill on a spare machine before you need it; the drill has not been performed on a real production host.

## Schedule and retention
Cron daily, keep a fixed number, copy off the host. Deleted accounts remain in backups until rotated out; say how long in your privacy policy.

## Disaster notes
* Database corruption: restore the latest verified backup.
* Lost passphrase: the encrypted backups are unrecoverable by design.
* SQLite is single-node. There is no replication or automatic failover.
