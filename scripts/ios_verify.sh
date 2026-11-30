#!/usr/bin/env bash
# OWNER SCRIPT, macOS + Xcode only. NEVER RUN: the sandbox this was written in has no macOS, Xcode or Swift toolchain.
# Generates the Xcode project, builds for iPhone and iPad simulators, runs the unit tests, and does an unsigned Release build, writing ios_verify_report.txt.
# Read the report: "BUILD SUCCEEDED" lines and the test totals are the only evidence. Compiler errors are expected on the first run (the Swift has never been compiled).
set -u
if [ "$(uname)" != "Darwin" ] || ! command -v xcodebuild >/dev/null; then echo "could not run: needs macOS with Xcode (xcodebuild not found)"; exit 2; fi
cd "$(dirname "$0")/../ios"
REPORT="$PWD/ios_verify_report.txt"; : > "$REPORT"
command -v xcodegen >/dev/null || { echo "install xcodegen: brew install xcodegen" | tee -a "$REPORT"; exit 2; }
xcodegen generate >> "$REPORT" 2>&1 || { echo "xcodegen failed" | tee -a "$REPORT"; exit 1; }
rc=0
for dest in "platform=iOS Simulator,name=iPhone SE (3rd generation)" "platform=iOS Simulator,name=iPhone 15 Pro Max" "platform=iOS Simulator,name=iPad (10th generation)"; do
  echo "== build+test: $dest" | tee -a "$REPORT"
  xcodebuild -project OFTLY.xcodeproj -scheme OFTLY -destination "$dest" -configuration Debug test 2>&1 | tee -a "$REPORT" | grep -E "error:|warning:|Test Suite 'All tests'|Executed|BUILD|TEST (SUCCEEDED|FAILED)" || true
  grep -q "TEST SUCCEEDED" "$REPORT" || rc=1
done
echo "== release build (unsigned)" | tee -a "$REPORT"
xcodebuild -project OFTLY.xcodeproj -scheme OFTLY -configuration Release -sdk iphoneos CODE_SIGNING_ALLOWED=NO build 2>&1 | tee -a "$REPORT" | grep -E "error:|warning:|BUILD" || rc=1
echo "Report: $REPORT (exit $rc). Still NOT verified by this script: physical devices, signing, TestFlight, accessibility with VoiceOver, performance."
exit $rc
