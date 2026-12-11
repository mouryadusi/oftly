# AI documentation

**Status:** what exists is described below. The recognition models have never been run, so no accuracy, latency or memory figure exists. Details: [AI_RECOGNITION.md](AI_RECOGNITION.md), [VEYA_INTEGRATION.md](VEYA_INTEGRATION.md), [INTELLIGENCE_CONTRACT.md](INTELLIGENCE_CONTRACT.md), [AI_LICENCES_AND_EVALUATION.md](AI_LICENCES_AND_EVALUATION.md).

## What is "AI" in OFTLY, and what is not
| Feature | Mechanism | Learned model? | State |
|---|---|---|---|
| Outfit generation and scoring (`engine.py`, `service.style_me`) | Deterministic rules over colour, formality, occasion, weather, taste, variety, feedback | No | Implemented, covered by the offline suite |
| Colour and style options for generation | Colour is a hard filter; style is a request-only nudge, and the response says when it had no effect | No | Implemented and tested (`tests/test_generate_options.py`) |
| Second opinion (VEYA) | Optional provider, nudge of at most ±4 | No learned model (VEYA is deterministic) | Off by default; package not bundled; no licence file yet |
| Garment recognition from photos | Detector, segmenter and optional classifier on the server | Yes (self-hosted) | Bindings written, **never run** |
| Chat assistant / LLM | None | n/a | **Not implemented** |

There is no conversational LLM, so prompt-injection, system-prompt leakage and token-cost concerns do not apply to a user-facing chat feature. They would need review before one is added.

## Safeguards in the code
* **Server-side only.** The iOS app and web frontend hold no model, provider key or vendor URL (static tests enforce it).
* **Drafts, not rows.** Recognition produces drafts; nothing enters the closet until the person confirms. Confusable categories below threshold are flagged and cannot be saved without confirmation (`classify.py`).
* **Validated output.** Provider results pass through the contract in `INTELLIGENCE_CONTRACT.md`; invalid or erroring providers produce no nudge, and a 60 s circuit breaker opens after 3 failures. The built-in score is never replaced.
* **Honest empties.** If a requested colour cannot be satisfied, the API says so instead of returning unrelated outfits.
* **Privacy.** Private wardrobe photos must not go to a free-tier hosted model. `gemini_dev.py` is development-only, needs `OFTLY_ALLOW_THIRD_PARTY_AI_DEV=1`, and is for your own non-personal test images. Never set it on a server.
* **Isolation.** Each account has its own database and photo folder; the AI paths read only the signed-in account's data.

## Not verified
Real-model runs, detection and classification accuracy (needs a labelled, consented dataset and `scripts/eval_detection.py`), segmentation quality, timeouts and retries against real model hosts, resource use on the production host, and checkpoint and training-data licences. The release gate for any accuracy claim is in AI_RECOGNITION.md (≥100 images, ≥300 garments, macro-F1 ≥ 0.80, ECE ≤ 0.15).
