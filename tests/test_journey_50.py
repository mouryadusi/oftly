"""One person's whole wardrobe journey through the REAL route functions and a real per-account SQLite file (5.0).
Not an HTTP test: FastAPI, uvicorn and argon2 are not installed here, so registration, login, CSRF, logout and account deletion are covered by
the suites that need them (./scripts/test.sh, tests/frontend/e2e_real.py) and are NOT claimed here."""
import sys
import uuid
from datetime import date
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
import handler_harness  # noqa: E402
handler_harness.install()
from app import config, db  # noqa: E402
from app import main as M  # noqa: E402
from app.models import FeedbackIn, ItemIn, OutfitIn  # noqa: E402


@pytest.fixture
def data(tmp_path, monkeypatch):
    monkeypatch.setenv("OFTLY_DATA", str(tmp_path)); db._ready.clear()
    tok = config.set_user(uuid.uuid4().hex)
    yield
    config._uid.reset(tok)


def add(name, cat, col):
    return M.create_item(ItemIn(name=name, category=cat, primary_color=col, formality=3), None)


def listing(section):
    return {i["name"]: i for i in M.list_items(section=section, page=1, page_size=100, unworn_days=0, palette="", min_formality=0)["items"]}


def test_whole_journey(data):
    # add a shirt, trousers, shoes and accessories; each lands in the right section
    shirt, pants = add("White shirt", "shirts", "white"), add("Navy trousers", "pants", "navy")
    shoes, watch, belt = add("Brown loafers", "formal_shoes", "brown"), add("Steel watch", "watches", "silver"), add("Tan belt", "belts", "tan")
    assert set(listing("clothes")) == {"White shirt", "Navy trousers"}
    assert set(listing("shoes")) == {"Brown loafers"} and set(listing("accessories")) == {"Steel watch", "Tan belt"}
    # edit moves a garment between categories and sections consistently
    M.update_item(watch["id"], {"name": "Silver watch", "category": "bags"})
    assert "Silver watch" in listing("accessories") and listing("accessories")["Silver watch"]["section"] == "accessories"
    # invalid input is refused with a clear error, nothing is saved
    for bad in ({"category": "no_such_category"}, {"name": ""}, {"formality": 9}):
        with pytest.raises(Exception):
            M.update_item(shirt["id"], bad)
    assert listing("clothes")["White shirt"]["category"] == "shirts"
    # styling from owned garments only
    r = M.generate(occasion=None, season=None, destination="", day=0, count=3, seed=1, exclude="")
    owned = {shirt["id"], pants["id"], shoes["id"], watch["id"], belt["id"]}
    assert r["outfits"] and all(set(o["item_ids"]) <= owned for o in r["outfits"])
    # a suggestion alone is not a preference
    assert M.style_memory()["colour_pairs"] == []
    # save an outfit; saving the same outfit for a day twice is one diary entry; the diary shows it
    o = M.create_outfit(OutfitIn(name="Work", item_ids=[shirt["id"], pants["id"], shoes["id"]]), None)
    M.wear(o["id"], M.WearIn()); M.wear(o["id"], M.WearIn())
    month = date.today().strftime("%Y-%m")
    day = next(d for d in M.diary(month)["days"] if d["date"] == date.today().isoformat())
    assert len(day["entries"]) == 1
    # usage (wear history and outfits containing the garment)
    u = M.item_usage(shirt["id"])
    assert len(u["wears"]) == 1 and u["outfits"][0]["pieces"] == 3
    # explicit feedback is what teaches; turning learning off stops new learning; forgetting a pair and a full reset both work
    for _ in range(4):
        M.feedback(FeedbackIn(item_ids=[shirt["id"], pants["id"], shoes["id"]], action="like"))
    pairs = {p["pair"] for p in M.style_memory()["colour_pairs"]}
    assert pairs
    assert any(p["influencing"] for p in M.style_memory()["colour_pairs"])
    M.put_prefs({"learn_colour_pairs": False})
    # learning off: nothing the person did influences Style Me any more (the 3.0 rule: evidence is still counted so switching back on is lossless; it is shown, never used)
    assert M.style_memory()["colour_learning"] is False and not any(p["influencing"] for p in M.style_memory()["colour_pairs"])
    M.put_prefs({"learn_colour_pairs": True, "ignored_colour_pairs": [next(iter(pairs))]})
    assert next(p for p in M.style_memory()["colour_pairs"] if p["pair"] == next(iter(pairs)))["forgotten"] is True
    M.style_memory_reset(); assert M.style_memory()["colour_pairs"] == []
    # removing the diary entry keeps garments and the saved outfit
    M.delete_calendar(day["entries"][0]["calendar_id"])
    assert M.read_outfit(o["id"])["id"] == o["id"] and len(listing("clothes")) == 2
    # deleting a garment removes outfits left with fewer than two pieces, and nothing else
    M.delete_item(pants["id"]); M.delete_item(shoes["id"])
    with pytest.raises(Exception):
        M.read_outfit(o["id"])
    # wiping wardrobe data empties every section
    M.delete_all(confirm=True)
    assert all(not listing(s) for s in ("clothes", "shoes", "accessories"))
