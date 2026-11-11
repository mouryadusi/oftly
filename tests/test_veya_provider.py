"""VEYA Intelligence as an OFTLY provider. Pure-function tests run anywhere; tests marked `real_veya` run VEYA itself and are skipped
(not passed) when the veya_intelligence package is not importable (set PYTHONPATH to a checkout of the veya-intelligence repo)."""
import math
import uuid

import pytest

from app import config, db, engine, intelligence, service
from app.intelligence import veya_provider as vp
from app.intelligence.base import MAX_DELTA, OutfitView, PieceView, RankContext
from app.models import ItemIn

try:
    import veya_intelligence
    HAVE = True
except Exception:
    HAVE = False
real_veya = pytest.mark.skipif(not HAVE, reason="veya_intelligence is not installed in this environment")


def piece(i, slot, colour="navy", **kw):
    return PieceView(id=i, slot=slot, category={"top": "shirts", "bottom": "pants", "shoes": "shoes", "bag": "bags", "dress": "dresses", "accessory": "watches"}[slot], colour=colour, **kw)


def outfit(oid, *ps, score=70.0):
    return OutfitView(id=oid, base_score=score, pieces=list(ps))


def vresp(*rows, status="ok"):
    return {"status": status, "outfits": [{"garments": [{"garment_id": str(g)} for g in ids], "scores": {"ranking_score": sc}, "reasons": [{"polarity": "positive", "text": txt}]} for ids, sc, txt in rows]}


O1 = outfit("a", piece(1, "top"), piece(2, "bottom"), piece(3, "shoes"))
O2 = outfit("b", piece(1, "top"), piece(4, "bottom"), piece(3, "shoes"))
O3 = outfit("c", piece(1, "top"), piece(2, "bottom"), piece(3, "shoes"), piece(9, "bag"), piece(10, "accessory"))     # same core as a


def test_request_has_only_attributes_never_names_notes_brands_or_prices():
    o = outfit("a", PieceView(id=1, slot="top", category="shirts", colour="navy", pattern="striped", style="classic", formality=4), piece(2, "bottom"), piece(3, "shoes"), piece(9, "bag"))
    req = vp.build_request([o], RankContext(occasion="college", temp_c=12, rain_chance=60, favorite_colors=["navy"], disliked_colors=["red"]))
    blob = str(req).lower()
    for banned in ("name", "notes", "brand", "price", "image", "photo", "url"):
        assert f"'{banned}'" not in blob
    assert {g["slot"] for g in req["wardrobe"]["garments"]} == {"top", "bottom", "footwear"}        # bag is not sent: VEYA 0.2 cannot rank it
    assert req["context"] == {"occasion": "casual", "weather": {"temperature_c": 12, "precipitation_probability": 0.6}}
    assert req["preferences"] == {"preferred_colors": ["navy"], "disliked_colors": ["red"]} and req["max_results"] == vp.MAX_RESULTS


def test_unmapped_occasion_is_omitted_not_guessed():
    assert "occasion" not in vp.build_request([O1], RankContext(occasion="travel"))["context"]


def test_nudges_are_bounded_relative_and_share_a_core():
    r = vresp(([1, 2, 3], 0.90, "Colours work together."), ([1, 4, 3], 0.50, "Fine."))
    adj = {a.id: a for a in vp.nudges([O1, O2, O3], r)}
    assert adj["a"].delta == vp.NUDGE and adj["b"].delta == -vp.NUDGE and adj["c"].delta == adj["a"].delta     # bag/accessory variant shares its core's nudge
    assert all(abs(a.delta) <= vp.NUDGE <= MAX_DELTA for a in adj.values()) and adj["a"].note.startswith("VEYA: Colours")


@pytest.mark.parametrize("resp", [None, [], {}, {"status": "invalid_request"}, {"status": "engine_error"}, {"status": "ok", "outfits": "x"}, {"status": "ok", "outfits": [{}]},
                                  vresp(([1, 2, 3], 0.9, "x")),                                          # only one match: nothing to compare with
                                  vresp(([1, 2, 3], 0.7, "x"), ([1, 4, 3], 0.7, "y")),                  # tie: no information
                                  vresp(([1, 2, 3], math.nan, "x"), ([1, 4, 3], 0.5, "y")),
                                  vresp(([77, 78, 79], 0.9, "x"), ([80, 81, 82], 0.5, "y"))])           # ids OFTLY never sent are ignored
def test_malformed_or_uninformative_responses_give_no_nudges(resp):
    assert vp.nudges([O1, O2], resp) == []


def test_note_is_capped_and_missing_reason_has_a_plain_note():
    long = "x" * 900
    a = vp.nudges([O1, O2], vresp(([1, 2, 3], 0.9, long), ([1, 4, 3], 0.1, "")))
    assert all(len(x.note) <= 200 for x in a) and {x.note for x in a if x.id == "b"} == {"VEYA ranked this relative to your other options"}


def test_provider_survives_failures_and_opens_its_breaker():
    calls = []
    def boom(req): calls.append(1); raise RuntimeError("down")
    p = vp.VeyaProvider(boom)
    for _ in range(5):
        assert p.rank_outfits([O1, O2], RankContext()) == []
    assert len(calls) == vp.FAIL_LIMIT and p.status()["breaker_open"] is True
    q = vp.VeyaProvider(lambda r: {"status": "engine_error"})
    for _ in range(vp.FAIL_LIMIT):
        q.rank_outfits([O1, O2], RankContext())
    assert q.status()["breaker_open"] is True


