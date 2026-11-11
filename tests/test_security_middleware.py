"""Real execution of OFTLY's security middleware (app/security.py is pure ASGI) inside a real Starlette app with Starlette's TestClient.
This is NOT the full app (FastAPI/auth are not involved), but it is the real middleware code: host guard, cross-site refusal, body limits,
security headers and cache policy."""
import pytest
from starlette.applications import Starlette
from starlette.responses import JSONResponse, Response
from starlette.routing import Route
from starlette.testclient import TestClient

from app import security


async def ok(request):
    return JSONResponse({"ok": True})


async def media(request):
    return Response(b"x", media_type="image/jpeg", headers={"Cache-Control": "private, max-age=3600"})


async def asset(request):
    return Response("//js", media_type="text/javascript")


def make():
    app = Starlette(routes=[Route("/api/x", ok, methods=["GET", "POST", "PUT", "DELETE"]), Route("/media/a.jpg", media), Route("/app.js", asset), Route("/", ok)])
    app.add_middleware(security.BodyLimit)
    app.add_middleware(security.LocalGuard)
    return TestClient(app, base_url="http://localhost")


def test_security_headers_on_every_response():
    r = make().get("/api/x")
    h = r.headers
    assert "frame-ancestors 'none'" in h["content-security-policy"] and "script-src 'self'" in h["content-security-policy"] and "'unsafe-inline'" not in h["content-security-policy"].split("script-src")[1].split(";")[0]
    assert h["x-content-type-options"] == "nosniff" and h["x-frame-options"] == "DENY" and h["referrer-policy"] == "no-referrer" and h["cache-control"] == "no-store"
    assert "geolocation=()" in h["permissions-policy"]


def test_cache_headers_by_kind_of_response():
    c = make()
    assert c.get("/media/a.jpg").headers["cache-control"] == "private, max-age=3600"
    assert c.get("/app.js").headers["cache-control"] == "no-cache"
    assert c.get("/api/x").headers["cache-control"] == "no-store" and c.get("/").headers["cache-control"] == "no-store"


def test_unknown_host_is_refused():
    assert make().get("/api/x", headers={"host": "evil.example"}).status_code == 400


def test_cross_site_writes_are_refused_but_same_origin_is_allowed():
    c = make()
    assert c.post("/api/x", json={}, headers={"origin": "https://evil.example"}).status_code == 403
    assert c.post("/api/x", json={}, headers={"origin": "null"}).status_code == 403
    assert c.post("/api/x", json={}, headers={"origin": "http://localhost"}).status_code == 200
    assert c.get("/api/x", headers={"origin": "https://evil.example"}).status_code == 200            # reads carry no state change


def test_body_limits():
    c = make()
    assert c.post("/api/x", content=b"x" * 1_000_001, headers={"content-type": "application/json"}).status_code == 413
    assert c.post("/api/x", content=b"{}", headers={"content-type": "application/json"}).status_code == 200


def test_hsts_only_over_https():
    assert "strict-transport-security" not in make().get("/api/x").headers
    assert "strict-transport-security" in make().get("/api/x", headers={"x-forwarded-proto": "https"}).headers


@pytest.mark.parametrize("host", ["localhost:8000", "127.0.0.1:9", "[::1]:8000"])
def test_local_hosts_with_ports_are_allowed(host):
    assert make().get("/api/x", headers={"host": host}).status_code == 200
