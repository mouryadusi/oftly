#!/usr/bin/env bash
# Decrypt an encrypted backup into a folder you choose; then verify and restore with: python -m app.backup verify|restore (docs/BACKUP_AND_RECOVERY.md)
# Usage: OFTLY_BACKUP_PASSPHRASE_FILE=/path/to/passphrase ./scripts/restore_encrypted.sh <file.tar.gpg> <empty-target-folder>
set -euo pipefail
[ $# -eq 2 ] || { echo "usage: $0 <file.tar.gpg> <target-folder>" >&2; exit 2; }
: "${OFTLY_BACKUP_PASSPHRASE_FILE:?set OFTLY_BACKUP_PASSPHRASE_FILE}"
mkdir -p "$2"; [ -z "$(ls -A "$2")" ] || { echo "target folder must be empty" >&2; exit 1; }
gpg --batch --quiet --pinentry-mode loopback --decrypt --passphrase-file "$OFTLY_BACKUP_PASSPHRASE_FILE" "$1" | tar -C "$2" -xf -
echo "decrypted into $2"
