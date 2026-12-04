# AI recognition: zero-licence-fee architecture, licence audit, evaluation gate

Written 2026-12-04. **Status: architecture implemented and unit-tested with synthetic models. No real model has been downloaded, run or measured here (no torch, no weights, no network to model hosts). No accuracy figure exists. Do not describe recognition as accurate until `scripts/eval_detection.py` has produced a passing report.**

## 1. Architecture (all on the backend, nothing on the phone)
```
iPhone ──HTTPS+session cookie──▶ OFTLY backend ──▶ detector (text prompts → boxes) ──▶ segmenter (box → mask) ──▶ cut-outs ──▶ DRAFTS
                                      │                                                                                   │ person confirms
                                      └─ per-account private folder, not served by any route                              ▼
                                                                                                                        closet items
```
* `backend/app/detector_provider.py`: model-independent logic (prompt→category map, score threshold, NMS, one-item-per-region, area filter). Tested.
* `backend/app/detector_models.py`: bindings for **Grounding DINO** (via `transformers`) and **SAM 2** (via `sam2`), loaded from **local directories only**. **UNVERIFIED: never executed.** First run: `scripts/smoke_detector.py`.
* The older ONNX human-parsing segmenter slot (`OFTLY_SEGMENTER_*`) still works and is the lighter alternative (no torch).
* Output is the same draft/confirm flow as before: nothing becomes a closet item until the person confirms it.
* **Keys and the app:** the iOS project contains no AI key, no vendor URL and no third-party SDK (enforced by `tests/test_recognition_architecture.py` and `test_ios_contract.py`). The app only talks to OFTLY.
* **Photo protection:** photos are processed in memory on the OFTLY server, stored only in the owner's account folder (originals under `private/`, never served), removed with the account, and never sent to a third party by the product code.

## 2. Candidate audit (what was read, and what was not)
| Component | Licence evidence found | Not verified / action before commercial release |
|---|---|---|
| **Grounding DINO** code | Repository README states **Apache-2.0** (read 2026-12-04). Hugging Face mirror (`ShilongLiu/GroundingDINO`) also declares Apache-2.0 | The LICENSE file text was not displayed; read it |
| Grounding DINO **weights** | README lists training data: Swin-T = Objects365, GoldG, Cap4M; Swin-B adds COCO, OpenImage, ODinW-35, RefCOCO | **Training-data licences are unverified and are the real risk.** Several of those sets carry research-only or mixed-source terms. NVIDIA publishes a separate "commercial licence" Grounding DINO and states it trained only on commercially licensed images and "only commercial subset" of labelled sets: that shows the question is real but is not proof the open weights are non-commercial. **Get legal advice on the exact checkpoint**, or use NVIDIA's commercially licensed model under its EULA |
| Swin backbone, BERT text encoder (inside Grounding DINO) | not checked here | Check each component licence |
| **SAM 2 / SAM 2.1** code, checkpoints, training code | README states **Apache 2.0** (read 2026-12-04). Sizes: tiny 38.9M, small 46M, base+ 80.8M, large 224.4M parameters | The SA-V *dataset* licence is not stated on the page I read (do not assume); a connected-components helper from `cc_torch` has its own licence file (`LICENSE_cctorch`), unnamed there. Inference with the checkpoints does not need the dataset, but record the answer |
| **Gemini API, free tier** | Terms (read 2026-12-04, `terms_10_17_25`): unpaid-tier prompts, images and outputs may be used to improve Google's products and train ML; **human reviewers may read inputs and outputs**; "do not submit sensitive, confidential, or personal information to the Unpaid Services"; **only Paid Services may be used for users in the EEA, Switzerland and the UK**. Paid: not used to improve products, logged for a limited period | **Pricing and free-tier limits were not read** (page not retrievable); check them yourself. Re-read the current terms before any use |
| Marqo-FashionSigLIP, SegFormer-style clothes parsers, others | see `RECOGNITION_MODEL_EVALUATION.md` | Unverified recollection; read the model card of the exact files |

