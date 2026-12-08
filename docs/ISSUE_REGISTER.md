# Issue register (2026-12-07, branch ios/web-parity)

Each row was checked against source, not against earlier reports. Status: FIXED+TESTED (backend tests run), FIXED, NOT COMPILED (iOS code written, never built), OPEN, BLOCKED.

| # | Problem | Root cause (evidence) | Files | Fix | Verification | Status |
|---|---|---|---|---|---|---|
| 1 | Automatic logout | Untagged 401s all treated as session loss; likely also an ephemeral host disk wiping `accounts.db` (not provable offline) | `auth.py`, `APIClient.swift`, `Session`, `deploy/render.example.yaml` | 401s tagged `session-invalid`/`rejected`; outages, timeouts and 5xx never sign out; Keychain mirror; disk mount documented | `test_auth_401_kinds` pass; iOS tests written | FIXED+TESTED (backend) / NOT COMPILED (iOS) / **OPEN: confirm the Render disk exists** |
| 2 | Home "That didn't load" | A non-essential insights call produced a page banner; cancellation counted as failure; strict decoding | `TodayView`, `Loader.swift`, `Lenient.swift`, `Models*.swift` | Independent loaders, tolerant decoding, retry, stale-response guard | `test_swift_json_contract` pass; `HomeLoadingTests` not run | NOT COMPILED; live root cause unproven |
| 3 | Single-photo only add | No batch path | `batch_extract.py`, `ExtractView.swift` | Jobs, drafts, grouping, dedupe, idempotent confirm, ADD ALL | 13 batch tests pass | FIXED+TESTED (backend) / NOT COMPILED (iOS) |
| 4 | Shirt labelled shorts, confident wrong labels | Category came only from the detector/segmenter label; merged `jeans_shorts`; no cross-check | `classify.py`, `outfit_extract.py` | Thresholds, position check, alternatives, confirm gate enforced server-side | 9 tests pass (synthetic) | FIXED+TESTED (logic); real-model accuracy unmeasured |
| 5 | Blue blazer called khaki | Backdrop colour counted | `colour.py` | Garment-region colour (mask or backdrop removal), uncertainty reasons | `test_colour` pass | FIXED+TESTED |
| 6 | Picker buttons unreadable | Light-on-light controls | `ExtractView`, `WardrobeView`, `LogOutfitView`, `Theme.swift` | All picker/camera buttons use the shared button styles; contrast test on accent vs on-accent | `test_design_tokens` pass; not seen on a device | FIXED (not visually verified) |
| 7 | EXIF/GPS in stored photos | n/a | `images.py` | Re-encode drops metadata | `test_v2::test_uploaded_photos_lose_exif_and_gps` (needs the real FastAPI client; **not executed here**) | Direct storage test `test_batch_extract::test_stored_upload_has_no_exif_or_gps_and_is_oriented` PASS (real code, no web stack); HTTP-level test NOT RUN |
| 8 | Account deletion leaves data | n/a | `auth.py`, `config.purge_user_dir` | Whole account folder removed and verified, incl. batch jobs | new batch deletion test ran offline; the account-route tests need the real stack and were not run | Folder purge PASS (offline); HTTP deletion NOT RUN |
| 9 | Error 90474 | iPad orientation in plist | `make_project.sh`, `Info.plist` | iPhone-only; guard tests | `test_ios_build_config` pass | Source guarded; **OPEN until a real archive validates** |
| 10 | Real model recognition | No weights/GPU/dataset here | `detector_provider.py`, `detector_models.py`, `classify.py` | Slots and gates implemented | synthetic tests only | **BLOCKED** |
| 11 | Recognition package layout (`recognition/...`) | Existing flat modules do the same jobs | `backend/app/*` | Not restructured: a rename with no behaviour gain and high regression risk; the provider interfaces already make models replaceable | n/a | DECISION |
| 12 | Web has no batch screen | iOS-only feature | `frontend/` | not built | none | OPEN |
| 13 | Closet duplicate marker, real "trending" | No data source / not built | n/a | not faked | none | OPEN |
| 14 | Dependency audit, real httpx/FastAPI/argon2 runs | PyPI unreachable | n/a | not bypassed | none | BLOCKED |
