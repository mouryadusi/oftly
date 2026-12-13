# Recognition evaluation report

**Status: NOT RUN. There are no recognition results, accuracy numbers, confidence scores or timings in this report, because no real photograph has been processed by the real model.**
Model weights and the machine needed to run them were not available where this was prepared. Nothing below is a measurement of OFTLY.

## What exists
- 19 image files were supplied; two are byte-identical, so the set has **18 distinct photographs** (Pexels, individually collected; licence evidence in `evaluation/pexels_provenance.json`).
- Ground truth: `evaluation/annotations_draft.json`, **machine-assisted** (written by Claude from 750-pixel screenshots; not independently verified; rows marked medium or low confidence need a person's review). Brands and materials are deliberately not annotated.
- Harness: `scripts/eval_real_photos.py` (validator, scorer, runner that refuses to start without the real detector and segmenter), `scripts/build_pexels_manifest.py` (matches originals to annotations by image similarity), `scripts/mac_eval_setup.sh`. Scorer arithmetic and provenance rules are unit-tested (`tests/test_eval_scorer.py`); that is not a recognition test.
- Consent: **no model release is documented for any pictured person.** A Pexels licence covers using the photo, not their consent. The photographs are not in this package and must not be redistributed or published.

## Annotated ground truth (data, not results)
| Photo | Annotated garments (category, colour, pattern; confidence) | Slots not visible | Note |
|---|---|---|---|
| a01 | jackets (beige; high); tops_blouses (black; medium); skirts (blue; high); belts (white, text; medium); sunglasses (pink; medium); other_clothing (black, mesh; low) | shoes |  |
| a02 | tshirts (white, striped; medium); jeans_shorts (blue; high); sneakers (black; medium); other_clothing (white, striped; medium) | none flagged |  |
| a03 | tops_blouses (black; medium); pants (orange; high); boots (black; medium) | accessory |  |
| a04 | tshirts (yellow, graphic; medium); accessories (black; medium); jewelry (silver; high) | bottom, shoes |  |
| a05 | tops_blouses (black; high); pants (black; high); boots (black; high); jackets (black; medium); tshirts (white; medium); jeans_shorts (blue; high); watches (silver; low) | none flagged | two people |
| a06 | shirts (blue; medium); skirts (cream; high); heels (black; high); other_clothing (white; medium); sunglasses (orange; medium); jewelry (black; medium) | none flagged |  |
| a07 | coats (brown; high); tops_blouses (black; medium); skirts (black; high); boots (black; high) | none flagged |  |
| a08 | tops_blouses (red; high); jeans_shorts (black; high); jackets (black; high); belts (red, text; medium); sunglasses (red; high); sneakers (white; high) | none flagged |  |
| a09 | jackets (brown; high); tops_blouses (white; medium); jeans_shorts (blue; high); belts (beige; high); sneakers (black; low) | none flagged |  |
| a10 | duplicate of a09 (byte-identical file); excluded | | |
| a11 | tshirts (black; high); pants (grey, camouflage; high); boots (black; high); jewelry (silver; high); watches (silver; medium) | none flagged |  |
| a12 | shirts (black; high); other_clothing (white, quilted; medium); other_clothing (black, textured; low); pants (black; medium); accessories (black; high); jewelry (silver; medium) | shoes |  |
| a13 | tshirts (grey; high); skirts (burgundy; high); jewelry (green; medium) | shoes |  |
| a14 | tops_blouses (black, lace; high); jeans_shorts (grey; medium) | shoes |  |
| a15 | tops_blouses (pink, graphic; medium); jeans_shorts (purple; medium); shoes (cream; low); sunglasses (pink; high); jewelry (gold; medium) | none flagged |  |
| a16 | tops_blouses (black; high); pants (black; high); sandals (black; high); sunglasses (black; high); belts (silver; medium); jewelry (silver; medium) | none flagged |  |
| a17 | jackets (black; high); tops_blouses (black; medium); pants (black; medium); jewelry (silver; high) | shoes |  |
| a18 | jackets (orange; high); tops_blouses (black, lace; high); pants (black; high); sneakers (pink, colour-block; high) | none flagged |  |
| a19 | tops_blouses (black; high); pants (white; medium); boots (grey; medium); jewelry (silver; low) | none flagged |  |

## Scenarios the 18 photographs can and cannot cover
- Can: shirt/top + trousers/skirt + shoes + accessories, layering, several patterns and colours, studio and outdoor light, low light, varied poses, two photos with two people, one photo with the lower body out of frame.
- Cannot (need controlled images, not fabricated here): shirt alone, trousers alone, a deliberately unclear photograph.

## How to produce the real results
1. `bash scripts/mac_eval_setup.sh <photos dir> <out dir>` (installs dependencies, exports Fashion SigLIP with the existing exporter, builds `evaluation/manifest.json`). **Not yet run.**
2. Install the detector stack (`torch`, `transformers`, the `sam2` package) and point the `OFTLY_*` model variables at the local weights (see `MODEL_LICENCES.md`, `docs/AI_RECOGNITION.md`).
3. `python3 scripts/eval_real_photos.py run evaluation/manifest.json --images <dir> --out <out>` writes the unedited response per photo and `report.json` (precision, recall, colour and pattern accuracy, invented garments in not-visible slots, failures, P50/P95 latency).
4. Compare each raw response with the annotations by hand; review the styling text with the rubric in `evaluation/README.md`.

Proposed acceptance thresholds (not yet tested): precision >= 85 %, recall >= 75 %, colour >= 80 %, no invented garments in not-visible slots, failure rate <= 5 %, P95 <= 5 s.