def test_suggest_attributes_bounds_and_failures():
    class S:
        def suggest(self, b, gid):
            from types import SimpleNamespace as N
            return [N(attribute="primary_color", value="navy", confidence=1.7)]
    p = vp.VeyaProvider(lambda r: {}, "x", S())
    assert [(s.field, s.value, s.confidence) for s in p.suggest_attributes(b"img", "image/jpeg")] == [("primary_color", "navy", 1.0)]
    assert p.suggest_attributes(b"img", "text/html") == [] and p.suggest_attributes(b"x" * 9_000_000, "image/png") == []
    class Bad:
        def suggest(self, b, gid): raise ValueError("bad image")
    assert vp.VeyaProvider(lambda r: {}, "x", Bad()).suggest_attributes(b"img", "image/jpeg") == []


def test_not_installed_falls_back_to_the_builtin_engine(monkeypatch):
    monkeypatch.setenv("OFTLY_INTELLIGENCE", "veya")
    monkeypatch.delenv("OFTLY_INTELLIGENCE_URL", raising=False)
    monkeypatch.setattr(vp, "load", lambda: None)
    intelligence.reset()
    s = intelligence.get_provider().status()
    assert s["enabled"] is False and "not installed" in s["detail"]
    intelligence.reset()


# ---------- with the real VEYA ----------
@pytest.fixture
def account(tmp_path, monkeypatch):
    monkeypatch.setenv("OFTLY_DATA", str(tmp_path))
    monkeypatch.delenv("OFTLY_INTELLIGENCE_URL", raising=False)
    db._ready.clear()
    intelligence.reset()
    tok = config.set_user(uuid.uuid4().hex)
    c = db.connect()
    rows = [("White shirt", "shirts", "white", 4), ("Black tee", "tshirts", "black", 2), ("Red top", "tops_blouses", "red", 3), ("Navy chinos", "pants", "navy", 3),
            ("Beige trousers", "pants", "beige", 3), ("Denim jeans", "jeans_shorts", "denim", 2), ("Brown loafers", "shoes", "brown", 4), ("Black boots", "shoes", "black", 3),
            ("White sneakers", "shoes", "white", 2), ("Tan tote", "bags", "tan", 3), ("Silver watch", "watches", "silver", 3)]
    for n, cat, col, f in rows:
        service.insert_item(c, ItemIn(name=n, category=cat, primary_color=col, formality=f))
    yield c
    c.close()
    intelligence.reset()
    config._uid.reset(tok)


@real_veya
def test_real_veya_accepts_oftly_requests_and_nudges_real_outfits(account, monkeypatch):
    monkeypatch.delenv("OFTLY_INTELLIGENCE", raising=False)
    intelligence.reset()
    base = service.style_me(account, occasion="work", count=40, seed=1)["outfits"]
    monkeypatch.setenv("OFTLY_INTELLIGENCE", "veya")
    intelligence.reset()
    assert intelligence.get_provider().name == "veya"
    withv = service.style_me(account, occasion="work", count=40, seed=1)["outfits"]
    assert base and withv and not any("intelligence" in o["adjustments"] for o in base)
    nudged = [o for o in withv if "intelligence" in o["adjustments"]]
    assert len(nudged) >= len(withv) // 2, "VEYA should have ranked most of OFTLY's candidate outfits"
    assert all(abs(o["adjustments"]["intelligence"]) <= vp.NUDGE and o["intelligence_note"].startswith("VEYA") for o in nudged)
    before = {o["signature"]: o["score"] for o in base}
    for o in withv:
        if o["signature"] in before:
            assert abs(o["score"] - before[o["signature"]]) <= vp.NUDGE + 0.11          # the built-in score is only ever nudged, never replaced
    assert all(set(o["item_ids"]) == set(next(b for b in base if b["signature"] == o["signature"])["item_ids"]) for o in withv if o["signature"] in before)


@real_veya
def test_real_veya_without_footwear_or_with_one_garment_never_breaks_style_me(account, monkeypatch):
    monkeypatch.setenv("OFTLY_INTELLIGENCE", "veya")
    intelligence.reset()
    account.execute("UPDATE items SET status='laundry' WHERE category='shoes'")
    r = service.style_me(account, occasion="work")
    assert r["diagnosis"]["code"] == "missing_pieces" and "shoes" in str(r["diagnosis"]["missing"]).lower()
    assert r["outfits"] and not r["outfits"][0]["complete"]            # 3.0: partial outfits instead of nothing


@real_veya
def test_real_veya_colour_suggestion_from_a_photo():
    """VEYA is deliberately conservative: a colour far from its named table gets no suggestion at all. A table colour on a plain
    background (like a product photo) is recognised; a blank image yields nothing."""
    import colorsys
    import io

    from PIL import Image
    from veya_intelligence.colors import _TABLE
    c = _TABLE["navy"]
    rgb = tuple(int(round(x * 255)) for x in colorsys.hls_to_rgb(c.hue / 360.0, c.lightness, c.saturation))
    im = Image.new("RGB", (200, 200), (255, 255, 255))
    im.paste(Image.new("RGB", (100, 110), rgb), (50, 45))
    b = io.BytesIO(); im.save(b, "PNG")
    p = vp.load()
    sug = p.suggest_attributes(b.getvalue(), "image/png")
    assert sug and sug[0].field == "primary_color" and sug[0].value == "navy" and 0.35 <= sug[0].confidence <= 1, sug
    blank = io.BytesIO(); Image.new("RGB", (200, 200), (255, 255, 255)).save(blank, "PNG")
    assert p.suggest_attributes(blank.getvalue(), "image/png") == []
