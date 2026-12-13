# Real-photo recognition evaluation

**Status: NOT RUN.** No real photograph has been processed by the real model. This sandbox cannot download model weights or reach image hosts, so the dataset is empty
(`manifest.json` has `"images": []`) and every metric below is *undefined*, not zero or good. The harness is built and its arithmetic is unit-tested
(`tests/test_eval_scorer.py`, which tests scoring and provenance rules only, not recognition).

## Dataset rules
- 20 photographs sent through the normal upload path (`kind: upload`) and 20 independent external sources (`kind: url_source`). OFTLY has no URL-ingestion for outfit photos,
  so the second group is downloaded where the licence permits and then uploaded: report these separately and never call them URL-ingestion results.
- Each entry needs `source_url` (https), `attribution`, `licence` (cc0, cc-by, cc-by-sa, unsplash, pexels, pixabay, own-with-consent, written-permission) and ground-truth `garments`
  (`category` using OFTLY ids, optional `colour`, `pattern`) plus `not_visible` (slots genuinely absent from the frame). A search-engine result is not a licence.
  Photos of identifiable people also need `consent_documented`. `python3 scripts/eval_real_photos.py validate evaluation/manifest.json` rejects anything else.
- Photographs are NOT committed unless the licence allows redistribution; keep them outside the repository and pass `--images DIR`.
- Scenarios to cover (tag them in `scenarios`): shirt alone; trousers alone; shirt+trousers without shoes; plus shoes; plus accessories; layering; similar colours; contrasting colours;
  patterned shirt with plain trousers; partly obscured; low light; varied backgrounds; several people; one identifiable garment; an unclear photograph (expected: honest "nothing found" or low confidence).

## Running (needs real weights; see `docs/AI_RECOGNITION.md`)
1. Run the `recognition` GitHub workflow (fetches and pins weights), download weights to a directory, install pinned torch/transformers.
2. Export the `OFTLY_DETECTOR*` / `OFTLY_GDINO_DIR` / `OFTLY_SAM2_*` variables as `tests/test_recognition_real.py` does.
3. `python3 scripts/eval_real_photos.py run evaluation/manifest.json --images <dir> --out <dir>`. The run refuses to start unless the real detector+segmenter is loaded.
   It writes each photo's unedited pipeline response to `<out>/raw/<id>.json` and `<out>/report.json`.

## What is measured (all from the raw responses, against the annotations)
Garment precision and recall, false positives, missed garments, colour accuracy, pattern accuracy, garments invented in slots marked `not_visible`, processing failure rate,
latency P50/P95 (single process, one photo at a time, on the stated machine) and matched-detection counts per confidence bin. Outfit creation, persistence and wear logging are checked
by the confirm flow (`tests/test_auto_outfit.py` at handler level; the HTTP and UI path must be run separately). Duplicate detection, segmentation quality and UI rendering need manual review
of the saved cut-outs and screenshots.

## Proposed acceptance thresholds (not yet met or tested; revise only with a written reason)
Precision ≥ 85 %, recall ≥ 75 %, colour ≥ 80 %, zero invented garments in `not_visible` slots on the unclear and single-garment scenarios, processing failure rate ≤ 5 %,
P95 ≤ 5 s on the stated hosting tier for the initial result. Shirt-vs-jacket and trousers-vs-shorts are reported separately because they are flagged for confirmation.

## Recommendation review rubric (manual, on a sample of at least 20 outputs)
For every sentence of "the read" mark one of: **supported** (visible in the photo and correct), **incorrect**, **generic** (would be said of any outfit), **unsupported** (no visible evidence, e.g. a claim about
material, brand or a piece not detected), **insufficient evidence** (the photo cannot show it; the app should have said so). Separate objective checks (is the colour harmony statement true of the detected colours?)
from taste. Track the distribution of balance scores: a pipeline that scores nearly everything high fails the review.
