# AI recognition: pipeline, classification policy, licences, evaluation

**Status (2026-12-06): implemented and unit-tested with synthetic providers. No real model was downloaded, run or measured here (no torch, no weights, no model-host network, no labelled dataset). There is no accuracy figure. Do not describe recognition as accurate until `scripts/eval_detection.py` has produced a passing report on a labelled set.** Licence detail and hosting notes: [AI_LICENCES_AND_EVALUATION.md](AI_LICENCES_AND_EVALUATION.md).

## Pipeline (all on the backend; the iOS app contains no model, key or vendor URL)
```
photo(s) -> detector (text prompts -> boxes)   Grounding DINO   [binding written, UNVERIFIED, never run]
         -> segmenter (box -> mask)            SAM 2            [binding written, UNVERIFIED, never run]
         -> crop cut-out -> classify.refine()  category policy  [implemented, tested]
              \-> optional crop classifier     FashionCLIP-style via open_clip, local weights only [binding written, UNVERIFIED]
         -> attributes: palette colours, solid/patterned (measured from pixels)
         -> DRAFT (never a closet row) -> person confirms -> closet item
```
Lighter alternative already supported: an ONNX human-parsing segmenter (`OFTLY_SEGMENTER_*`, no torch). DINOv2 for similarity/duplicates and MMPreTrain were evaluated on paper only: duplicates currently use a perceptual hash (dHash, Hamming <= 6, same category), which is cheap and tested; DINOv2 embeddings are a possible upgrade once a labelled duplicate set exists. MMPreTrain was not adopted: no measured gain is possible without models and data.

## Controlled taxonomy and the "a shirt must not become shorts" policy (`backend/app/classify.py`)
* Categories are the closet's own ids; each has a body zone (upper / lower / full / feet). Unknown or custom categories are kept, never dropped.
* **Per-category thresholds**: default 0.50; confusable families (shirts/tshirts/tops_blouses, jackets/coats, pants/jeans_shorts/skirts, the shoe types, bags/accessories) need 0.60; `jeans_shorts` 0.60, `pants` 0.55, `skirts` 0.60. These are starting values, **not tuned**: tune them on a labelled set.
* **Position cross-check**: a lower-body label whose box sits above a top in the same photo (or a top below the trousers) is flagged, with the other zone's categories offered.
* **Classifier cross-check** (only when `OFTLY_CLASSIFIER_WEIGHTS/LABELS` load): a disagreeing classifier changes the category only if it clears that category's threshold and leads the detector's category by 0.15; either way the item is flagged. A classifier that errors flags the item; it never silently passes.
* **Output per garment**: `category`, `confidence`, up to 3 `alternatives` (`classifier` | `position` | `same_area`), `needs_confirmation`, `confirm_reason`.
* **Enforcement**: the server refuses to save a draft with `needs_confirmation` unless the person confirms (`category_confirmed: true`) or picks a different category; the app shows the reason and the alternatives and keeps such items out of ADD ALL until decided. Calibration: confidence is the detector/classifier score, not calibrated. `recog_eval.calibration` measures ECE on a labelled set.
* Attributes returned: colour (primary/secondary, measured), pattern (solid vs patterned only). **Not returned, because nothing measures them yet:** sleeve length, neckline, fit, material, subcategory beyond the detector's prompt name. The app tells the person "Brand and material could not be identified" rather than inventing them.

## Evaluation (the only way to earn an accuracy claim)
`backend/app/recog_eval.py` (pure functions): IoU matching, per-category precision/recall/F1, micro/macro F1, calibration (ECE), and `confusion()` (matrix, per-category accuracy, top confusions such as shirts -> jeans_shorts). Gate: `OFTLY_RECOGNITION_EVAL_REPORT` must show >= 100 images, >= 300 garments, >= 20 per category, macro-F1 >= 0.80, ECE <= 0.15; otherwise the product makes no accuracy statement. **Not done:** a labelled dataset (needs real, consented, rights-cleared photos spanning categories, colours, patterns, lighting, backgrounds, angles, overlaps and multi-person scenes), real-model runs, segmentation-quality (mask IoU), time and memory measurements.

## Licences (verify before commercial use; nothing here is legal advice)
| Component | What was read | Open item |
|---|---|---|
| Grounding DINO | Code Apache-2.0 per its README (2026-12-04) | Weights' training-data terms unverified: the real risk |
| SAM 2 / 2.1 | Apache-2.0 per its README (2026-12-04) | SA-V dataset licence not confirmed; record it |
| FashionCLIP, DINOv2, MMPreTrain | **Not read in this work.** Recollection only (permissive code licences; checkpoint and training-data terms differ per model) | Read each model card and LICENSE for the exact checkpoint before use |
| Gemini free tier | Terms read 2026-12-04: may train on and show inputs to reviewers; not for EEA/UK/CH | Development-only on owned data; never user photos |

## Install (self-hosted, untested here)
Install torch, transformers, sam2 (and open_clip for the classifier) on the target host from an authorised source after `pip-audit`; place weights in local directories; set `OFTLY_DETECTOR`, `OFTLY_DETECTOR_LABELS`, optionally `OFTLY_CLASSIFIER_WEIGHTS` and `OFTLY_CLASSIFIER_LABELS`, and `HF_HUB_OFFLINE=1`; run `scripts/smoke_detector.py` first. Variables are listed in [ENVIRONMENT_VARIABLES.md](ENVIRONMENT_VARIABLES.md).

