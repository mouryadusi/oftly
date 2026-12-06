"""Category decisions: a shirt must not silently become shorts; uncertain drafts need a person's confirmation."""
from PIL import Image

from app import classify, recog_eval


def cand(cat, conf, box, **kw):
    return {"category": cat, "confidence": conf, "box_frac": box, "rgba": Image.new("RGBA", (8, 8)), "uncertain": [], "rejected": "", **kw}


def setup_function(_):
    classify.set_classifier(None)


def test_confident_plausible_garments_pass_silently():
    out = classify.refine([cand("shirts", 0.9, [.3, .1, .7, .45]), cand("pants", 0.88, [.3, .45, .7, .9]), cand("sneakers", 0.8, [.3, .9, .7, .99])])
    assert [c["needs_confirmation"] for c in out] == [False, False, False]


def test_shorts_above_a_top_is_flagged_with_top_alternatives():
    out = classify.refine([cand("jeans_shorts", 0.9, [.3, .05, .7, .3]), cand("tshirts", 0.9, [.3, .45, .7, .8])])
    c = out[0]
    assert c["needs_confirmation"] and "above a top" in c["confirm_reason"]
    assert {a["category"] for a in c["alternatives"]} & {"shirts", "tshirts", "tops_blouses"}


def test_low_confidence_in_confusable_category_needs_confirmation():
    c = classify.refine([cand("jeans_shorts", 0.55, [.3, .5, .7, .9])])[0]
    assert c["needs_confirmation"] and c["alternatives"]


def test_classifier_disagreement_changes_category_only_when_clear_and_asks_to_confirm():
    classify.set_classifier(lambda img: {"shirts": 0.82, "jeans_shorts": 0.1, "tshirts": 0.08})
    c = classify.refine([cand("jeans_shorts", 0.7, [.3, .3, .7, .6])])[0]
    assert c["category"] == "shirts" and c["category_proposed"] == "jeans_shorts" and c["needs_confirmation"]
    assert any(a["category"] == "tshirts" for a in c["alternatives"])


def test_classifier_unclear_keeps_detector_category_but_asks():
    classify.set_classifier(lambda img: {"shirts": 0.4, "jeans_shorts": 0.35, "pants": 0.25})
    c = classify.refine([cand("jeans_shorts", 0.7, [.3, .3, .7, .6])])[0]
    assert c["category"] == "jeans_shorts" and c["needs_confirmation"]


def test_classifier_failure_is_not_silent():
    def boom(img): raise RuntimeError("x")
    classify.set_classifier(boom)
    c = classify.refine([cand("shirts", 0.9, [.3, .3, .7, .6])])[0]
    assert c["needs_confirmation"]


def test_rejected_candidates_untouched_and_unknown_categories_survive():
    r = {"category": "shirts", "rejected": "too small"}
    out = classify.refine([r, cand("my_custom", 0.9, [.2, .2, .6, .6])])
    assert "needs_confirmation" not in r and out[1]["category"] == "my_custom"


def test_unconfirmed_uncertain_draft_cannot_be_saved(tmp_path, monkeypatch):
    import json
    from app import config, outfit_extract as ox
    monkeypatch.setattr(ox, "_sidecar", lambda t: tmp_path / f"{t}.json")
    (tmp_path / "t1.json").write_text(json.dumps({"png": "x.png", "category": "jeans_shorts", "needs_confirmation": True, "confirm_reason": "Low confidence."}))
    monkeypatch.setattr(ox.db, "conn", lambda: _FakeConn())
    r = ox.confirm_staged([{"token": "t1"}])[0]
    assert r["status"] == "failed" and r["needs_confirmation"]


class _FakeConn:
    def __enter__(self): return self
    def __exit__(self, *a): return False
    def execute(self, *a, **k): return [{"id": "jeans_shorts"}, {"id": "shirts"}]


def test_confusion_matrix_names_the_shirt_to_shorts_error():
    pairs = [("shirts", "shirts")] * 8 + [("shirts", "jeans_shorts")] * 2 + [("jeans_shorts", "jeans_shorts")] * 9 + [("jeans_shorts", None)]
    r = recog_eval.confusion(pairs)
    assert r["matrix"]["shirts"]["jeans_shorts"] == 2 and r["matrix"]["jeans_shorts"]["(missed)"] == 1
    assert r["top_confusions"][0] == {"true": "shirts", "predicted": "jeans_shorts", "count": 2}
    assert r["per_category"]["shirts"]["accuracy"] == 0.8 and r["accuracy"] == 0.85
