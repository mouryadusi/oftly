"""OFTLY 2.0 HTTP API tests (FastAPI TestClient). NOTE: these need the full dependency set (./scripts/test.sh); they could not be executed in the
sandbox where the 2.0 work was done (FastAPI could not be installed), so they are UNVERIFIED until you run them. The same logic is covered
without HTTP in test_inspiration_styling.py (executed) and the browser suite (MockBackend replicates these routes)."""
from conftest import add, basic_wardrobe


def test_new_routes_require_sign_in(anon):
    for path in ("/api/inspiration", "/api/inspiration/search?q=x", "/api/collections", "/api/editorial", "/api/style-memory", "/api/faceoffs"):
        assert anon.get(path).status_code == 401, path


def test_inspiration_search_and_match(client):
    basic_wardrobe(client)
    r = client.get("/api/inspiration/search", params={"q": "old money aesthetic"}).json()
    assert r["kind"] == "keyword" and any(l["id"] == "old-money" for l in r["looks"])
    m = client.get("/api/inspiration/white-denim/match").json()
    assert m["look_id"] == "white-denim" and "summary" in m
    assert client.get("/api/inspiration/nope/match").status_code == 404


def test_collections_lifecycle_and_isolation(client, second_client):
    c = client.post("/api/collections", json={"name": "Date Night"}).json()
    assert client.post("/api/collections", json={"name": "date night"}).status_code == 409
    assert client.put(f"/api/collections/{c['id']}/looks/old-money").status_code == 204
    assert client.put(f"/api/collections/{c['id']}/looks/nope").status_code == 404
    d = client.post("/api/collections", json={"name": "Office"}).json()
    assert client.patch(f"/api/collections/{c['id']}", json={"cover": "old-money"}).json()["cover"] == "old-money"
    assert client.patch(f"/api/collections/{c['id']}", json={"cover": "white-denim"}).status_code == 422      # cover must be saved here
    assert client.patch(f"/api/collections/{c['id']}", json={"name": "Office"}).status_code == 409
    assert client.post(f"/api/collections/{c['id']}/looks/old-money/move", json={"to": d["id"]}).status_code == 200
    assert client.get(f"/api/collections/{c['id']}").json()["looks"] == [] and len(client.get(f"/api/collections/{d['id']}").json()["looks"]) == 1
    assert second_client.get("/api/collections").json() == []                                                   # another account sees nothing
    assert second_client.get(f"/api/collections/{c['id']}").status_code == 404


def test_stylist_request_is_rule_based_and_uses_owned_items(client):
    basic_wardrobe(client)
    r = client.post("/api/stylist", json={"text": "Style my white shirt for work"}).json()
    assert r["mode"] == "rule-based" and r["outfits"] and all(any(i["name"] == "White shirt" for i in o["items"]) for o in r["outfits"])
    assert client.post("/api/stylist", json={"text": ""}).status_code == 422


def test_faceoff_pair_save_and_style_memory(client):
    basic_wardrobe(client)
    p = client.get("/api/faceoff/pair").json()
    assert p["ok"] and p["ai_pick"] in ("a", "b", "tie")
    assert client.post("/api/faceoffs", json={"a": p["a"]["item_ids"], "b": p["b"]["item_ids"], "ai_pick": p["ai_pick"], "choice": "a"}).status_code == 201
    assert len(client.get("/api/faceoffs").json()) == 1
    assert client.get("/api/style-memory").json()["signals"].get("like") == 1
    assert client.delete("/api/style-memory").status_code == 204
    assert client.get("/api/style-memory").json()["signals"] == {}


def test_item_styling_and_editorial(client):
    items = basic_wardrobe(client)
    s = client.get(f"/api/items/{items[0]['id']}/styling").json()
    assert s["item_id"] == items[0]["id"] and "ways" in s
    e = client.get("/api/editorial").json()
    assert set(e) == {"versatile", "colours_to_try", "one_piece_ways", "week_edit"}
    assert client.get("/api/items/99999/styling").status_code == 404


def test_material_is_stored_and_returned(client):
    it = add(client, "Linen shirt", "shirts", material="100% linen")
    assert client.get(f"/api/items/{it['id']}").json()["material"] == "100% linen"
