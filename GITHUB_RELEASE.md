# GitHub release notes and procedure

Repository: https://github.com/mouryadusi/oftly (default branch `main`). Tag for this consolidation: see `CHANGELOG.md` heading and the commit recorded in the hand-off.

Principles: history is preserved (the consolidated branch contains every earlier commit; `main` moves forward by fast-forward only); the previous `main` is kept recoverable by tag `backup/main-before-reconcile`; no force-push, no reset, no history rewrite.

```bash
git clone https://github.com/mouryadusi/oftly.git && cd oftly
git fetch origin
git tag -a backup/main-before-reconcile origin/main -m "main before consolidation"
git push origin backup/main-before-reconcile
git checkout -b consolidated <the consolidated branch or the bundle's branch>
git merge-base --is-ancestor origin/main consolidated && echo "fast-forward is possible"
git push origin consolidated:main            # never add --force
git tag -a v5.3.0-consolidated-1 -m "OFTLY consolidated release candidate (validation pending)"
git push origin v5.3.0-consolidated-1
```
Never commit: credentials, `.env`, private keys, user photographs, `.ipa`, `.xcarchive`, `xcuserdata`, model weights, evaluation photographs. `.gitignore` covers these; check `git status` before every commit.
