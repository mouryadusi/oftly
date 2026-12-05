"""Every 401 the server sends says what kind it is, so the iOS app signs out only when the SESSION is gone (header X-OFTLY-Auth: session-invalid) and not for
a wrong password or an Apple token that failed verification (rejected). Runs the real auth middleware inside a Starlette app (no FastAPI needed)."""
import re
import sys
from pathlib import Path

import pytest
from starlette.applications import Starlette
from starlette.responses import JSONResponse
from starlette.routing import Route
from starlette.testclient import TestClient

sys.path.insert(0, str(Path(__file__).parent))
import handler_harness  # noqa: E402
handler_harness.install()
from app import auth  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def app(tmp_path, monkeypatch):
    monkeypatch.setenv("OFTLY_DATA", str(tmp_path))
    auth._init_done.clear()

    async def ok(request):
        return JSONResponse({"ok": True})
    a = Starlette(routes=[Route("/api/insights", ok), Route("/api/auth/me", ok), Route("/media/x.jpg", ok)])
    a.add_middleware(auth.AuthGuard)
    return TestClient(a)


def test_no_cookie_on_a_protected_route_is_a_session_invalid_401(app):
    r = app.get("/api/insights")
    assert r.status_code == 401 and r.headers["x-oftly-auth"] == "session-invalid" and r.headers["cache-control"] == "no-store"


def test_unknown_or_forged_cookie_is_a_session_invalid_401(app):
    r = app.get("/api/insights", cookies={"oftly_session": "forged-" + "a" * 40})
    assert r.status_code == 401 and r.headers["x-oftly-auth"] == "session-invalid"
    r = app.get("/media/x.jpg", cookies={"oftly_session": "x" * 300})
    assert r.status_code == 401 and r.headers["x-oftly-auth"] == "session-invalid"


def test_every_other_401_in_the_backend_is_tagged_rejected_or_session_invalid():
    for f in ("auth.py", "apple_signin.py", "main.py"):
        src = (ROOT / "backend/app" / f).read_text()
        for m in re.finditer(r"HTTPException\(401[^\n]*", src):
            assert "X-OFTLY-Auth" in m.group(0) or "AUTH_HEADER" in m.group(0), f"{f}: untagged 401: {m.group(0)[:90]}"


def test_a_server_restart_that_loses_the_database_looks_like_session_invalid_not_a_crash(app, tmp_path):
    # the data folder was wiped (an ephemeral disk): the old cookie is simply unknown
    r = app.get("/api/insights", cookies={"oftly_session": "0" * 43})
    assert r.status_code == 401 and r.json()["detail"] == "Please sign in."
