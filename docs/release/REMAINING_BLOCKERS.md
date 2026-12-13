# Remaining blockers

OFTLY is **not submission-ready**. Gate status:

| Gate | State |
|---|---|
| iOS app compiles | **BLOCKED** (no Xcode here) |
| Unit and UI tests executed | **BLOCKED** |
| Release archive validates, signing verified, error 90474 checked | **BLOCKED** |
| Live backend verified (Render, disk, Supabase, HTTP/CSRF/CORS) | **BLOCKED** |
| Critical security issues resolved | no critical issue is known; a live security review is **not done** |
| Privacy declarations accurate | drafted; owner and legal approval required |
| App Store metadata complete | drafted; URLs, age-rating answers and screenshots need you |

## Needs your Mac
1. Run the commands in `BUILD_AND_TEST_RESULTS.md`; send `build.log` and `test.log`. I fix genuine compile errors from them.
2. Run the UI tests on a simulator; archive; validate; export (needs your team `22S2U95C2M` signing).
3. Real-device test: camera, photo picker, VoiceOver, Dynamic Type, launch time, memory.

## Needs your accounts or credentials
- Apple Developer account: signing, App Store Connect record, TestFlight. The ASC key stays on your machine.
- Render and Supabase: staging URL and a test account for live HTTP and persistence checks.
- Google OAuth web client id; Apple Services ID and https return URL (`docs/WEB_SIGN_IN.md`).

## Needs your decisions or content
- Privacy policy URL and support URL (real, owner-approved); privacy nutrition-label answers; age-rating answers; export-compliance confirmation (`ITSAppUsesNonExemptEncryption=false` is set; confirm it).
- DM Serif Display font files and licensed photography (the web uses Fraunces and drawn art until then).
- Labelled garment photos for a genuine recognition evaluation.

## Known gaps in the product
- No cart, no remote push (nothing in the product would trigger it), no web notifications.
- Local daily reminder and MetricKit diagnostics are written but never compiled or run on a device.
- Legacy page functions remain in `frontend/app.js` (overridden, unreachable); not deleted.

## Update 2026-12-11 (recognition)
* Decision made without waiting: Grounding DINO tiny + SAM 2.1 tiny (Apache-2.0). Rejected: SegFormer-clothes (NVIDIA licence, non-commercial). See docs/AI_RECOGNITION.md.
* STILL BLOCKED, needs a machine with network and a server you pay for: (1) `python scripts/fetch_models.py --dest <dir> --pin`, then commit `deploy/recognition/models.json`; (2) build and run `Dockerfile.recognition` on a host with ~3 GB RAM (a cost decision); (3) `scripts/smoke_detector.py` on a real photo; (4) `scripts/eval_detection.py` on a labelled set. Until then the app honestly reports recognition as unavailable. Brand and material are not recognised at all.
* Open licence items: Grounding DINO training-data terms (not on its card); Fashionpedia terms page not readable here.
* iOS tests (2026-12-11): 92 unit + 3 UI passed; 7 account UI tests skipped pending a disposable account on a local backend.


## Real-world recognition evaluation (added 2026-12-13)
Harness built (`scripts/eval_recognition.py`, `evaluation/`), **not run**. Blockers, none of which can be removed from the build sandbox:
1. Model weights cannot be downloaded here, so there is no real inference (run the `recognition` workflow; install torch).
2. Image hosts are not reachable here and no licensed photographs exist. A person must collect 20 + 20 photographs, check each licence and fill `evaluation/manifest.json`.
3. The seven account UI tests need Xcode, a simulator and a running backend with the real model.
4. P50/P95 latency can only be measured on the target host.
