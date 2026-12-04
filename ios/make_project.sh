#!/usr/bin/env bash
# Generates ios/OFTLY.xcodeproj from ios/project.yml and checks it. Run on a Mac:   bash ios/make_project.sh
# This is a shell script. Xcode build settings and Info.plist keys never belong at the terminal prompt; they live in project.yml and the xcconfig files.
set -euo pipefail
cd "$(dirname "$0")"
command -v xcodegen >/dev/null || { echo "xcodegen is not installed. Run:  brew install xcodegen" >&2; exit 2; }
xcodegen generate
python3 ../scripts/validate_ios_project.py
echo
echo "Schemes in the generated project (expect OFTLY):"
xcodebuild -list -project OFTLY.xcodeproj
echo
echo "Device family in the generated project (expect only 1 while iPhone-only):"
grep -h "TARGETED_DEVICE_FAMILY" OFTLY.xcodeproj/project.pbxproj | sort | uniq -c
