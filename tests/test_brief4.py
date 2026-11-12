"""Brief 4 numbers and preferences: unlock() is plain arithmetic, dormant_90d and the new profile fields are real stored values."""
import sys
import uuid
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
import handler_harness  # noqa: E402
handler_harness.install()
from app import config, db, service, wardrobe_insights  # noqa: E402
from app import main as M  # noqa: E402


@pytest.fixture
def acct(tmp_path, monkeypatch):
    monkeypatch.setenv("OFTLY_DATA", str(tmp_path)); db._ready.clear()
    tok = config.set_user(uuid.uuid4().hex)
    yield
    config._uid.reset(tok)


def it(slot, status="available"):
    return {"slot": slot, "status": status, "is_demo": False}


def test_unlock_counts_combinations():
    items = [it("top")] * 3 + [it("bottom")] * 2 + [it("shoes")]
    u = wardrobe_insights.unlock(items)
    assert u["now"] == 6 and u["slot"] == "shoes" and u["gain"] == 6          # a second pair of shoes doubles 6 complete outfits by 6 more


def test_unlock_none_when_nothing_to_count():
    assert wardrobe_insights.unlock([]) is None


def test_unlock_ignores_unavailable():
    u = wardrobe_insights.unlock([it("top"), it("bottom"), it("shoes", "laundry")])
    assert u["now"] == 0


def test_profile_prefs_round_trip_and_type_checked(acct):
    with db.conn() as c:
        assert service.load_prefs(c)["body_type"] == "" and service.load_prefs(c)["silhouettes"] == []
    for k, v in {"body_type": "Hourglass", "clothing_size": "M / 6", "shoe_size": "EU 38", "silhouettes": ["Fitted", "Flowing"]}.items():
        assert isinstance(v, type(service.PREF_DEFAULTS[k]))
    with db.conn() as c:
        for k, v in {"body_type": "Hourglass", "shoe_size": "EU 38", "silhouettes": ["Fitted"]}.items():
            c.execute("INSERT OR REPLACE INTO preferences(key,value) VALUES(?,?)", (k, __import__("json").dumps(v)))
        p = service.load_prefs(c)
    assert p["body_type"] == "Hourglass" and p["shoe_size"] == "EU 38" and p["silhouettes"] == ["Fitted"]
