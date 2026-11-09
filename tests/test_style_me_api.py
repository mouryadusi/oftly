"""HTTP-level Style Me tests (GET /api/outfits/generate and the save / reject / replace / wear actions around it).

NOT YET EXECUTED: written in a session where FastAPI and argon2-cffi could not be installed, so they have never run.
They use only fixtures and endpoints that already exist (conftest `client`, `second_client`, `anon`; test_v2 weather fake)
and mirror the patterns of test_api.py. Run them with `./scripts/test.sh`; treat the first run as the verification.
The same pipeline logic is already verified without HTTP in test_style_me_service.py.
"""
import pytest

from app import weather
from conftest import add, basic_wardrobe


@pytest.fixture(autouse=True)
def _weather_clean():
    weather._cache.clear()
    yield
    weather._cache.clear()


def gen(client, qs=""):
    r = client.get("/api/outfits/generate" + ("?" + qs if qs else ""))
    assert r.status_code == 200, r.text
    return r.json()


def test_requires_sign_in(anon):
    assert anon.get("/api/outfits/generate").status_code == 401


def test_response_always_carries_message_and_diagnosis(client):
    r = gen(client)
    assert set(r) >= {"outfits", "message", "diagnosis", "destination", "weather"}
    assert set(r["diagnosis"]) >= {"code", "message", "counts", "unavailable", "missing", "next_steps"}


def test_empty_wardrobe(client):
    r = gen(client)
    assert r["outfits"] == [] and r["message"] and r["diagnosis"]["code"] == "empty_wardrobe" and r["diagnosis"]["next_steps"]


def test_one_garment(client):
    add(client, "White tee", "tshirts", primary_color="white")
    r = gen(client)
    assert r["outfits"] == [] and r["diagnosis"]["code"] == "missing_pieces" and "shoes" in r["diagnosis"]["missing"]


def test_missing_shoes(client):
    add(client, "Tee", "tshirts")
    add(client, "Chinos", "pants")
    r = gen(client)
    assert r["outfits"] == [] and r["diagnosis"]["missing"] == ["shoes"] and "shoes" in r["message"]


def test_everything_in_laundry_is_explained_as_laundry(client):
    for i in basic_wardrobe(client):
        assert client.patch(f"/api/items/{i['id']}", json={"status": "laundry"}).status_code == 200
    r = gen(client)
    assert r["outfits"] == [] and r["diagnosis"]["code"] == "none_available"
    assert r["diagnosis"]["unavailable"] == 6 and "laundry" in r["message"]


def test_incomplete_attributes(client):
    add(client, "Top", "shirts")
    add(client, "Bottom", "pants")
    add(client, "Shoes", "shoes")
    r = gen(client)
    assert len(r["outfits"]) == 1 and r["diagnosis"]["code"] == "ok"
    assert r["outfits"][0]["style"]["not_assessed"]


def test_valid_wardrobe_returns_styled_outfits_of_owned_items(client):
    owned = {i["id"] for i in basic_wardrobe(client)}
    r = gen(client, "count=3&seed=1")
    assert r["diagnosis"]["code"] == "ok" and len(r["outfits"]) >= 2
    for o in r["outfits"]:
        assert set(o["item_ids"]) <= owned and 0 <= o["score"] <= 100
        assert o["breakdown"] and o["reason"] and o["style"]["title"] and o["style"]["pieces"]


def test_occasion_query_is_applied(client):
    basic_wardrobe(client)
    r = gen(client, "occasion=work&count=1&seed=1")
    assert "Work" in r["outfits"][0]["style"]["title"]


def test_weather_unavailable_still_recommends(client, monkeypatch):
    basic_wardrobe(client)
    assert client.put("/api/preferences", json={"city": "Oslo", "use_weather": True}).status_code == 200

    def boom(*a, **k):
        raise OSError("offline")
    monkeypatch.setattr(weather, "_get", boom)
    r = gen(client)
    assert r["weather"]["available"] is False and r["outfits"] and r["diagnosis"]["code"] == "ok"


def test_weather_available_is_reported(client, monkeypatch):
    basic_wardrobe(client)
    client.put("/api/preferences", json={"city": "Oslo", "use_weather": True})

    def fake(url, params):
        if "geocoding" in url:
            return {"results": [{"name": "Oslo", "country": "NO", "latitude": 1, "longitude": 2}]}
        return {"current": {"temperature_2m": 3.0, "relative_humidity_2m": 80, "wind_speed_10m": 10, "is_day": 1, "time": "2026-11-01T12:00"},
                "daily": {"temperature_2m_max": [5], "temperature_2m_min": [1], "precipitation_probability_max": [20], "wind_speed_10m_max": [12]},
                "hourly": {"relative_humidity_2m": [60] * 24}}
    monkeypatch.setattr(weather, "_get", fake)
    r = gen(client)
    assert r["weather"]["available"] is True and r["weather"]["band"] == "winter" and r["outfits"]


def test_save_reject_replace_and_wear_flow(client):
    basic_wardrobe(client)
    o = gen(client, "count=1&seed=1")["outfits"][0]
    saved = client.post("/api/outfits", json={"name": o["style"]["title"], "item_ids": o["item_ids"], "score": o["score"], "reason": o["reason"]})
    assert saved.status_code == 201
    oid = saved.json()["id"]
    shoes = next(i for i in o["items"] if i["slot"] == "shoes")
    alts = client.post("/api/outfits/alternatives", json={"item_ids": o["item_ids"], "replace_id": shoes["id"]})
    assert alts.status_code == 200 and all(a["item"]["slot"] == "shoes" for a in alts.json()["alternatives"])
    assert client.post(f"/api/outfits/{oid}/wear", json={}).status_code == 201
    assert client.post("/api/feedback", json={"item_ids": o["item_ids"], "action": "reject"}).status_code == 201
    again = gen(client, "count=8&seed=2")
    assert o["signature"] not in {x["signature"] for x in again["outfits"]}


def test_accounts_are_isolated(client, second_client):
    basic_wardrobe(client)
    assert gen(client)["outfits"]
    other = gen(second_client)
    assert other["outfits"] == [] and other["diagnosis"]["code"] == "empty_wardrobe"
