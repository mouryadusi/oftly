"""VEYA Intelligence as an OFTLY provider (in-process). Optional: OFTLY runs on its own engine when VEYA is absent, slow or wrong.

Enable: `pip install <path or git URL of veya-intelligence>` into OFTLY's environment, then set OFTLY_INTELLIGENCE=veya.
(VEYA is not bundled: it has no licence file yet, see docs/VEYA_INTEGRATION.md.)

What it does, and does not:
* OFTLY's deterministic engine still builds and scores every outfit. For each candidate set of outfits, VEYA is asked to rank the same
  garments (it sees only ids, slots and attributes: no names, notes, brands, prices or photos). Where VEYA ranked the same outfit,
  the relative difference becomes a small score nudge, bounded to +/- NUDGE (the contract allows 8; this adapter uses 4), with VEYA's own
  first reason as the note. Outfits VEYA did not produce get no nudge. Nothing is ever written to a garment.
* suggest_attributes: VEYA's pixel colour suggester (no ML model). Returned as suggestions with confidence; the user decides.
* Any failure (VEYA missing, invalid request, engine_error, exception, timeout of the breaker) returns no adjustments.
"""
import time
from typing import Callable, Optional

from .base import CONTRACT, Adjustment, OutfitView, RankContext, Suggestion

NUDGE = 4.0
MAX_RESULTS = 50
FAIL_LIMIT, COOLDOWN = 3, 60.0
SLOT = {"top": "top", "bottom": "bottom", "dress": "one_piece", "shoes": "footwear"}   # VEYA 0.2 does not rank bags/accessories (slots_not_yet_supported)
OCCASION = {"casual": "casual", "college": "casual", "work": "work", "party": "party", "date": "date", "formal": "formal", "wedding": "formal"}


def build_request(outfits: list[OutfitView], ctx: RankContext) -> dict:
    garments = {}
    for o in outfits:
        for p in o.pieces:
            if p.id in garments or p.slot not in SLOT:
                continue
            a = {"formality": {"value": p.formality, "provenance": "user_confirmed"}}
            if p.colour:
                a["primary_color"] = {"value": p.colour, "provenance": "user_confirmed"}
            if p.pattern:
                a["pattern"] = {"value": p.pattern, "provenance": "user_confirmed"}
            if p.style:
                a["style_tags"] = {"value": [p.style], "provenance": "user_confirmed"}
            garments[p.id] = {"id": str(p.id), "slot": SLOT[p.slot], "attributes": a}
    req = {"api_version": "1.1", "wardrobe": {"garments": list(garments.values())}, "max_results": MAX_RESULTS,
           "preferences": {"preferred_colors": ctx.favorite_colors[:20], "disliked_colors": ctx.disliked_colors[:20]}, "context": {}}
    if ctx.occasion in OCCASION:
        req["context"]["occasion"] = OCCASION[ctx.occasion]
    w = {}
    if ctx.temp_c is not None:
        w["temperature_c"] = ctx.temp_c
    if ctx.rain_chance is not None:
        w["precipitation_probability"] = max(0.0, min(1.0, ctx.rain_chance / 100.0))
    if w:
        req["context"]["weather"] = w
    return req


def nudges(outfits: list[OutfitView], response: dict) -> list[Adjustment]:
    """VEYA response -> bounded nudges for the outfits VEYA also produced. Pure function (tested without VEYA installed)."""
    if not isinstance(response, dict) or response.get("status") != "ok":
        return []
    by_set = {}
    for o in outfits:                                              # outfits that differ only in bag/accessory share one VEYA core and one nudge
        by_set.setdefault(frozenset(str(p.id) for p in o.pieces if p.slot in SLOT), []).append(o)
    matched = []
    for vo in response.get("outfits", []) if isinstance(response.get("outfits"), list) else []:
        try:
            ids = frozenset(str(g["garment_id"]) for g in vo["garments"])
            score = float(vo["scores"]["ranking_score"])
        except (KeyError, TypeError, ValueError):
            continue
        if ids in by_set and ids not in {m[0] for m in matched} and score == score:   # score == score drops NaN
            reasons = vo.get("reasons") if isinstance(vo.get("reasons"), list) else []
            text = next((str(r.get("text")) for r in reasons if isinstance(r, dict) and r.get("polarity", "positive") == "positive" and r.get("text")), "")
            matched.append((ids, score, text))
    if len(matched) < 2:
        return []                                                  # a nudge is a relative statement: it needs something to compare with
    lo, hi = min(m[1] for m in matched), max(m[1] for m in matched)
    if hi - lo < 1e-9:
        return []
    out = []
    for ids, score, text in matched:
        delta = round(NUDGE * (2 * (score - lo) / (hi - lo) - 1), 1)
        for o in by_set[ids]:
            out.append(Adjustment(id=o.id, delta=delta, note=("VEYA: " + text)[:200] if text else "VEYA ranked this relative to your other options"))
    return out


class VeyaProvider:
    name = "veya"

    def __init__(self, recommend: Callable[[dict], dict], version: str = "", suggester=None):
        self._recommend, self._version, self._suggester = recommend, version, suggester
        self._fails, self._until = 0, 0.0

    def _open(self):
        return time.time() < self._until

    def _fail(self):
        self._fails += 1
        if self._fails >= FAIL_LIMIT:
            self._until, self._fails = time.time() + COOLDOWN, 0

    def status(self):
        caps = ["rank_outfits"] + (["suggest_attributes"] if self._suggester else [])
        return {"provider": self.name, "enabled": True, "reachable": True, "mode": "in-process", "engine_version": self._version, "contract": CONTRACT,
                "capabilities": caps, "breaker_open": self._open()}

    def rank_outfits(self, outfits: list[OutfitView], ctx: RankContext) -> list[Adjustment]:
        if not outfits or self._open():
            return []
        try:
            resp = self._recommend(build_request(outfits, ctx))
            res = nudges(outfits, resp)
            if isinstance(resp, dict) and resp.get("status") in ("engine_error", "invalid_request"):
                self._fail()
            else:
                self._fails = 0
            return res
        except Exception:
            self._fail()
            return []

    def suggest_attributes(self, image_bytes: bytes, content_type: str) -> list[Suggestion]:
        if not self._suggester or content_type not in ("image/jpeg", "image/png", "image/webp") or len(image_bytes) > 8_000_000:
            return []
        try:
            out = []
            for s in self._suggester.suggest(image_bytes, "item")[:5]:
                out.append(Suggestion(field=str(s.attribute), value=str(s.value)[:80], confidence=max(0.0, min(1.0, float(s.confidence)))))
            return out
        except Exception:
            return []


def load() -> Optional[VeyaProvider]:
    """VeyaProvider if the veya_intelligence package is importable, else None."""
    try:
        import veya_intelligence as v
    except Exception:
        return None
    sug = None
    try:
        from veya_intelligence.vision.pixels import ColorSuggester
        sug = ColorSuggester()
    except Exception:
        pass
    return VeyaProvider(v.recommend, getattr(v, "__version__", ""), sug)
