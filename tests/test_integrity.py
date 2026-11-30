"""Outfit completeness, availability, rejection and API-parameter integrity. Real per-account SQLite, real engine/service/route functions (no HTTP: see handler_harness)."""
import sys
import uuid
from datetime import date, timedelta
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
import handler_harness  # noqa: E402
handler_harness.install()
from handler_harness import HTTPException  # noqa: E402
from app import config, db, engine, service  # noqa: E402
from app import main as M  # noqa: E402
from app.models import FeedbackIn, ItemIn, OutfitIn, WearIn, CalendarIn  # noqa: E402


@pytest.fixture
def acct(tmp_path, monkeypatch):
    monkeypatch.setenv("OFTLY_DATA", str(tmp_path)); db._ready.clear()
    tok = config.set_user(uuid.uuid4().hex)
    yield
    config._uid.reset(tok)


def add(cat, name, colour="black", **kw):
    return M.create_item(ItemIn(name=name, category=cat, primary_color=colour, **kw))["id"]


def style(**kw):
    with db.connect() as c:
        return service.style_me(c, **kw)


def reject(sig):
    with db.conn() as c:
        c.execute("INSERT INTO feedback(signature,action) VALUES(?, 'reject')", (sig,))


# ---------- 1/2: one definition of "complete"
def p(slot): return {"slot": slot}

@pytest.mark.parametrize("slots,complete,missing", [
    (["top", "bottom", "shoes"], True, []), (["dress", "shoes"], True, []), (["dress", "shoes", "bag"], True, []),
    (["top", "bottom"], False, ["shoes"]), (["top", "shoes"], False, ["bottom"]), (["bottom", "shoes"], False, ["top"]),
    (["dress"], False, ["shoes"]), (["top"], False, ["shoes", "bottom"]), (["bag", "accessory"], False, ["shoes", "top", "bottom"]),
    (["top", "dress"], False, ["shoes"])])
def test_completeness_definition(slots, complete, missing):
    assert engine.completeness([p(s) for s in slots]) == (complete, missing)


def test_every_outfit_carries_the_same_completeness_flag(acct):
    a, b, s = add("shirts", "Shirt"), add("pants", "Pants"), add("shoes", "Shoes")
    full = style()["outfits"][0]
    assert full["complete"] is True and full["missing"] == []
    oid = M.create_outfit(OutfitIn(item_ids=[a, b]))                       # a saved two-piece outfit without shoes
    saved = M.read_outfit(oid["id"] if isinstance(oid, dict) else oid)
    assert saved["complete"] is False and saved["missing"] == ["shoes"]
    assert M.evaluate(M.OutfitCtx(item_ids=[a, b, s]))["complete"] is True
    assert M.evaluate(M.OutfitCtx(item_ids=[a, s]))["missing"] == ["bottom"]


def test_one_garment_never_generates_an_outfit_and_the_message_names_the_gaps(acct):
    add("shirts", "Shirt")
    r = style()
    assert r["outfits"] == [] and r["diagnosis"]["missing"] == ["shoes", "a bottom (or a dress)"] and "shoes" in r["message"]


def test_no_shoes_is_labelled_incomplete_not_complete(acct):
    add("shirts", "Shirt"); add("pants", "Pants")
    r = style(count=3)
    assert r["outfits"] and all(o["complete"] is False and o["missing"] == ["shoes"] for o in r["outfits"]) and r["diagnosis"]["code"] == "missing_pieces"


# ---------- 3: laundry / retired
def test_laundry_and_retired_never_reach_any_response(acct):
    a, b, s = add("shirts", "Shirt"), add("pants", "Pants"), add("shoes", "Shoes")
    s2, b2 = add("shoes", "Spare shoes"), add("pants", "Old pants")
    M.update_item(s2, {"status": "laundry"}); M.update_item(b2, {"status": "retired"})
    for count in (1, 3, 8):
        for o in style(count=count)["outfits"]:
            assert {s2, b2}.isdisjoint(o["item_ids"])
    with db.connect() as c:
        for l in service.looks(c, "work", 6)["looks"]:
            assert {s2, b2}.isdisjoint(l["item_ids"])


