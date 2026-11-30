"""Personal colour-pairing learning: learned only from the person's own wears/likes/rejections, needs enough evidence, is per account,
switchable and forgettable. Real per-account SQLite and real engine/service/route functions (no HTTP)."""
import sys
import uuid
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
import handler_harness  # noqa: E402
handler_harness.install()
from app import config, db, engine, service  # noqa: E402
from app import main as M  # noqa: E402
from app.models import ItemIn  # noqa: E402


@pytest.fixture
def acct(tmp_path, monkeypatch):
    monkeypatch.setenv("OFTLY_DATA", str(tmp_path)); db._ready.clear()
    tok = config.set_user(uuid.uuid4().hex)
    yield
    config._uid.reset(tok)


def add(cat, name, colour):
    return M.create_item(ItemIn(name=name, category=cat, primary_color=colour))["id"]


def wardrobe():
    return dict(shirt=add("shirts", "Blue shirt", "blue"), pants=add("pants", "Grey pants", "grey"), shoes=add("shoes", "Black shoes", "black"),
                red=add("shirts", "Red shirt", "red"), shoes2=add("shoes", "White shoes", "white"))


def fb(ids, action, n=1):
    with db.conn() as c:
        for _ in range(n):
            c.execute("INSERT INTO feedback(signature,action) VALUES(?,?)", (engine.signature(ids), action))


def score(w, key="shirt"):
    with db.connect() as c:
        ctx = service.build_ctx(c, None); items = [i for i in service.load_items(c) if i["id"] in (w[key], w["pants"], w["shoes"])]
    return engine.score_outfit(items, ctx)


def mem():
    return {p["pair"]: p for p in M.style_memory()["colour_pairs"]}


def test_nothing_is_assumed_without_behaviour(acct):
    w = wardrobe()
    assert M.style_memory()["colour_pairs"] == [] and "colour_pairs" not in score(w)["adjustments"]


def test_thin_evidence_is_shown_but_does_not_move_scores(acct):
    w = wardrobe(); fb([w["shirt"], w["pants"], w["shoes"]], "wear", 2)
    p = mem()["blue+grey"]
    assert p["observations"] == 2 and p["enough_evidence"] is False and p["influencing"] is False
    assert "colour_pairs" not in score(w)["adjustments"]


def test_repeated_wears_raise_that_pairing_for_this_person(acct):
    w = wardrobe(); base = score(w)["score"]; fb([w["shirt"], w["pants"], w["shoes"]], "wear", 4)
    p = mem()["blue+grey"]
    assert p["lean"] == "often chosen" and p["influencing"] is True and p["enough_evidence"] is True
    s = score(w); assert s["adjustments"]["colour_pairs"] > 0 and s["score"] > base
    assert score(w, "red")["adjustments"].get("colour_pairs", 0) <= s["adjustments"]["colour_pairs"]      # unlearned red pairs don't get the boost


def test_two_people_can_have_opposite_tastes(acct):
    w = wardrobe(); fb([w["shirt"], w["pants"], w["shoes"]], "wear", 4); a = score(w)["adjustments"]["colour_pairs"]
    tok = config.set_user(uuid.uuid4().hex)
    try:
        w2 = wardrobe(); fb([w2["shirt"], w2["pants"], w2["shoes"]], "reject", 4); b = score(w2)["adjustments"]["colour_pairs"]
        assert mem()["blue+grey"]["lean"] == "often rejected"
    finally:
        config._uid.reset(tok)
    assert a > 0 > b


def test_adjustment_is_bounded(acct):
    w = wardrobe(); fb([w["shirt"], w["pants"], w["shoes"]], "wear", 200)
    assert abs(score(w)["adjustments"]["colour_pairs"]) <= engine.PAIR_MAX_ADJ


def test_switching_learning_off_stops_influence_but_keeps_the_record(acct):
    w = wardrobe(); fb([w["shirt"], w["pants"], w["shoes"]], "wear", 4)
    M.put_prefs({"learn_colour_pairs": False})
    assert "colour_pairs" not in score(w)["adjustments"] and M.style_memory()["colour_learning"] is False and mem()["blue+grey"]["influencing"] is False
    M.put_prefs({"learn_colour_pairs": True}); assert "colour_pairs" in score(w)["adjustments"]


def test_forgetting_one_pairing_only_removes_that_pairing(acct):
    w = wardrobe(); fb([w["shirt"], w["pants"], w["shoes"]], "wear", 4); before = score(w)["adjustments"]["colour_pairs"]
    M.put_prefs({"ignored_colour_pairs": ["blue+grey"]})
    assert mem()["blue+grey"]["forgotten"] is True and mem()["blue+grey"]["influencing"] is False and mem()["black+blue"]["influencing"] is True
    M.put_prefs({"ignored_colour_pairs": ["blue+grey", "black+blue", "black+grey"]}); assert "colour_pairs" not in score(w)["adjustments"]
    assert M.style_memory()["liked"]                                                            # item-level learning untouched


def test_clearing_style_memory_resets_pairings(acct):
    w = wardrobe(); fb([w["shirt"], w["pants"], w["shoes"]], "wear", 4); M.style_memory_reset()
    assert M.style_memory()["colour_pairs"] == [] and "colour_pairs" not in score(w)["adjustments"]


def test_accessories_and_uncoloured_items_do_not_create_pairs(acct):
    s = add("shirts", "Shirt", "blue"); b = add("bags", "Bag", "red"); n = M.create_item(ItemIn(name="Plain", category="pants"))["id"]
    fb([s, b, n], "wear", 5)
    assert M.style_memory()["colour_pairs"] == []


def test_bad_preference_values_rejected(acct):
    for body in ({"learn_colour_pairs": "yes"}, {"ignored_colour_pairs": [1]}, {"ignored_colour_pairs": ["x" * 50]}):
        with pytest.raises(handler_harness.HTTPException):
            M.put_prefs(body)
