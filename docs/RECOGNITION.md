# Photo upload and clothing recognition

Upload and recognition are two separate steps. Upload always works without recognition.

## Why recognition did not work before
There was never a recognition model: OFTLY only estimated a dominant colour from the photo. The upload path itself had three real problems, now fixed:
1. Photos over 8 MB (typical phone photos) were rejected. The browser now downscales to 1600 px JPEG (quality 0.86) before upload and corrects EXIF rotation, so phone photos go through.
2. HEIC/HEIF photos failed with a vague error. Browsers that can decode HEIC convert it on the device; otherwise the person sees a clear message to export as JPEG. The server also returns that message (HTTP 415) instead of a generic failure.
3. Failures were shown as a bare error. The preview and form are now left untouched on any failure.

## What recognition is now
OFTLY ships **no clothing-recognition model** and none was trained or evaluated, so it does **not** claim to recognise anything out of the box. `backend/app/recognise.py` is a ready slot for an operator-supplied ONNX image classifier:

| Setting | Meaning |
|---|---|
| `OFTLY_RECOGNISER_MODEL` | path to an `.onnx` classifier (input NCHW float32, output logits or probabilities) |
| `OFTLY_RECOGNISER_LABELS` | path to a JSON file: `{"labels": [...], "map": {"label": "oftly_category_id"}, "size": 224, "mean": [..], "std": [..], "min_confidence": 0.5}` |

Valid category ids: shirts, tshirts, tops_blouses, pants, jeans_shorts, skirts, dresses, shoes, bags, accessories, watches, sunglasses, jewelry, belts. A label that maps to nothing never produces a suggestion.

Behaviour: the photo is oriented upright, centre-cropped, normalised and classified. The result is only ever a **visible, reversible suggestion** ("Looks like T-shirts (87% sure). Undo"). It never overrides a category the person already chose, never saves anything, and below `min_confidence` it says it could not tell. With no model configured the form says "Automatic recognition isn't set up on this server" and the swipe picker is the way to categorise. A broken model or labels file disables recognition with a reason; it can never break uploads.

`GET /api/recognition/status` reports whether a model is configured. Only model files whose licence allows your use should be used (see `docs/MODELS_AND_LICENSES.md`).

## What is and is not tested
Tested (`tests/test_recognise.py`, `tests/frontend/cats_ui.py`): preprocessing incl. EXIF, ONNX inference, softmax, label mapping, thresholding, failure handling, HEIC message, browser downscale and orientation, the suggestion/undo UI. These use a **synthetic colour-based ONNX model** (`tests/onnx_synth.py`) that proves the plumbing only.

**Not tested and not claimed:** accuracy on real clothing photos (folded, crushed, on a bed or flat surface, hanging, rotated, several items, mixed lighting). That needs a real model and a labelled evaluation set, neither of which exists here. Evaluate any model you plug in on your own photos before enabling it for people.


## Zero-shot mode (added after 5.1)
See `docs/RECOGNITION_MODEL_EVALUATION.md`. `labels.json` may set `"mode": "zero_shot"`, `"text_embeddings"`, `"logit_scale"`, `"min_margin"`, `"resize": "squash"` and `"attributes"`. Valid category ids now include jackets, coats, traditional, other_clothing and the shoe sub-types. Verified only with a synthetic encoder.
