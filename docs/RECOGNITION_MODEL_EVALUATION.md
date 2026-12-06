# Recognition model evaluation (desk research, no model downloaded)

> **Newer, with verified licence reads and the Gemini/Grounding DINO/SAM 2 decisions: see [AI_LICENCES_AND_EVALUATION.md](AI_LICENCES_AND_EVALUATION.md).** The licence statements in this older file are recollection only.

**Status: no recognition model is installed or tested.** The sandbox cannot reach any model host (re-checked 2026-11-29: Hugging Face, PyPI, npm and the GitHub model URLs are refused by the egress proxy), so nothing below was downloaded, run or measured. Licence statements are from my recollection of public model cards and **must be re-read on the exact files you download**; I have not verified them. Do not ship any weights whose licence you have not read.

## What is implemented and what it needs
`backend/app/recognise.py` now supports two model styles in the same slot:
1. **Classifier** (an ONNX that outputs class scores): the original mode.
2. **Zero-shot, CLIP/SigLIP style** (`"mode": "zero_shot"`): an ONNX image encoder plus a JSON of text embeddings per label. Confidence is the scaled-softmax share among OFTLY's own labels, so it is a *relative* confidence, not a probability that the photo is that garment. A `min_margin` rule abstains when the top two labels are close. Optional attribute groups (pattern, sleeve, ...) each have their own floor and appear only when the category itself was confident. Pattern pre-fills the Pattern field (visible, undoable). Sleeve and other attributes are returned by the API but not yet stored (OFTLY has no field for them).

`scripts/export_fashion_siglip.py` (run on a machine with internet and torch + open_clip) produces `model.onnx`, `text.json` and `labels.json`. **It has never been run** (no network, no torch here), so treat it as unverified. `scripts/eval_recognition.py` measures top-1, abstention, per-category precision/recall and confusions on your labelled folders; it works for both modes.

Tested here with a synthetic encoder only: cosine/softmax math, margin, attribute thresholds, bad-file handling, squash-vs-crop preprocessing, category-id consistency, and the web suggestion flow (`tests/test_recognise.py`, `tests/frontend/cats_ui.py`). **That proves plumbing, not recognition accuracy.**

## Candidates
| Option | What it offers | Licence (to verify) | Fit and risks |
|---|---|---|---|
| Marqo-FashionSigLIP | Zero-shot fashion retrieval/classification, one image embedding, good for categories and attributes via text prompts | Published on Hugging Face as Apache-2.0 as far as I recall | Best fit for the zero-shot slot. Whole-image classifier: **no per-garment boxes or masks**, so several garments in one photo are not separated. ~200M parameters: CPU inference per photo is fast enough for upload-time use on a modest server but heavier than a mobile net; check memory on your host. ONNX export untested |
| FashionCLIP (patrickjohncyh) | Earlier fashion CLIP fine-tune | Model card licence needs checking (it was trained on a catalogue dataset); read it | Weaker than the Marqo model in Marqo's own published comparisons; licence less clear |
| OpenAI CLIP / Google SigLIP (general) | General zero-shot | CLIP: MIT; SigLIP: Apache-2.0 (verify) | Works but not fashion-tuned; expect weaker fine categories |
| Detection/segmentation models trained on DeepFashion2 or Fashionpedia | Per-garment boxes and masks, the real route to multi-garment photos | **Unclear**: dataset terms are often non-commercial or mixed; some detector codebases are AGPL | Do not use until the exact weights and dataset terms are cleared. OFTLY's existing segmenter slot (`outfit_extract.py`) accepts an operator-supplied ONNX |
| Hosted vision APIs | Strong general vision, possibly brand/logo text | Commercial terms per provider | Sends users' private photos to a third party: needs privacy-policy and App Privacy changes, server-side key handling, and an explicit consent decision. Not built |

## Brand and logo recognition
**Not implemented and not offered.** Reliable logo recognition needs a purpose-trained model plus trademark and accuracy review; zero-shot guesses would invent brands. It stays off until a model is measured on real labelled photographs.

## Owner steps to unlock recognition
1. On a networked machine: confirm the licence of the exact model files; run `export_fashion_siglip.py`; check ONNX loads with `onnxruntime`.
2. Put `model.onnx`, `text.json`, `labels.json` on the server; set `OFTLY_RECOGNISER_MODEL` and `OFTLY_RECOGNISER_LABELS`; install `onnxruntime` and `numpy`.
3. Photograph or collect at least ~30 real labelled photos per category, including awkward ones; run `scripts/eval_recognition.py`; adjust `min_confidence` and `min_margin` from the measured result.
4. Only then say recognition exists. Until then the app says it is not set up.