## Model selection (decided 2026-12-11; licences read from model cards/repos that day)
| Candidate | Licence found | Fit | Decision |
|---|---|---|---|
| **Grounding DINO tiny** (IDEA-Research, 0.2B) + **SAM 2.1 hiera-tiny** (Meta, 38.9M) | Both **Apache-2.0** (HF cards; SAM 2 repo: "checkpoints ... licensed under Apache 2.0") | Open vocabulary: every requested garment/accessory is a text prompt; SAM 2 gives a pixel cut-out | **SELECTED.** Already bound in `detector_models.py`. Training-data terms of Grounding DINO are not stated on its card: open item |
| SegFormer-B2 clothes (mattmdjaga) | Card: "other" -> NVIDIA SegFormer licence, which states "may be used non-commercially ... research or evaluation purposes only" | 18 human-parsing classes | **REJECTED: non-commercial** |
| YOLOS-Fashionpedia (valentinafeve) | Card: MIT; base YOLOS (hustvl) Apache-2.0. Fashionpedia dataset terms page could not be read | 46 fashion categories incl. watch, bag, hat, shoe; boxes only | Not selected: data terms unverified; closed vocabulary; still needs SAM 2 for cut-outs. Possible later second opinion once the dataset terms are read |
| U2-Net cloth segmentation | Card: MIT (levindabhi), trained on iMaterialist-Fashion (terms not checked) | Only 4 classes (upper / lower / full body) | Not selected: cannot separate shoes, bags, hats, watches |
Weights are never bundled in the ZIP or fetched at request time: `scripts/fetch_models.py` downloads at build time and fails the build unless each file matches a pinned sha256 (`deploy/recognition/models.json`). Hashes are empty until you run `--pin` once on a trusted machine and commit the file: an unpinned model is not "verified".

## What recognition returns, and what it does not
Category (from the prompts in `deploy/recognition/detector_labels.json`: shirt, T-shirt, blouse, sweater, jacket, blazer, coat, dress, trousers, jeans, shorts, skirt, sneakers, boots, sandals, heels, dress shoes, handbag, backpack, belt, watch, sunglasses, hat, scarf, necklace, bracelet), confidence, measured colour and solid/patterned, a cut-out, alternatives and a confirm reason. **Brand and material are NOT identified**: no component reads logos or fabric, and the app says so instead of guessing. Shirt vs T-shirt vs blouse and jeans vs trousers are the likeliest confusions; the classify policy flags them for confirmation.

## Deploying (not done: needs Docker, network to the weight host and a server with ~3 GB RAM)
1. On a trusted machine with network: `pip install huggingface_hub`; `python scripts/fetch_models.py --dest /tmp/m --pin`; commit `deploy/recognition/models.json`.
2. Build: `docker build -f Dockerfile.recognition -t oftly-recognition .` (the build fails if any hash differs).
3. Run on a host with >= 3 GB RAM and a persistent disk for `OFTLY_DATA` (a free 512 MB tier will not hold the models). CPU inference may take seconds to tens of seconds per photo: **unmeasured**. Check with `scripts/smoke_detector.py PHOTO.jpg` inside the container, then `GET /api/outfits/extract/status`.
4. Measure with `scripts/eval_detection.py` on a labelled set before any accuracy claim.
Hosting cost is a financial decision for you; the image is the same on any provider that can run a container of that size.

## Runtime guards and observability (implemented and unit-tested with a synthetic model, 2026-12-11)
* Pixel limit (`MAX_PIXELS` 40 MP) checked before decoding; photo bytes limit 8 MB; work size 1280 px; EXIF orientation applied.
* `OFTLY_INFERENCE_CONCURRENCY` (default 1), `OFTLY_INFERENCE_TIMEOUT` (60 s), `OFTLY_INFERENCE_QUEUE_WAIT` (20 s): a hung model returns "took too long"; a saturated one returns "busy"; model exceptions give a generic message (no paths leak).
* `GET /api/extract/status` now includes `inference` counters (runs, ok, errors, timeouts, busy, last and mean ms). No photo or account data. Log lines carry counts and times only.
* The staged review items carry `box` (region as fractions), `primary_color`, `pattern` (solid/patterned only) and confidence; brand and material are never returned.
* Real-model test: `tests/test_recognition_real.py` (skips until weights + labelled photographs exist). CI: `.github/workflows/recognition.yml` (manual, never run).

## From photo to outfit and wear (automatic)

When a batch is confirmed (`POST /api/extract/jobs/{id}/confirm`), each photo with at least two confirmed closet items becomes one saved outfit, named automatically, and
today's wear is recorded unless the request sets `log_wear: false`. The response lists them under `outfits` (`outfit_id`, `wear_logged`, `wear_date`). Repeating the call
creates nothing twice. The wear date is "today" because a photo carries no reliable wear date; the diary entry can be removed. Covered by `tests/test_auto_outfit.py`
(handler level, not HTTP). Preference learning from these interactions is not implemented beyond the existing save/wear feedback signal.
