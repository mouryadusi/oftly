"""Style Me integration tests for the complete recommendation pipeline, minus the HTTP layer.

Each test uses real per-account SQLite databases (the real schema, categories, preferences, feedback and wear-history
tables) and calls `service.style_me`, the exact function behind GET /api/outfits/generate. Only the outbound Open-Meteo
HTTP call is faked, the same way test_v2.py does it. These tests need neither FastAPI nor argon2, so they also run in
restricted environments (`pytest --noconftest`). The HTTP wiring itself is covered in test_style_me_api.py (written, not yet executed).
"""
import json
import uuid

import pytest

from app import config, db, service, weather
from app.models import ItemIn


@pytest.fixture(autouse=True)
def fresh(tmp_path, monkeypatch):
    monkeypatch.setenv("OFTLY_DATA", str(tmp_path))
    monkeypatch.delenv("OFTLY_INTELLIGENCE_URL", raising=False)
    db._ready.clear()
    weather._cache.clear()
    from app import intelligence
    intelligence.reset()
    yield
    intelligence.reset()
    token = config._uid.set(None)
    config._uid.reset(token)


class Account:
    """One signed-in account: its own database directory, selected through the same contextvar the auth middleware sets."""

    def __init__(self):
        self.uid = uuid.uuid4().hex

    def __enter__(self):
        self._tok = config.set_user(self.uid)
        self.c = db.connect()
        return self

    def __exit__(self, *exc):
        self.c.commit()
        self.c.close()
        config.reset_user(self._tok)

    def add(self, name, category, **kw):
        iid = service.insert_item(self.c, ItemIn(name=name, category=category, **kw))
        self.c.commit()
        return iid

    def pref(self, **kv):
        for k, v in kv.items():
            self.c.execute("INSERT OR REPLACE INTO preferences(key,value) VALUES(?,?)", (k, json.dumps(v)))
        self.c.commit()

    def style(self, **kw):
        kw.setdefault("count", 4)
        kw.setdefault("seed", 1)
        return service.style_me(self.c, **kw)


def full_wardrobe(a, prefix=""):
    for n, col in (("White tee", "white"), ("Black tee", "black"), ("Red top", "red")):
        a.add(prefix + n, "tshirts", primary_color=col)
    for n, col in (("Navy chinos", "navy"), ("Beige trousers", "beige"), ("Denim jeans", "denim")):
        a.add(prefix + n, "pants" if col != "denim" else "jeans_shorts", primary_color=col)
    for n, col in (("Black loafers", "black"), ("Brown boots", "brown")):
        a.add(prefix + n, "shoes", primary_color=col)
    a.add(prefix + "Tan tote", "bags", primary_color="tan")


def fake_weather(temp=4.0, rain=70, fail=False, calls=None):
    def _get(url, params):
        if calls is not None:
            calls.append(url)
        if fail:
            raise OSError("network down")
        if "geocoding" in url:
            return {"results": [{"name": params["name"].title(), "country": "X", "latitude": 1, "longitude": 2}]}
        n = params["forecast_days"]
        return {"current": {"temperature_2m": temp, "relative_humidity_2m": 80, "wind_speed_10m": 35, "is_day": 1, "time": "2026-11-01T12:00"},
                "daily": {"temperature_2m_max": [temp + 2] * n, "temperature_2m_min": [temp - 2] * n,
                          "precipitation_probability_max": [rain] * n, "wind_speed_10m_max": [41] * n},
                "hourly": {"relative_humidity_2m": [60] * 24 * n}}
    return _get


# ---------------- wardrobe states ----------------
def test_empty_wardrobe():
    with Account() as a:
        r = a.style()
    assert r["outfits"] == [] and r["message"]
    assert r["diagnosis"]["code"] == "empty_wardrobe" and r["diagnosis"]["next_steps"]


def test_one_garment():
    with Account() as a:
        a.add("White tee", "tshirts", primary_color="white")
        r = a.style()
    d = r["diagnosis"]
    # 3.0: a single garment still gets an outfit, built only from what is owned, with the gaps labelled as suggestions
    assert d["code"] == "missing_pieces" and "shoes" in d["missing"] and d["counts"]["top"] == 1
    assert r["mode"] == "fallback" and len(r["outfits"]) == 1 and r["outfits"][0]["complete"] is False and len(r["outfits"][0]["item_ids"]) == 1
    assert all(x["owned"] is False for x in r["outfits"][0]["suggested_additions"])


def test_missing_shoes():
    with Account() as a:
        a.add("White tee", "tshirts")
        a.add("Navy chinos", "pants")
        r = a.style()
    assert r["diagnosis"]["missing"] == ["shoes"]                      # the diagnosis still explains what is missing
    assert r["mode"] == "fallback" and r["outfits"] and r["outfits"][0]["missing"] == ["shoes"] and "suggested" in r["message"].lower()


