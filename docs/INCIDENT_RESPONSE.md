# Incident response

A short operator checklist, not a certified process. Adapt names and contacts; none are filled in here.

## Signals
* Log events (JSON, stdout): `account_locked`, `invite_guess`, repeated 401/429 bursts, unhandled `error` records.
* `OFTLY_ALERT_WEBHOOK`, if configured, receives lockout and invite-guessing alerts (untested against a real service).
* Users reporting activity they did not do.

## First hour
1. **Contain.** Stop the app or block the source at the proxy. To force everyone to sign in again: `python -m app.admin revoke-sessions` for an account, or delete rows from `sessions` in `accounts.db` for all.
2. **Preserve.** Copy logs and make an encrypted backup (`BACKUP_AND_RECOVERY.md`) before changing anything.
3. **Assess.** Which accounts, which data (wardrobe, photos, email), which period. The audit log has keyed IP tags, not IPs; compare tags, and use proxy logs for real addresses if you keep them.
4. **Fix.** Patch, rotate `OFTLY_AUDIT_SALT` only if it leaked (this breaks comparison with older tags), rotate SMTP and webhook secrets, rotate the backup passphrase for new backups.
5. **Recover.** Restore from the last good verified backup if data was damaged.

## Notify
Depending on where your users are, you may have legal duties to tell users and regulators within fixed periods. Decide with a lawyer. Tell affected users plainly what was exposed and what to do (change password, which signs out other devices).

## After
Write what happened, add a regression test, and update `ISSUES.md` and this file.
