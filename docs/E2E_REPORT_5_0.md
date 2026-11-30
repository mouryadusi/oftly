# End-to-end report, 5.0

**What was run, where.** No FastAPI, uvicorn or argon2 exists in this sandbox, so **no HTTP end-to-end run against a live server was possible.** The journeys below were run through the real route functions on a real per-account SQLite file, and through a real Chromium browser against those same functions (`tests/frontend/mock_backend.py`, flag `real_wardrobe`).

| Journey step | Evidence | Result |
|---|---|---|
| Register, age band, log in, log out, protected screens, delete account | Needs HTTP + argon2 (`tests/frontend/e2e_real.py` is written, **never executed**) | **NOT VERIFIED** (owner action: `pip install -r requirements-dev.txt; python3 tests/frontend/e2e_real.py`) |
| Add shirt, trousers, shoes, accessories and verify placement | `tests/test_journey_50.py`; `tests/frontend/wardrobe_ui.py` (every garment kind through the real form) | PASS |
| Edit garment (category moves it between sections) | journey test, wardrobe_ui | PASS |
| Invalid input refused, nothing saved | journey test (bad category, empty name, formality 9) | PASS |
| Delete garment, outfit rule (outfits left with fewer than two pieces and their diary entries are removed; others kept) | wardrobe_ui, test_wardrobe_50 | PASS |
| Style Me from owned garments only | journey test | PASS |
| Save outfit; same outfit twice in a day gives one diary entry | journey test | PASS |
| Diary month grid, entry removal keeps garments and outfits | journey test, diary_ui | PASS |
| Wear history and outfits in hanger view | test_wardrobe_50, wardrobe_ui | PASS |
| Style memory: suggestion is not a preference; learning off removes influence; forget one pairing; full reset | journey test, colour_pairs_ui | PASS |
| Export | `tests/test_backup.py`, security suite (handler level) | PASS at handler level; download over HTTP NOT VERIFIED |
| Wipe wardrobe data | journey test | PASS |

Totals this pass: offline suite **379 passed**; browser suites run one at a time all passed (counts in TEST_RESULTS.md). Failures found and fixed on the way are listed there, including one real bug in the new Home shelf (wrong diary query parameter).
