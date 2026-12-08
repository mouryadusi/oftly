# Historical defects and the tests that prevent their return

A listed test **exists**. In the sandbox (no FastAPI/httpx/argon2) only tests that call logic or route functions directly could run; tests that use the HTTP `client` fixture (for example `test_v2.py`, `test_auth.py`, `test_security_30.py`) were **not executed here** and need the real dependencies (see `docs/E2E_TEST_PLAN.md`). "iOS (not run)" means the XCTest has never been compiled or run.

| Defect (what went wrong) | Root cause | Guard |
|---|---|---|
| Signed out by an unrelated 401 | Every 401 was treated as session loss | `tests/test_auth_401_kinds.py` (every `HTTPException(401` must be tagged); iOS (not run): `NetworkTests` |
| Home "That didn't load" from one failing call | Page-level error from one non-essential request; strict decoding; cancellation counted as failure | `tests/test_swift_json_contract.py` (Swift models vs real route output; strict decodes barred); iOS (not run): `HomeLoadingTests` |
| Swift/backend contract drift | Hand-written models vs server JSON | `tests/test_swift_json_contract.py`, `tests/test_ios_contract.py` |
| Shirt classified as shorts; confident wrong labels | Category came only from the detector label | `tests/test_classify.py` (position check, thresholds, confirm gate enforced on save) |
| Background colour taken as garment colour (blue blazer -> khaki) | Whole-image palette | `tests/test_colour.py`, `tests/test_colour_pairs.py` |
| Duplicate garments across photos/closet | No duplicate check | `tests/test_batch_extract.py` (dedupe, idempotent confirm, "add anyway") |
| Unconfirmed items entering the closet | Direct save in the recognition path | `tests/test_batch_extract.py` (drafts only; auto-add off unless a measured evaluation passed) |
| Batch retry/partial failure lost data | Single-photo flow | `tests/test_batch_extract.py` (partial failure, retry, cancel, limits); iOS (not run): `BatchModelTests` |
| Account deletion left files | Incomplete purge | `tests/test_batch_extract.py::test_deleting_the_account_erases_batch_jobs_drafts_and_cut_outs`, `tests/test_auth.py` |
| Cross-account access | Missing ownership checks | `tests/test_batch_extract.py` (foreign job/token), `tests/test_security_30.py` |
| GPS/EXIF in stored photos | Original kept | `tests/test_v2.py::test_uploaded_photos_lose_exif_and_gps` |
| White-on-white "Choose Photos / Take Photo" | Light text on a light fill | `tests/test_design_tokens.py::test_primary_button_text_is_readable_on_its_fill` (+ AA contrast of every text token) |
| Palette drift between iOS and web | Duplicated tokens | `tests/test_design_tokens.py` |
| App Store error 90474 (iPad orientation) | Plist/device family | `tests/test_ios_build_config.py`. **Only source-guarded: a real archive has not been validated** |
| Hard-coded ASC credentials | Keys in scripts | `tests/test_ios_build_config.py`; ZIP scan before each release |
| Broken privacy/support URLs | Unverified links | `tests/test_support_contact.py` checks the configured value; **live URLs not checked (no network to the site)** |
| "Complete" declared without running | Static checks reported as builds | `scripts/validate_ios_project.py` prints "NOT a compile"; `docs/E2E_TEST_PLAN.md` statuses |
