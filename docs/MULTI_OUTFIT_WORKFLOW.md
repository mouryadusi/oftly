# Multi-photo, multi-outfit workflow ("Add from photos")

**App flow (iOS, written, not compiled here):** choose up to 20 photos from the library or take one with the camera -> review the selected photos -> start -> progress per photo -> a grid grouped by Photo / Outfit (crop, name, category, colour, confidence, checkbox, edit, remove, select all/none) -> **ADD ALL TO CLOSET (n)** -> a result screen with per-item outcomes, retry for failures, and "Add those anyway" for duplicates. Items whose category is uncertain show the reason and alternatives and cannot be added until the person decides.

**Guarantees (backend, tested in `tests/test_batch_extract.py`, `tests/test_classify.py`):**
* Recognition only creates *drafts*. A closet item exists only after confirm.
* Confirm is idempotent per job: repeating it (double tap, retry after a network drop) never creates a second item (`already_saved`).
* Duplicates: across photos in a job (same category and dHash within 6) and against the closet; reported as `duplicate`, saved only with `allow_duplicates`.
* Partial failure: each entry has its own result; failed ones stay drafts and can be retried alone. The person's edits are kept.
* Ownership: jobs and drafts live in the account's private folder; another account's job id returns 404; tokens from another job are rejected.
* Limits: 20 photos, 60 MB per job, 2 active jobs, 24 h retention; throttles on create (6/10 min) and confirm (30/min).
* Cancel discards unconfirmed drafts and stored photos.

**API** (generated reference: [API_DOCUMENTATION.md](API_DOCUMENTATION.md)):
```
POST   /api/extract/jobs                 multipart files[] (<=20)      -> 202 {job_id, status, total, ...}
GET    /api/extract/jobs/{job_id}        poll                          -> {status, total, done, photos[{items[{status, name, category, confidence, alternatives, needs_confirmation, confirm_reason, stage_token, box, ...}]}], outfits, garments}
POST   /api/extract/jobs/{job_id}/confirm  {"items":[{"token","name?","category?","primary_color?","category_confirmed?"}],"allow_duplicates":false}
                                                                        -> {results[{token,status:saved|already_saved|duplicate|failed,item|reason}], saved, already_saved, duplicates, failed}
DELETE /api/extract/jobs/{job_id}        cancel
```
Outfit grouping is a heuristic (horizontal overlap of boxes in a photo), not a person detector; multi-person photos can be grouped wrongly and the person can fix this in review. Web has no batch screen yet (iOS only).
