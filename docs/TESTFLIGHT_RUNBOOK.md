# TestFlight runbook (macOS + Xcode)

Everything below was written from your real terminal errors. **None of it could be executed in the build environment (no Mac, no Xcode, no Apple account).** Statuses: the plist rules are tested on synthetic artifacts; archive, export and upload are NOT TESTED.

Read this first: the four kinds of text never mix.
* **Terminal commands** are in blocks marked `# TERMINAL`. Paste only those.
* **Xcode build settings** (like `TARGETED_DEVICE_FAMILY`) live in `ios/project.yml`. They are never typed in a terminal. That is what caused `zsh: command not found: INFOPLIST_KEY_...`.
* **Build logs** are what Xcode prints. Never paste them back into the terminal (that caused `command not found: PruneExplicitPrecompiledModules`).
* **Plist/XML** lives in files (`ios/OFTLY/Info.plist`, `ios/ExportOptions.plist`). Edit them in an editor.

## 0. What was actually wrong with error 90474
The generated Xcode project set `TARGETED_DEVICE_FAMILY = "1,2"` on the app target (the target-level value overrides the iPhone-only project-level `1`). That made the app iPad-capable. `Info.plist` listed only three orientations. Apple requires all four on an iPad-capable app (multitasking), so it rejected the upload even though archive and export succeeded.

Fixes in this version:
1. `ios/project.yml` sets the device family in one place: iPhone only (`"1"`). Reason: the screens have not been verified on iPad. An iPhone-only build has no iPad orientation requirement.
2. The four iPad orientations are already prepared (`UISupportedInterfaceOrientations~ipad`), so switching to iPad later is one edit (`"1,2"`) plus testing.
3. The old committed `OFTLY.xcodeproj` was stale (it still said `1,2` and was missing newer source files). It is removed from the repo; you generate a fresh one (step 1).
4. `scripts/verify_artifact_plist.py` reads the plist **inside your archive and your IPA** and fails on exactly this mistake. A test (`tests/test_ios_build_config.py`) also guards the source files.

## 1. Generate the project and run the checks
```
# TERMINAL
brew install xcodegen
cd ~/OFTLY_LOCAL_TEST/source/oftly
bash ios/make_project.sh
```
Expected: `Generating project`, then `31 passed, 0 failed.`, a scheme list containing `OFTLY`, and a device-family line that shows only `TARGETED_DEVICE_FAMILY = 1;`. If it shows `1,2`, stop: the spec was edited.

## 2. Archive, export, verify, upload
Put your key in `~/.private_keys` with the **exact** name `AuthKey_<KEY ID>.p8` (you already did this for your key). Do not put it inside the project folder. The scripts never read or print its content.
```
# TERMINAL: archive + export + verify, no upload
bash scripts/testflight_release.sh
```
```
# TERMINAL: the same, then upload (asks for the key ID and issuer ID; or set ASC_KEY_ID and ASC_ISSUER_ID first)
bash scripts/testflight_release.sh --upload
```
The script uses `-destination 'generic/platform=iOS'` (never the Mac or "Designed for iPad" destination), archives Release, **verifies the archive's Info.plist, exports, verifies the IPA's Info.plist**, and only then uploads. Expected output, in order: `ARCHIVE: succeeded`, `PASS` lines for the plist rules, `EXPORT: succeeded`, `PASS` lines again, then (with `--upload`) `UPLOAD SUCCEEDED` and a Delivery UUID.

To check an artifact yourself, or with Apple's tool:
```
# TERMINAL
python3 scripts/verify_artifact_plist.py ~/OFTLY-TESTFLIGHT/OFTLY.xcarchive --bundle-id com.mouryadusi.oftly
python3 scripts/verify_artifact_plist.py ~/OFTLY-TESTFLIGHT/Export/OFTLY.ipa --bundle-id com.mouryadusi.oftly
```
The Apple-tool form: unzip the IPA, then `/usr/libexec/PlistBuddy -c "Print :UIDeviceFamily" Payload/OFTLY.app/Info.plist`. Inspect the real plist first; only a build with `2` in `UIDeviceFamily` has an iPad orientation key.

## 3. Your earlier messages, decoded
| What you saw | What it means | What to do |
|---|---|---|
| `Invalid bundle ... 90474` | iPad-capable build with three orientations (section 0) | Fixed at source; the verifier fails the build before upload |
| `ARCHIVE SUCCEEDED`, `EXPORT SUCCEEDED` | Local steps only. **Not** upload and **not** Apple validation | Always run the verifier, then upload |
| `Unable to authenticate with App Store Connect ... account (null)` / `CDWebService Code=1085 No provider associated with App Store Connect user` | Xcode's signed-in account has no App Store Connect provider. A warning when an IPA is still produced | The script passes the API key to `xcodebuild`, so no signed-in account is needed. If it persists, remove the account in Xcode > Settings > Accounts and add the one that belongs to your team |
| `Failed to load AuthKey file (-43)` | The tool looks for a file named exactly `AuthKey_<KEY ID>.p8` in `./private_keys`, `~/private_keys`, `~/.private_keys`, `~/.appstoreconnect/private_keys` | Use the real key ID in the name, never a placeholder |
| `401 NOT_AUTHORIZED` | Key ID and issuer ID do not belong together, wrong issuer, revoked key, an individual key used with a team issuer ID, or a key whose role cannot upload | In App Store Connect > Users and Access > Integrations, check the key is a **Team** key with **App Manager** or **Admin** access, and copy the issuer ID from the same page. Having the .p8 does not grant permissions |
| `Unable to find Apple ID for Bundle ID 'com.mouryadusi.oftly'` | No app record with that bundle ID is visible to that key | Create the app in App Store Connect (My Apps > +) with exactly this bundle ID, then retry |
| `Failed to create URL for 'CDUploaderStateInfoResumeFilePath'` followed by `UPLOAD SUCCEEDED` | A harmless uploader diagnostic | Judge only the final line and the Delivery UUID |
| `Using the first of multiple matching destinations` | A build chose among macOS, Any iOS Device and Simulator | Always pass `-destination 'generic/platform=iOS'` (the script does) |
| `zsh: command not found: ...` after pasting | Log text or a build setting was pasted into the shell | Paste only blocks marked `# TERMINAL` |

Your key ID and issuer ID are not stored anywhere in this project. Do not commit, share or zip the `.p8`.

## 4. After the upload
Processing and Apple's validation take minutes; the result arrives by email and in App Store Connect > TestFlight. Answer the export-compliance question (the app uses only standard HTTPS; `ITSAppUsesNonExemptEncryption` is already `false`), then add testers.

## 5. Status
| Item | Status |
|---|---|
| Orientation rule check on synthetic artifacts | PASS (6 tests) |
| Source files consistent (spec, plist, no second setting) | PASS (test) |
| `xcodegen generate`, archive, export, IPA plist on your real build | NOT TESTED: needs your Mac |
| Upload and Apple validation | NOT TESTED |
