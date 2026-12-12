# Git reconciliation (approved 2026-12-13)

**Why the local folder was all untracked:** it is an unzipped release package (`git archive` leaves out `.git`), not a clone.

**Branch `reconcile/oftly`:** a merge commit whose tree is the newest local work and whose parents are GitHub `main` (`5448f8e`) and `ios/web-parity`. Pushing it to `main` is a fast-forward. No history is rewritten, and the old `main` stays recoverable (tag it first, below).
Excluded on purpose (present on GitHub's `main`, absent here): `Export/OFTLY.ipa`, `OFTLY.xcarchive/`, `xcuserdata/`, `ios/build.log`, generated `OFTLY.xcodeproj` (XcodeGen builds it from `ios/project.yml`), the seven retired stylesheets, the retired `HomeView.swift`, and the dangling `tests/frontend/node_modules` link.

## Review on the Mac (nothing here pushes)
```
git clone https://github.com/mouryadusi/oftly ~/OFTLY-RECONCILE
cd ~/OFTLY-RECONCILE
git fetch ~/Downloads/oftly-reconcile-2.bundle reconcile/oftly:reconcile/oftly
git checkout reconcile/oftly
git log --oneline --graph -6
git merge-base --is-ancestor origin/main reconcile/oftly && echo "fast-forward: YES"
git ls-files | grep -E '\.ipa$|xcarchive|xcuserdata|\.p8$|(^|/)\.env$|build\.log' | wc -l
```
The last command must print `0`. Then verify:
```
cd ios && xcodegen generate && cd ..
xcodebuild test -project ios/OFTLY.xcodeproj -scheme OFTLY -destination 'platform=iOS Simulator,id=27CCA223-BE13-427E-865B-D6D1A29B8166' CODE_SIGNING_ALLOWED=NO 2>&1 | tee ~/Desktop/test.log | grep -E 'error:|failed|Executed|TEST SUCCEEDED|TEST FAILED'
```

## Push (ONLY after you have reviewed; needs your explicit go-ahead)
```
git tag backup/main-before-reconcile origin/main
git push origin backup/main-before-reconcile
git push origin reconcile/oftly:main
```
A normal push: it is rejected, not forced, if `main` moved. Never add `--force`.
