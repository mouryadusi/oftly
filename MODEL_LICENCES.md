# Model and asset licences

This is a record of what was read, not legal advice. **Nothing here clears OFTLY for commercial release.** No model weights are included in this package; none could be downloaded where it was prepared, and none are redistributed.

| Component | Licence as read | Read when / where | Open questions |
|---|---|---|---|
| Grounding DINO tiny (IDEA-Research) | Apache-2.0 (model card / repository README) | 2026-12-04 (see `docs/AI_LICENCES_AND_EVALUATION.md`) | **Training-data terms unverified.** The listed training sets (Objects365, GoldG, Cap4M and others) have mixed or research-only terms. Get legal advice on the exact checkpoint, or licence NVIDIA's commercial variant |
| SAM 2.1 hiera-tiny (Meta) | Apache-2.0 (repository README) | 2026-12-04 | SA-V dataset licence not stated on the page read; `cc_torch` helper has its own licence file |
| Marqo-FashionSigLIP | `apache-2.0` in the Hugging Face model card metadata | 2026-12-13 | Card says it was fine-tuned from ViT-B-16-SigLIP (webli); the card names no training dataset (benchmark sets are listed for evaluation only). The base model's weights and data terms were **not** checked |
| SegFormer-B2 clothes (NVIDIA) | Non-commercial: **rejected** | `docs/AI_LICENCES_AND_EVALUATION.md` | |
| Gemini free tier | Must not process private wardrobe photos | `docs/AI_LICENCES_AND_EVALUATION.md` | Not used for photos |
| Fraunces typeface | SIL OFL 1.1 (`OFL-Fraunces.txt` in the repo) | | Bundled in the iOS app |
| Optional external engine package (named in `docs/AI_DOCUMENTATION.md`) | **No licence file known** | | Obtain a licence before any commercial release; the app runs without it |

Model hashes: `deploy/recognition/models.json` has `"sha256": {}` **empty on purpose**. They are pinned only by running the `recognition` GitHub workflow (or `scripts/fetch_models.py --pin`) where the weights can be downloaded; verification fails closed without a pin.

Where to get the weights: `scripts/fetch_models.py`, `deploy/recognition/models.json`, `docs/AI_RECOGNITION.md`. Fashion SigLIP is exported with `scripts/export_fashion_siglip.py` (needs `torch`, `open_clip_torch`, `onnx`, `onnxruntime`). Grounding DINO and SAM 2 are **not** clothing classifiers: they find and cut out garments; classification is the separate zero-shot or classifier step.