### Decisions
1. **Production recognition = self-hosted.** Fixed server cost, no per-photo fee, photos stay on the operator's server.
2. **Gemini free tier is development-only and never touches user photos.** A user's outfit photo is personal data, the free tier lets Google train on it and have people read it, and it is not permitted for EEA/UK/Swiss users. It is implemented only as `scripts/gemini_dev_probe.py` on a dataset the developer owns, behind four refusals (hosted platform, explicit opt-in variable, key present, model named), metadata stripped before sending, key read from the environment only. No product module imports it (test-enforced). Using Gemini in production would need the *paid* tier, a data-processing review, an updated privacy policy and App Privacy answers, explicit user consent, and it would be a recurring cost: not recommended.
3. Grounding DINO is only acceptable commercially once its weights' training-data terms are cleared (or the NVIDIA commercial variant is licensed). SAM 2 (Apache-2.0) looks clear subject to the notes above.

## 3. Hosting and cost (estimates are NOT measurements)
* The torch route is far heavier than the ONNX route. A small free hosting instance (e.g. 512 MB) will not run it; plan for a paid instance with several GB of RAM, CPU-only, and **measure** with `scripts/smoke_detector.py` (latency per photo, peak memory) before choosing a plan. I did not measure either.
* Cost model: a fixed monthly server fee, no per-photo or per-token fee. If latency on CPU is unacceptable, options are the lighter SAM 2 tiny checkpoint, fewer prompts, smaller input size, or the ONNX segmenter. A GPU is a larger fixed cost.
* Pin versions of `torch`, `transformers` and `sam2` only after the smoke test and `pip-audit` pass on the target machine (PyPI is blocked in this build environment).
* Run with `HF_HUB_OFFLINE=1` so nothing is fetched at runtime.

## 4. Measuring accuracy before any claim
1. Build an evaluation set you are licensed to use (your own photos, or a dataset whose licence allows it; **not users' photos** without explicit opt-in consent). Label each garment with an OFTLY category and a box (`scripts/eval_detection.py` docstring has the format; the file must state licence and consent).
2. Minimum for the gate (env-overridable, defaults in `recog_claims.py`): ≥100 images, ≥300 garments, ≥20 per reported category, macro-F1 ≥ 0.80 at IoU 0.5, expected calibration error ≤ 0.15, and the report must be for the model that is running now.
3. `python3 scripts/eval_detection.py DATASET --out docs/reports/recognition_eval.json`, then set `OFTLY_RECOGNITION_EVAL_REPORT`. `/api/extract/status` then returns `evaluation.claims_allowed`; the iOS app shows "experimental, not accuracy-tested" whenever it is not true. Colour accuracy is measured separately (`scripts/eval_colour.py`).
4. Report errors honestly: low-light, occlusion, layered outfits (blazer over shirt), patterns and similar colours are the expected weak spots.

**Measured results to date: none.** The metric code is covered by hand-computed tests; a bug found while exercising the script (categories with no detections inflating macro-F1) was fixed and tested.

## 5. Owner actions
1. Read the licence files and training-data terms of the exact Grounding DINO and SAM 2 files; get counsel's view; record it here.
2. Provision a suitable server, download weights to local paths, install torch/transformers/sam2, run `scripts/smoke_detector.py` (first-ever execution of the bindings: expect to fix version differences).
3. Build the labelled evaluation set; run `eval_detection.py`; only then announce recognition.
4. Keep `GEMINI_API_KEY` out of the server and the repository; use it only locally for experiments.

Sources read: [Gemini API Additional Terms (Oct 2025)](https://ai.google.dev/gemini-api/terms-archive/terms_10_17_25) · [SAM 2 repository](https://github.com/facebookresearch/sam2) · [Grounding DINO repository](https://github.com/idea-research/groundingdino) · [Grounding DINO Hugging Face mirror](https://huggingface.co/ShilongLiu/GroundingDINO/blob/main/README.md) · [NVIDIA commercially licensed Grounding DINO](https://docs.api.nvidia.com/nim/reference/nvidia-nv-grounding-dino).
