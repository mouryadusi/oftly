"""Executes the OFTLY 2.0 route FUNCTIONS directly under tests/handler_harness.py (a FastAPI stand-in). See that file's docstring: this runs the handler
logic against a real per-account SQLite database but does NOT test HTTP, routing, auth, CSRF or middleware. test_v2_api.py is the real HTTP version."""
import sys
import uuid
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
import handler_harness  # noqa: E402
handler_harness.install()

from app import config, db  # noqa: E402
from app import main as M  # noqa: E402
from app.models import ItemIn  # noqa: E402


@pytest.fixture
def acct(tmp_path, monkeypatch):
    monkeypatch.setenv("OFTLY_DATA", str(tmp_path)); monkeypatch.delenv("OFTLY_INTELLIGENCE_URL", raising=False); monkeypatch.delenv("OFTLY_INTELLIGENCE", raising=False)
    db._ready.clear()
    tok = config.set_user(uuid.uuid4().hex)
    with db.conn() as c:
        pass
    yield
    config._uid.reset(tok)


WARDROBE = [("White shirt", "shirts", "white", 4), ("Navy chinos", "pants", "navy", 3), ("Brown loafers", "shoes", "brown", 4), ("Black tee", "tshirts", "black", 2),
            ("Blue jeans", "jeans_shorts", "denim", 2), ("White sneakers", "shoes", "white", 2), ("Black dress", "dresses", "black", 4)]


def stock():
    out = []
    for n, cat, col, f in WARDROBE:
        out.append(M.create_item(ItemIn(name=n, category=cat, primary_color=col, formality=f)))
    return out


def status(exc_info): return exc_info.value.status_code


def test_inspiration_list_search_match(acct):
    stock()
    r = M.inspiration_list(group="Minimal")
    assert r["groups"] and r["looks"] and all(l["group"] == "Minimal" for l in r["looks"])
    assert any(l["id"] == "old-money" for l in M.inspiration_search(q="old money aesthetic")["looks"])
    m = M.inspiration_match("elegant-office")
    assert m["look_id"] == "elegant-office" and m["items"]
    with pytest.raises(M.HTTPException) as e:
        M.inspiration_match("nope")
    assert status(e) == 404


def test_collections_full_lifecycle_through_handlers(acct):
    a = M.collections_create(M.CollectionIn(name="Date Night"))
    with pytest.raises(M.HTTPException) as e:
        M.collections_create(M.CollectionIn(name="date night"))
    assert status(e) == 409
    b = M.collections_create(M.CollectionIn(name="Office"))
    M.collections_save(a["id"], "old-money")
    with pytest.raises(M.HTTPException) as e:
        M.collections_save(a["id"], "nope")
    assert status(e) == 404
    assert M.collections_patch(a["id"], M.CollectionPatch(cover="old-money"))["cover"] == "old-money"
    with pytest.raises(M.HTTPException) as e:
        M.collections_patch(a["id"], M.CollectionPatch(cover="white-denim"))
    assert status(e) == 422
    with pytest.raises(M.HTTPException) as e:
        M.collections_patch(a["id"], M.CollectionPatch(name="Office"))
    assert status(e) == 409
    assert M.collections_patch(a["id"], M.CollectionPatch(name="Evenings"))["name"] == "Evenings"
    M.collections_move(a["id"], "old-money", M.MoveIn(to=b["id"]))
    assert M.collections_read(a["id"])["looks"] == [] and len(M.collections_read(b["id"])["looks"]) == 1
    assert M.collections_read(a["id"])["cover"] in ("", None)                       # cover cleared when its look moved away
    with pytest.raises(M.HTTPException) as e:
        M.collections_move(a["id"], "old-money", M.MoveIn(to=b["id"]))
    assert status(e) == 404
    M.collections_delete(a["id"])
    assert [c["name"] for c in M.collections_list()] == ["Office"]


def test_stylist_faceoff_memory_editorial_and_styling(acct):
    items = stock()
    r = M.stylist_ask(M.StylistIn(text="Style my white shirt for work"))
    assert r["mode"] == "rule-based" and r["outfits"] and all(any(i["name"] == "White shirt" for i in o["items"]) for o in r["outfits"])
    p = M.faceoff_pair(seed=7)
    assert p["ok"] and p["ai_pick"] in ("a", "b", "tie")
    M.faceoff_save(M.FaceChoice(a=p["a"]["item_ids"], b=p["b"]["item_ids"], ai_pick=p["ai_pick"], choice="a"))
    assert len(M.faceoff_list()) == 1
    assert M.style_memory()["signals"].get("like") == 1
    M.style_memory_reset()
    assert M.style_memory()["signals"] == {}
    cmp_ = M.faceoff_compare(M.FaceIn(a=[items[0]["id"], items[1]["id"], items[2]["id"]], b=[items[3]["id"], items[4]["id"], items[5]["id"]]))
    assert cmp_["reason"]
    with pytest.raises(M.HTTPException) as e:
        M.faceoff_compare(M.FaceIn(a=[items[0]["id"], 9999], b=[items[3]["id"], items[4]["id"]]))
    assert status(e) == 422
    ed = M.editorial_modules()
    assert set(ed) == {"versatile", "colours_to_try", "one_piece_ways", "week_edit"}
    s = M.item_styling(items[0]["id"])
    assert s["item_id"] == items[0]["id"] and s["ways"]


def test_faceoff_needs_variety(acct):
    M.create_item(ItemIn(name="Only tee", category="tshirts", primary_color="black"))
    assert M.faceoff_pair(seed=1)["ok"] is False


def test_wipe_and_export_cover_every_table_including_2_0_data(acct):
    import json as _json
    stock()
    c = M.collections_create(M.CollectionIn(name="Keep"))
    M.collections_save(c["id"], "old-money")
    p = M.faceoff_pair(seed=3)
    M.faceoff_save(M.FaceChoice(a=p["a"]["item_ids"], b=p["b"]["item_ids"], ai_pick=p["ai_pick"], choice="skip"))
    exp = _json.loads(M.export_json(type('R', (), {'scope': {'oftly_user': {'email': 'a@example.com', 'display_name': 'A', 'age_band': '18_plus'}}})()).args[0])
    assert exp["collections"] and exp["collection_looks"] and exp["faceoffs"] and exp["items"]
    M.delete_all(confirm=True)
    with db.conn() as cx:
        left = {t: cx.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in ("items", "collections", "collection_looks", "faceoffs", "feedback", "outfits")}
    assert left == dict.fromkeys(left, 0), left
