#!/usr/bin/env bash
# Runs every verification step that needs a Mac, with logs, and packs the results so they can be sent back.
#   bash scripts/mac_finish.sh [photos_dir]        (default photos dir: ~/oftly-eval/photos)
# Needs: Xcode, XcodeGen (brew install xcodegen), Python 3.11+. Nothing is uploaded; local disposable accounts only, random passwords, in a throw-away data folder.
# Each step is recorded as PASS/FAIL/SKIPPED in summary.txt. A failing step does not stop the others.
set -u
cd "$(dirname "$0")/.."
PHOTOS="${1:-$HOME/oftly-eval/photos}"
OUT="$HOME/OFTLY_FINAL_EVALUATION"; mkdir -p "$OUT/logs"; : > "$OUT/summary.txt"
note() { echo "$1" | tee -a "$OUT/summary.txt"; }
step() { local name="$1"; shift; echo "== $name"; if "$@" > "$OUT/logs/$name.log" 2>&1; then note "PASS    $name"; else note "FAIL    $name  (see logs/$name.log)"; fi; }
skip() { note "SKIPPED $1  ($2)"; }
note "OFTLY verification on $(hostname -s), $(date -u +%FT%TZ), commit $(git rev-parse --short HEAD 2>/dev/null || echo unknown)"

# 1. backend, full suite with real FastAPI
step backend_tests bash -c '[ -d .venv ] || python3 -m venv .venv; .venv/bin/pip install -q -r requirements.txt -r requirements-dev.txt && .venv/bin/python -m pytest -q'

# 2. local backend + two disposable accounts for the account UI tests
export OFTLY_DATA="$OUT/data"; export OFTLY_PORT=8765
(cd backend && ../.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8765 > "$OUT/logs/server.log" 2>&1 &) ; SERVER_UP=0
for i in $(seq 1 30); do curl -fs http://127.0.0.1:8765/api/health >/dev/null 2>&1 && SERVER_UP=1 && break; sleep 1; done
mk() { local e="ui-$1-$RANDOM$RANDOM@example.com" p="$(LC_ALL=C tr -dc 'A-Za-z0-9' </dev/urandom | head -c 24)Aa1!"; curl -fs -X POST http://127.0.0.1:8765/api/auth/register -H 'Content-Type: application/json' -d "{\"email\":\"$e\",\"password\":\"$p\",\"display_name\":\"UI test\",\"age_band\":\"18_plus\"}" >/dev/null && echo "$e $p"; }
if [ $SERVER_UP = 1 ]; then A=$(mk main); D=$(mk delete); else A=""; D=""; fi
[ -n "$A" ] && [ -n "$D" ] && note "PASS    local_server_and_disposable_accounts" || note "FAIL    local_server_and_disposable_accounts (see logs/server.log)"

# 3. iOS: project, builds, unit tests, all UI tests (including the seven account tests)
if command -v xcodegen >/dev/null && command -v xcodebuild >/dev/null; then
  step xcodegen bash -c 'cd ios && xcodegen generate'
  step ios_build_debug xcodebuild build -project ios/OFTLY.xcodeproj -scheme OFTLY -configuration Debug -destination 'generic/platform=iOS' CODE_SIGNING_ALLOWED=NO
  step ios_build_release xcodebuild build -project ios/OFTLY.xcodeproj -scheme OFTLY -configuration Release -destination 'generic/platform=iOS' CODE_SIGNING_ALLOWED=NO
  SIM=$(xcrun simctl list devices available | grep -m1 -E "iPhone" | sed -E 's/.*\(([0-9A-F-]{36})\).*/\1/')
  if [ -n "$SIM" ] && [ -n "$A" ] && [ -n "$D" ]; then
    export TEST_RUNNER_OFTLY_UI_BASE=http://127.0.0.1:8765
    export TEST_RUNNER_OFTLY_UI_EMAIL="${A% *}" TEST_RUNNER_OFTLY_UI_PASSWORD="${A#* }" TEST_RUNNER_OFTLY_UI_DELETE_EMAIL="${D% *}" TEST_RUNNER_OFTLY_UI_DELETE_PASSWORD="${D#* }"
    step ios_tests_with_account_ui xcodebuild test -project ios/OFTLY.xcodeproj -scheme OFTLY -destination "platform=iOS Simulator,id=$SIM" CODE_SIGNING_ALLOWED=NO -resultBundlePath "$OUT/OFTLY.xcresult"
    grep -hE "Test Case .*(passed|failed|skipped)|Executed [0-9]+ tests" "$OUT/logs/ios_tests_with_account_ui.log" > "$OUT/logs/ios_test_cases.txt" 2>/dev/null
  else skip ios_tests "no simulator or no local server/accounts"; fi
else skip ios "Xcode or XcodeGen missing (brew install xcodegen)"; fi

# 4. recognition: dependencies, Fashion SigLIP export, manifest, real-photo evaluation
if [ -d "$PHOTOS" ]; then
  step eval_setup bash scripts/mac_eval_setup.sh "$PHOTOS" "$OUT/eval"
  if [ -f evaluation/manifest.json ]; then
    step eval_real_photos "$OUT/eval/venv/bin/python" scripts/eval_real_photos.py run evaluation/manifest.json --images "$PHOTOS" --out "$OUT/eval/results"
  fi
else skip recognition_evaluation "photos folder not found: $PHOTOS"; fi

pkill -f "uvicorn app.main:app --host 127.0.0.1 --port 8765" 2>/dev/null
rm -rf "$OUT/data"                                  # the throw-away accounts and their data
( cd "$HOME" && zip -qr OFTLY_FINAL_EVALUATION.zip OFTLY_FINAL_EVALUATION -x '*.xcresult/*' )
note "Done. Send ~/OFTLY_FINAL_EVALUATION.zip (summary.txt, logs/, eval results). It contains no passwords: the random test passwords were only in memory."
