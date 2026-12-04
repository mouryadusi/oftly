#!/usr/bin/env bash
# Archive -> export -> verify the BUILT plist -> (optionally) upload. Run on a Mac, from anywhere:
#     bash scripts/testflight_release.sh              archive + export + verify, no upload
#     bash scripts/testflight_release.sh --upload     ... and upload the IPA to App Store Connect
# Credentials: for export-with-API-key and upload it needs your key ID and issuer ID. Put them in the environment (ASC_KEY_ID, ASC_ISSUER_ID) or
# it asks for them (typed input, not stored, not echoed to any file). The .p8 file must already be in ~/.private_keys as AuthKey_<KEYID>.p8; this script never
# reads, copies, moves or prints its contents. Nothing secret is written into the repository.
set -uo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"; IOS="$ROOT/ios"
OUT="${OFTLY_RELEASE_DIR:-$HOME/OFTLY-TESTFLIGHT}"; ARCHIVE="$OUT/OFTLY.xcarchive"; EXPORT="$OUT/Export"
BUNDLE_ID="com.mouryadusi.oftly"
UPLOAD=0; [ "${1:-}" = "--upload" ] && UPLOAD=1
say() { printf '\n== %s ==\n' "$*"; }
die() { printf 'STOPPED: %s\n' "$*" >&2; exit 1; }

command -v xcodebuild >/dev/null || die "xcodebuild not found. Install Xcode and run: sudo xcode-select -s /Applications/Xcode.app"
[ -d "$IOS/OFTLY.xcodeproj" ] || die "ios/OFTLY.xcodeproj does not exist. Run: bash ios/make_project.sh"

KEY_ARGS=()
if [ -n "${ASC_KEY_ID:-}" ] || [ "$UPLOAD" = 1 ]; then
  [ -n "${ASC_KEY_ID:-}" ]    || read -r -p "App Store Connect API key ID: " ASC_KEY_ID
  [ -n "${ASC_ISSUER_ID:-}" ] || read -r -p "App Store Connect issuer ID (a UUID): " ASC_ISSUER_ID
  P8="$HOME/.private_keys/AuthKey_${ASC_KEY_ID}.p8"
  [ -f "$P8" ] || die "no file $P8 . The name must be exactly AuthKey_<KEY ID>.p8 and the file must be in ~/.private_keys (a placeholder key ID is the usual cause of Apple's -43 error)."
  KEY_ARGS=(-authenticationKeyPath "$P8" -authenticationKeyID "$ASC_KEY_ID" -authenticationKeyIssuerID "$ASC_ISSUER_ID")
fi

say "1/5 Archive (generic iOS device, Release)"
mkdir -p "$OUT"; rm -rf "$ARCHIVE"
xcodebuild archive -project "$IOS/OFTLY.xcodeproj" -scheme OFTLY -configuration Release -destination 'generic/platform=iOS' \
  -archivePath "$ARCHIVE" -allowProvisioningUpdates ${KEY_ARGS[@]+"${KEY_ARGS[@]}"} | tail -n 25
[ -d "$ARCHIVE" ] || die "ARCHIVE FAILED: no archive was produced. Read the errors above (signing and missing-file errors appear there)."
echo "ARCHIVE: succeeded ($ARCHIVE)"

say "2/5 Verify the ARCHIVE's real Info.plist (orientation rule behind Apple error 90474)"
python3 "$ROOT/scripts/verify_artifact_plist.py" "$ARCHIVE" --bundle-id "$BUNDLE_ID" || die "the archive fails the plist check above. Do not export or upload it."

say "3/5 Export the IPA"
rm -rf "$EXPORT"
xcodebuild -exportArchive -archivePath "$ARCHIVE" -exportPath "$EXPORT" -exportOptionsPlist "$IOS/ExportOptions.plist" \
  -allowProvisioningUpdates ${KEY_ARGS[@]+"${KEY_ARGS[@]}"} | tail -n 25
IPA="$(ls "$EXPORT"/*.ipa 2>/dev/null | head -n 1)"
[ -n "$IPA" ] || die "EXPORT FAILED: no .ipa in $EXPORT . (Warnings such as 'No provider associated with App Store Connect user' are NOT a failed export when an .ipa exists; with the API key arguments above Xcode does not need a signed-in account.)"
echo "EXPORT: succeeded ($IPA)"

say "4/5 Verify the EXPORTED IPA's real Info.plist"
python3 "$ROOT/scripts/verify_artifact_plist.py" "$IPA" --bundle-id "$BUNDLE_ID" || die "the IPA fails the plist check above. Do not upload it."

if [ "$UPLOAD" = 1 ]; then
  say "5/5 Upload to App Store Connect"
  xcrun altool --upload-app --type ios --file "$IPA" --apiKey "$ASC_KEY_ID" --apiIssuer "$ASC_ISSUER_ID"
  echo
  echo "Judge the upload ONLY by the final lines: 'UPLOAD SUCCEEDED' with a Delivery UUID means Apple received it. A line such as"
  echo "'Failed to create URL for CDUploaderStateInfoResumeFilePath' that is followed by UPLOAD SUCCEEDED is a harmless diagnostic."
  echo "Apple's own validation then runs; its result arrives by email and in App Store Connect > TestFlight (processing can take several minutes)."
else
  say "5/5 Upload skipped (run again with --upload)"
fi
