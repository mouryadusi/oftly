# Colour recognition

## Why a blue blazer came back "khaki"
The old method took the 4-colour median cut of the whole photo and picked the nearest name in RGB. In a worn-outfit photo the wall, floor and skin outnumber the jacket, so the backdrop (khaki) won; RGB distance also confuses navy, blue and black.

## What it does now (`backend/app/colour.py`)
1. **Garment region only.** A cut-out's alpha is the mask. Otherwise the border ring estimates a plain backdrop, which is removed; the centre of the frame is weighted higher.
2. **Perceptual comparison** in CIELAB. Coloured pixels weigh lightness less (so shadows and highlights vote for the same name); near-grey pixels are split by lightness only (black / charcoal / grey / white). Saturated variants (pure blue, vivid red) have extra reference points.
3. **Honest confidence.** Every result has `confidence`, `alternatives` and `uncertain` with a reason ("it could be navy or blue", "the garment could not be separated from the background"). The app must ask the person when `uncertain` is true. `/api/uploads` returns this as `colour`.
Names: black, charcoal, grey, white, cream, beige, camel, brown, khaki, olive, green, teal, navy, blue, light blue (sky), denim, purple, burgundy, red, pink, orange, yellow, mustard.

## Evidence
- `tests/test_colour.py` (37 tests, PASS): synthetic images only. Includes the reported case (blue blazer on a khaki wall → navy), backdrop colours never winning, shadows, cut-out masks, white-on-white and two-blue cases returning *uncertain*.
- **Accuracy on real photographs: NOT MEASURED.** No labelled photo set exists in the repository. Measure with `python3 scripts/eval_colour.py DIR` (instructions in the script). Do not quote an accuracy until that has been run on representative photos (lighting, backgrounds, men's and women's outfits, similar shades).
- Known limits: strong colour casts, heavy filters, patterned garments, a garment the same colour as the wall, and metals (gold/silver) are not handled; the system says uncertain in the first and last cases when it can tell.