def test_garments_in_laundry_are_not_used_and_are_explained():
    with Account() as a:
        a.add("White tee", "tshirts", status="laundry")
        a.add("Navy chinos", "pants", status="laundry")
        a.add("Black loafers", "shoes", status="retired")
        r = a.style()
    d = r["diagnosis"]
    assert d["code"] == "none_available" and d["unavailable"] == 3 and "laundry" in r["message"]
    assert r["outfits"]                                                # 3.0: never blank; it says it is using resting pieces


def test_some_in_laundry_leaves_the_rest_usable():
    with Account() as a:
        full_wardrobe(a)
        laundry = a.add("Spare shoes", "shoes", status="laundry")
        r = a.style()
    assert r["diagnosis"]["code"] == "ok" and r["outfits"]
    assert all(laundry not in o["item_ids"] for o in r["outfits"])


def test_incomplete_attributes_still_produce_an_honest_outfit():
    with Account() as a:                                      # only name + category: no colour, tags, brand, photo
        a.add("Top", "shirts")
        a.add("Bottom", "pants")
        a.add("Shoes", "shoes")
        r = a.style()
    assert len(r["outfits"]) == 1 and r["diagnosis"]["code"] == "ok"
    s = r["outfits"][0]["style"]
    assert "aren't recorded" in s["colour_story"] and s["not_assessed"]      # says what it does not know; invents nothing


def test_valid_wardrobe_returns_owned_complete_outfits():
    with Account() as a:
        full_wardrobe(a)
        r = a.style()
        owned = {row["id"] for row in a.c.execute("SELECT id FROM items")}
    assert len(r["outfits"]) == 4 and r["message"] == "" and r["diagnosis"]["code"] == "ok"
    for o in r["outfits"]:
        assert set(o["item_ids"]) <= owned
        slots = {i["slot"] for i in o["items"]}
        assert "shoes" in slots and {"top", "bottom"} <= slots
        assert 0 <= o["score"] <= 100 and o["breakdown"] and o["reason"] and o["style"]["pieces"]
        assert all(p["note"] for p in o["style"]["pieces"])


def test_dress_wardrobe():
    with Account() as a:
        a.add("Red dress", "dresses", primary_color="red")
        a.add("Black heels", "shoes", primary_color="black")
        r = a.style()
    assert len(r["outfits"]) == 1 and {i["slot"] for i in r["outfits"][0]["items"]} == {"dress", "shoes"}


# ---------------- occasion, preferences ----------------
def test_occasion_changes_scoring():
    with Account() as a:
        for n, cat in (("Shirt", "shirts"), ("Trousers", "pants"), ("Oxfords", "shoes")):
            a.add(n, cat, primary_color="navy" if cat == "pants" else "white" if cat == "shirts" else "black", occasions=["work"], formality=4)
        work, party = a.style(occasion="work", count=1), a.style(occasion="party", count=1)
    assert work["outfits"][0]["score"] > party["outfits"][0]["score"]
    assert "Work" in work["outfits"][0]["style"]["title"]


def test_saved_preferences_are_read_and_explained():
    with Account() as a:
        full_wardrobe(a)
        a.pref(favorite_colors=["red"], disliked_colors=["black"])
        r = a.style()
    assert all("preference" in o["breakdown"] for o in r["outfits"])
    red = [o for o in r["outfits"] if any(i["primary_color"] == "red" for i in o["items"])]
    assert red and any("red" in line.lower() for line in red[0]["style"]["why_for_you"])
    assert any(o["adjustments"].get("avoided_colour") for o in r["outfits"])


def test_default_occasion_preference_is_used_when_none_given():
    with Account() as a:
        full_wardrobe(a)
        a.pref(default_occasion="work")
        r = a.style()
    assert all("Work" in o["style"]["title"] for o in r["outfits"])


# ---------------- weather ----------------
def test_weather_available_is_used_and_reported(monkeypatch):
    with Account() as a:
        a.add("Wool top", "shirts", primary_color="navy", seasons=["winter"])
        a.add("Grey trousers", "pants", primary_color="grey", seasons=["winter"])
        a.add("Brown boots", "shoes", primary_color="brown", seasons=["winter"])
        a.pref(use_weather=True, city="Oslo")
        monkeypatch.setattr(weather, "_get", fake_weather(temp=4.0))
        r = a.style()
    assert r["weather"]["available"] is True and r["weather"]["band"] == "winter"
    o = r["outfits"][0]
    assert o["breakdown"]["season"] == 100
    assert any("Oslo" in line and "4°C" in line for line in o["style"]["practical"])