def test_everything_unavailable_says_so_in_every_endpoint(acct):
    for n, cat in (("Shirt", "shirts"), ("Pants", "pants"), ("Shoes", "shoes")):
        M.update_item(add(cat, n), {"status": "laundry"})
    r = style()
    assert r["outfits"] == [] and r["diagnosis"]["code"] == "none_available" and "nothing available to style" in r["message"]
    with db.connect() as c:
        l = service.looks(c, None, 6)
    assert l["looks"] == [] and l["diagnosis"]["code"] == "none_available"


def test_cannot_record_wearing_laundry_pieces(acct):
    a, b = add("shirts", "Shirt"), add("pants", "Pants")
    oid = M.create_outfit(OutfitIn(item_ids=[a, b]))["id"]
    M.update_item(b, {"status": "laundry"})
    with pytest.raises(HTTPException) as e:
        M.wear(oid, WearIn())
    assert e.value.status_code == 422
    with pytest.raises(HTTPException):
        M.plan(CalendarIn(date=date.today(), outfit_id=oid, worn=True))
    M.plan(CalendarIn(date=date.today() + timedelta(days=3), outfit_id=oid, worn=False))           # planning ahead is allowed: it may be clean by then


# ---------- 4: rejected combinations
def test_rejected_combination_stays_rejected_when_a_different_bag_is_added(acct):
    add("shirts", "Shirt"); add("pants", "Pants"); add("shoes", "Shoes")
    bag_a, bag_b = add("bags", "Tote"), add("bags", "Clutch", "red")
    first = style(count=1, seed=1)["outfits"][0]
    reject(first["signature"])
    for seed in range(8):
        r = style(count=3, seed=seed)
        assert r["outfits"] == [] and r["diagnosis"]["code"] == "all_seen" and "rejected" in r["message"].lower()


def test_rejected_combinations_cannot_crowd_out_fresh_ones(acct):
    for i in range(5): add("shirts", f"Shirt {i}", "white")
    for i in range(5): add("pants", f"Pants {i}", "navy")
    add("shoes", "Shoes A"); add("shoes", "Shoes B", "white")                       # 5 x 5 x 2 = 50 cores, far more than the 18 candidates kept per request
    seen = set()
    for _ in range(40):
        r = style(count=3, seed=len(seen))
        if not r["outfits"]:
            break
        for o in r["outfits"]:
            core = engine.core_signature(o["item_ids"], {i["id"]: i["slot"] for i in o["items"]})
            assert core not in seen and not o["repeat"], "a rejected combination came back"
            seen.add(core); reject(o["signature"])
    assert len(seen) == 50 and style()["diagnosis"]["code"] == "all_seen"            # every one of the 50 was offered exactly once, then the app says so


def test_exclude_only_repeats_with_a_flag_and_rejection_never_repeats(acct):
    add("shirts", "Shirt"); add("pants", "Pants"); add("shoes", "Shoes")
    sig = style()["outfits"][0]["signature"]
    r = style(exclude={sig})
    assert r["outfits"] and r["outfits"][0]["repeat"] is True and "seen all of these" in r["message"]


def test_feedback_validation(acct):
    a = add("shirts", "Shirt"); b = add("pants", "Pants")
    with pytest.raises(HTTPException) as e:
        M.feedback(FeedbackIn(item_ids=[a, 9999], action="reject"))
    assert e.value.status_code == 422
    with pytest.raises(HTTPException):
        M.feedback(FeedbackIn(item_ids=[a, a], action="like"))
    M.feedback(FeedbackIn(item_ids=[a, b], action="like"))


