#!/usr/bin/env bash
# Consistent backup of the whole data directory (accounts + every account's database and photos). Safe while OFTLY is running.
# Usage: ./scripts/backup.sh [destination-folder]
#
# Encryption: set OFTLY_BACKUP_PASSPHRASE_FILE to a file holding a long passphrase (chmod 600, kept OFF this server's data volume).
# The backup is then packed into <destination>/oftly-backup-<UTC time>.tar.gpg (AES-256, gpg symmetric) and the plain copy is removed.
# Without it the backup stays as a plain folder and a warning is printed: backups hold personal data and password hashes.
# Restore: scripts/restore_encrypted.sh <file.tar.gpg> <restore-folder>, then see docs/BACKUP_AND_RECOVERY.md
set -euo pipefail
cd "$(dirname "$0")/.."
PY=python3; [ -x .venv/bin/python ] && PY=.venv/bin/python
DEST="${1:-../backups}"
MSG=$(cd backend && "$PY" -m app.backup backup --data "${OFTLY_DATA:-../data}" --to "$DEST")
echo "$MSG" >&2
OUT=$(echo "$MSG" | sed -E 's/^Backup written to (.*) \([0-9]+ databases.*$/\1/')
case "$MSG" in *PROBLEMS*) echo "backup verification reported problems" >&2; exit 1;; esac
if [ -n "${OFTLY_BACKUP_PASSPHRASE_FILE:-}" ]; then
  command -v gpg >/dev/null || { echo "gpg is required for encrypted backups" >&2; exit 1; }
  [ -s "$OFTLY_BACKUP_PASSPHRASE_FILE" ] || { echo "passphrase file is empty or missing" >&2; exit 1; }
  [ "$(stat -c %a "$OFTLY_BACKUP_PASSPHRASE_FILE")" = "600" ] || { echo "passphrase file must be chmod 600" >&2; exit 1; }
  SRC="$(realpath "$OUT")"
  ENC="$SRC.tar.gpg"
  tar -C "$(dirname "$SRC")" -cf - "$(basename "$SRC")" | gpg --batch --yes --quiet --pinentry-mode loopback --symmetric --cipher-algo AES256 --passphrase-file "$OFTLY_BACKUP_PASSPHRASE_FILE" -o "$ENC"
  rm -rf "$SRC"; chmod 600 "$ENC"
  echo "$ENC"
else
  echo "WARNING: backup is NOT encrypted (set OFTLY_BACKUP_PASSPHRASE_FILE)." >&2
  echo "$OUT"
fi