def test_destination_overrides_home_city(monkeypatch):
    calls = []
    with Account() as a:
        full_wardrobe(a)
        a.pref(use_weather=True, city="Home")
        monkeypatch.setattr(weather, "_get", fake_weather(calls=calls))
        r = a.style(destination="Lisbon")
    assert r["destination"] == "Lisbon" and r["weather"]["city"] == "Lisbon"


def test_weather_unavailable_still_recommends_without_inventing_weather(monkeypatch):
    with Account() as a:
        full_wardrobe(a)
        a.pref(use_weather=True, city="Oslo")
        monkeypatch.setattr(weather, "_get", fake_weather(fail=True))
        r = a.style()
    assert r["weather"]["available"] is False and "unreachable" in r["weather"]["reason"]
    assert r["outfits"] and r["diagnosis"]["code"] == "ok"
    assert all("season" not in o["breakdown"] for o in r["outfits"])
    assert "No weather was used" in " ".join(r["outfits"][0]["style"]["practical"])


def test_weather_off_never_touches_the_network(monkeypatch):
    monkeypatch.setattr(weather, "_get", lambda *a: pytest.fail("network must not be used while weather is off"))
    with Account() as a:
        full_wardrobe(a)
        a.pref(city="Oslo")                                  # a city but use_weather left at its default (off)
        r = a.style(destination="Paris")
    assert r["weather"] is None and r["outfits"]


# ---------------- feedback, history, exclusion ----------------
def _single_combo(a):
    t, b, s = a.add("Tee", "tshirts", primary_color="white"), a.add("Chinos", "pants", primary_color="navy"), a.add("Loafers", "shoes", primary_color="black")
    return t, b, s


def test_rejected_combination_is_not_suggested_again():
    with Account() as a:
        ids = _single_combo(a)
        first = a.style()
        sig = first["outfits"][0]["signature"]
        a.c.execute("INSERT INTO feedback(signature,action) VALUES(?, 'reject')", (sig,))
        a.c.commit()
        again = a.style()
    # 3.0: a rejected look is not shown as a fresh suggestion; with nothing else to offer it is shown again, flagged as a repeat
    assert len(first["outfits"]) == 1 and again["outfits"] and again["outfits"][0]["repeat"] is True and "seen" in again["message"].lower()


def test_exclude_list_is_honoured():
    with Account() as a:
        _single_combo(a)
        sig = a.style()["outfits"][0]["signature"]
        r = a.style(exclude={sig})
    assert r["outfits"] and r["outfits"][0]["repeat"] is True          # 3.0: exhausted combinations repeat, flagged, instead of a blank screen


def test_recent_wear_lowers_the_score_and_is_recorded_in_history():
    from datetime import date
    with Account() as a:
        t, b, s = _single_combo(a)
        before = a.style()["outfits"][0]
        oid = a.c.execute("INSERT INTO outfits(name) VALUES('worn')").lastrowid
        a.c.executemany("INSERT INTO outfit_items VALUES(?,?)", [(oid, i) for i in (t, b, s)])
        a.c.execute("INSERT INTO calendar(date,outfit_id,worn) VALUES(?,?,1)", (date.today().isoformat(), oid))
        a.c.commit()
        after = a.style()["outfits"][0]
        item = service.load_items(a.c, " WHERE i.id=?", (t,))[0]
    assert after["score"] < before["score"]
    assert item["wear_count"] == 1 and item["last_worn"] == date.today().isoformat()


# ---------------- accounts are isolated ----------------
def test_two_accounts_never_see_each_others_garments():
    alice, bob = Account(), Account()
    with alice as a:
        full_wardrobe(a, prefix="ALICE ")
        ra = a.style()
    with bob as b:
        rb_empty = b.style()
        b.add("BOB tee", "tshirts")
        b.add("BOB jeans", "jeans_shorts")
        b.add("BOB sneakers", "shoes")
        rb = b.style()
    with alice as a:
        ra_again = a.style()
    assert rb_empty["outfits"] == [] and rb_empty["diagnosis"]["code"] == "empty_wardrobe"
    names_b = {i["name"] for o in rb["outfits"] for i in o["items"]}
    names_a = {i["name"] for o in ra["outfits"] + ra_again["outfits"] for i in o["items"]}
    assert names_b <= {"BOB tee", "BOB jeans", "BOB sneakers"} and names_b
    assert names_a and all(n.startswith("ALICE ") for n in names_a)


def test_no_account_context_raises_instead_of_leaking_data():
    with pytest.raises(config.NoUserContext):
        db.connect()