def test_marking_worn_by_patch_learns_like_the_wear_endpoint_and_needs_a_real_boolean(acct):
    a, b = add("shirts", "Shirt"), add("pants", "Pants")
    oid = M.create_outfit(OutfitIn(item_ids=[a, b]))["id"]
    cid = M.plan(CalendarIn(date=date.today(), outfit_id=oid, worn=False))["id"]
    with pytest.raises(HTTPException):
        M.update_calendar(cid, {"worn": "false"})                                  # the string "false" used to count as true
    with pytest.raises(HTTPException):
        M.update_calendar(cid, {"bogus": 1})
    M.update_calendar(cid, {"worn": True})
    with db.connect() as c:
        assert c.execute("SELECT COUNT(*) FROM feedback WHERE action='wear'").fetchone()[0] == 1
    M.update_calendar(cid, {"worn": True})                                          # no double count
    with db.connect() as c:
        assert c.execute("SELECT COUNT(*) FROM feedback WHERE action='wear'").fetchone()[0] == 1


# ---------- 6: wardrobe API filtering
def lst(**kw):
    return M.list_items(**{**dict(q="", category="", color="", brand="", style="", occasion="", season="", favorite=None, status="", sort="recent",
                                   unworn_days=0, palette="", min_formality=0, page=1, page_size=24), **kw})


def test_filters_and_pagination(acct):
    ids = {n: add(c, n, col, formality=f) for n, c, col, f in [("Black tee", "tshirts", "black", 2), ("Red dress", "dresses", "red", 4), ("Navy pants", "pants", "navy", 3), ("Gold bag", "bags", "gold", 5)]}
    assert lst(palette="neutral")["total"] == 2 and lst(palette="colour")["total"] == 2                          # black+navy vs red+gold
    assert {i["name"] for i in lst(palette="colour")["items"]} == {"Red dress", "Gold bag"}
    assert lst(min_formality=4)["total"] == 2 and lst(min_formality=5)["total"] == 1 and lst(min_formality=1)["total"] == 4
    r = lst(page_size=3); r2 = lst(page_size=3, page=2); r3 = lst(page_size=3, page=3)
    assert (r["total"], r["pages"], len(r["items"]), len(r2["items"]), r3["items"]) == (4, 2, 3, 1, [])
    assert {i["id"] for i in r["items"]} | {i["id"] for i in r2["items"]} == set(ids.values())
    assert lst(page_size=100)["pages"] == 1 and lst()["pages"] == 1


def test_unworn_days_counts_never_worn_and_respects_the_window(acct):
    a, b, c3 = add("shirts", "Shirt"), add("pants", "Pants"), add("shoes", "Shoes")
    oid = M.create_outfit(OutfitIn(item_ids=[a, b]))["id"]
    M.wear(oid, WearIn(date=date.today() - timedelta(days=10)))
    names = lambda d: {i["name"] for i in lst(unworn_days=d)["items"]}
    assert names(30) == {"Shoes"}                       # worn 10 days ago -> inside 30 days; shoes never worn
    assert names(5) == {"Shirt", "Pants", "Shoes"}      # outside a 5 day window
    assert names(10) == {"Shoes"}                       # worn exactly 10 days ago still counts as worn within a 10 day window
    assert lst(unworn_days=0)["total"] == 3


def test_invalid_status_and_sort_are_rejected_not_ignored(acct):
    add("shirts", "Shirt")
    for kw in ({"status": "dirty"}, {"sort": "random"}):
        with pytest.raises(HTTPException) as e:
            lst(**kw)
        assert e.value.status_code == 422
    assert lst(status="laundry")["total"] == 0 and lst(status="available")["total"] == 1


def test_search_text_is_literal_not_a_wildcard(acct):
    add("shirts", "100% cotton shirt"); add("pants", "Wool pants"); add("shoes", "A_B loafers")
    assert {i["name"] for i in lst(q="%")["items"]} == {"100% cotton shirt"}
    assert {i["name"] for i in lst(q="_")["items"]} == {"A_B loafers"}
    assert lst(q="\\")["total"] == 0


def test_declared_parameter_bounds():
    import inspect
    src = inspect.getsource(M.list_items)
    for frag in ("ge=0, le=3650", 'pattern="^(neutral|colour)?$"', "ge=0, le=5", "ge=1, le=100_000", "ge=1, le=100"):
        assert frag in src                                # FastAPI enforces these with a 422 (HTTP level covered only by the real-server suite)
