# VEYA Intelligence integration

Repository studied: `mouryadusi/veya-intelligence` (cloned at `2ff9220`, v0.2.0, API 1.1). Its own 220 tests were run in the build environment: **220 passed**.

## What VEYA is
A stateless, deterministic, standard-library Python engine: `recommend(request) -> response` ranks outfits from an authorised wardrobe snapshot with explained reasons, confidence bands and data gaps; `similar()` retrieves similar garments from app-supplied embeddings; optional pixel colour suggestion (`vision/pixels.py`, needs numpy + Pillow). It has **no learned fashion model** and does not rank bags or accessories (`slots_not_yet_supported`).

## How OFTLY uses it (`backend/app/intelligence/veya_provider.py`)
* OFTLY's own engine still builds and scores every outfit (colour, formality, occasion, weather, taste, variety, feedback learning). VEYA is a bounded **second opinion** through OFTLY's existing provider boundary (`docs/INTELLIGENCE_CONTRACT.md`): off by default, failure-tolerant, never required.
* **Ranking:** OFTLY sends VEYA only ids, slots (top/bottom/one-piece/footwear) and attributes (colour, pattern, style tag, formality) plus favourite/avoided colours, mapped occasion and weather. Outfits VEYA also produced get a nudge of at most **±4** (contract maximum 8) proportional to VEYA's ranking score among the matched candidates, with VEYA's own first positive reason as the note. Outfits that differ only in bag/accessory share their core's nudge. The built-in score is never replaced; the nudge is reported separately and the look shows a "Second opinion" line.
* **Colour suggestion:** VEYA's pixel suggester analyses an uploaded/imported photo; the result is a suggestion with confidence. VEYA is conservative: a flat or off-palette image yields nothing.
* **Not used:** `similar()` and embeddings (would need numpy and stored vectors; not wired, no UI), personalization feedback events (OFTLY keeps its own learning; sending both would double-count), data gaps (OFTLY's own gap analysis is in `wardrobe_insights.py`).
* **Fallback:** package missing -> status says so, OFTLY uses its engine. `engine_error`/`invalid_request`/exceptions -> no nudges and a 60 s circuit breaker after 3 failures.

## Enable
```bash
pip install /path/to/veya-intelligence        # or: pip install "git+https://github.com/mouryadusi/veya-intelligence"
echo "OFTLY_INTELLIGENCE=veya" >> .env        # then restart; GET /api/intelligence/status reports the provider
```
(The HTTP provider via `OFTLY_INTELLIGENCE_URL` still works and takes precedence.)

## Bug found by testing against the real package
My first suggestion adapter read a `field` attribute that VEYA's `AttributeSuggestion` does not have (`attribute`); an exception was swallowed and every suggestion silently disappeared. Caught only because the test used the real VEYA package, fixed, and covered.

## Verified (executed)
`tests/test_veya_provider.py` (21 tests; 3 need the real package and are skipped without it), `tests/frontend/veya_ui.py` (Chromium with real VEYA behind the Style Me screen). On the sample wardrobe, VEYA ranked the large majority of OFTLY's candidate outfits.
**Not verified:** behaviour on a large real wardrobe, latency at scale (VEYA is called once per generate call with up to 50 results), any effect on recommendation quality for real users (no user study; the nudge is small by design), the real FastAPI route.

## Licence and deployment: BLOCKER for commercial distribution
`veya-intelligence` has **no licence file** ("No licence chosen yet"). Without one, others have no right to use or redistribute it. Because you own both repositories this is yours to decide, but it must be done before commercial release. For that reason VEYA is **not bundled** in the OFTLY ZIP. Also check any ONNX model you add later: `docs/MODELS_AND_LICENSES.md`. OFTLY itself is MIT-licensed (`LICENSE`).
