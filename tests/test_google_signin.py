"""Web Sign in with Google: server logic against REAL cryptography (tokens signed with a generated RSA key, served as a JWKS like Google's), plus the Apple web
audience and the conditional security headers. Endpoint functions run through the FastAPI stand-in (handler_harness). NOT covered here: HTTP routing/CSRF,
Google's real keys, the Google button in a real browser, real Google-issued tokens. Those need a Google OAuth client id (docs/WEB_SIGN_IN.md)."""
import hashlib
import json
import sqlite3
import sys
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
import handler_harness  # noqa: E402
handler_harness.install()
pytest.importorskip("cryptography")
from test_apple_signin import KEY, OTHER, jwk, token  # noqa: E402,F401
from app import apple_signin as A, auth, config, db, google_signin as G, security  # noqa: E402
from test_security_30 import Req, Resp  # noqa: E402

CID = "1234-abc.apps.googleusercontent.com"


def claims(raw, **kw):
    now = int(time.time())
    return {"iss": "https://accounts.google.com", "aud": CID, "iat": now, "exp": now + 600, "sub": "g-1001", "email": "Gia@Example.com", "email_verified": True,
            "given_name": "Gia", "nonce": hashlib.sha256(raw.encode()).hexdigest(), **kw}


@pytest.fixture
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("OFTLY_DATA", str(tmp_path)); monkeypatch.setenv("OFTLY_GOOGLE_CLIENT_ID", CID); monkeypatch.delenv("OFTLY_INVITE_CODES", raising=False)
    db._ready.clear(); auth._init_done.clear()
    G._jwks.update(keys=[jwk(KEY)], at=time.time(), refetch_at=0.0)
    monkeypatch.setattr(G, "fetch_jwks", lambda: [jwk(KEY)])
    yield
    G._jwks.update(keys=None, at=0.0, refetch_at=0.0)


def users():
    c = sqlite3.connect(config.accounts_db_path()); c.row_factory = sqlite3.Row; return c


def verify(tok): return G.verify_id_token(tok, CID, fetcher=lambda: [jwk(KEY)])


def signin(raw, first="", **kw):
    return G.sign_in(G.GoogleIn(credential=token(claims(raw, **kw)), nonce=raw, first_name=first), Req(), Resp())


def test_valid_token_verifies_and_both_google_issuer_forms_are_accepted(env):
    assert verify(token(claims("n")))["sub"] == "g-1001"
    assert verify(token(claims("n", iss="accounts.google.com")))["sub"] == "g-1001"


@pytest.mark.parametrize("make", [
    lambda: token(claims("n"), key=OTHER), lambda: token(claims("n"), sign=False), lambda: token(claims("n"), alg="none"), lambda: token(claims("n"), alg="HS256"),
    lambda: token(claims("n", iss="https://evil.example")), lambda: token(claims("n", aud="someone-elses-client")), lambda: token(claims("n", exp=int(time.time()) - 3600)),
    lambda: token(claims("n", iat=int(time.time()) + 3600)), lambda: token({k: v for k, v in claims("n").items() if k != "sub"}), lambda: token(claims("n"), kid="ZZZ"),
    lambda: "abc", lambda: "", lambda: "a.b.c.d"])
def test_bad_tokens_are_rejected(env, make):
    with pytest.raises(G.GoogleError):
        verify(make())


def test_an_apple_token_is_not_accepted_as_a_google_token(env):
    with pytest.raises(G.GoogleError):
        verify(token(claims("n", iss=A.ISSUER, aud="com.mouryadusi.oftly")))


def test_new_google_user_is_created_with_name_from_google_and_needs_age(env):
    raw = A.issue_nonce(); out = signin(raw)
    assert out["display_name"] == "Gia" and out["email"] == "gia@example.com" and out["age_needed"] is True and out["google_linked"] is True
    assert users().execute("SELECT COUNT(*) FROM google_identities").fetchone()[0] == 1


def test_first_name_is_asked_for_when_google_gives_none_and_the_nonce_survives(env):
    raw = A.issue_nonce(); c = claims(raw); c.pop("given_name")
    body = G.GoogleIn(credential=token(c), nonce=raw)
    r = G.sign_in(body, Req(), Resp())
    assert getattr(r, "status_code", None) == 428 or r.kwargs.get("status_code") == 428
    body.first_name = "Gia"; assert G.sign_in(body, Req(), Resp())["display_name"] == "Gia"


def test_replayed_token_is_refused(env):
    raw = A.issue_nonce(); signin(raw)
    with pytest.raises(handler_harness.HTTPException) as e:
        signin(raw)
    assert e.value.status_code == 401


def test_returning_user_gets_the_same_account(env):
    a = signin(A.issue_nonce()); b = signin(A.issue_nonce())
    assert a["id"] == b["id"] and users().execute("SELECT COUNT(*) FROM users").fetchone()[0] == 1


def test_email_of_a_password_account_is_never_auto_linked(env):
    auth.register(auth.Register(email="gia@example.com", password="correct horse battery 91", age_band="18_plus", display_name="Real"), Req(), Resp())
    with pytest.raises(handler_harness.HTTPException) as e:
        signin(A.issue_nonce())
    assert e.value.status_code == 409 and users().execute("SELECT COUNT(*) FROM google_identities").fetchone()[0] == 0


def test_unverified_google_email_is_not_used_for_the_account(env):
    out = signin(A.issue_nonce(), email_verified=False)
    assert out["email"].endswith("@users.oftly.invalid")


def test_invite_code_still_applies(env, monkeypatch):
    monkeypatch.setenv("OFTLY_INVITE_CODES", "beta1")
    with pytest.raises(handler_harness.HTTPException) as e:
        signin(A.issue_nonce())
    assert e.value.status_code == 403


def test_link_refuses_a_google_identity_owned_by_someone_else(env):
    me = auth.register(auth.Register(email="pw@example.com", password="correct horse battery 91", age_band="18_plus", display_name="Pat"), Req(), Resp())
    rq = Req(); rq.scope["oftly_user"] = {"id": me["id"]}
    raw = A.issue_nonce()
    assert G.link(G.GoogleProof(credential=token(claims(raw, sub="g-pat")), nonce=raw), rq) == {"linked": True}
    raw = A.issue_nonce(); other = Req(); other.scope["oftly_user"] = {"id": "someone-else"}
    with pytest.raises(handler_harness.HTTPException) as e:
        G.link(G.GoogleProof(credential=token(claims(raw, sub="g-pat")), nonce=raw), other)
    assert e.value.status_code == 409


def test_google_only_account_can_be_deleted_only_by_its_owner(env):
    uid = signin(A.issue_nonce())["id"]; rq = Req(); rq.scope["oftly_user"] = {"id": uid}
    raw = A.issue_nonce()
    with pytest.raises(handler_harness.HTTPException) as e:
        G.delete_with_google(G.GoogleProof(credential=token(claims(raw, sub="not-the-owner")), nonce=raw), rq, Resp())
    assert e.value.status_code == 403 and users().execute("SELECT COUNT(*) FROM users").fetchone()[0] == 1
    raw = A.issue_nonce(); G.delete_with_google(G.GoogleProof(credential=token(claims(raw)), nonce=raw), rq, Resp())
    assert users().execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0 and users().execute("SELECT COUNT(*) FROM google_identities").fetchone()[0] == 0


def test_off_by_default_and_public_config_exposes_only_the_public_client_id(env, monkeypatch):
    assert auth.public_config()["google_web"] == {"client_id": CID}
    monkeypatch.delenv("OFTLY_GOOGLE_CLIENT_ID")
    assert auth.public_config()["google_web"] is None
    with pytest.raises(handler_harness.HTTPException) as e:
        G.nonce(Req())
    assert e.value.status_code == 404


def test_apple_web_needs_services_id_and_https_redirect_and_extends_the_audience(env, monkeypatch):
    monkeypatch.setenv("OFTLY_APPLE_SIGNIN", "1")
    assert auth.public_config()["apple_web"] is None
    monkeypatch.setenv("OFTLY_APPLE_WEB_CLIENT_ID", "com.mouryadusi.oftly.web"); monkeypatch.setenv("OFTLY_APPLE_WEB_REDIRECT", "http://insecure.example/cb")
    assert auth.public_config()["apple_web"] is None                                   # a non-https redirect is never offered
    monkeypatch.setenv("OFTLY_APPLE_WEB_REDIRECT", "https://oftly.example/auth/apple")
    assert auth.public_config()["apple_web"] == {"client_id": "com.mouryadusi.oftly.web", "redirect_uri": "https://oftly.example/auth/apple"}
    assert A.audience() == ["com.mouryadusi.oftly", "com.mouryadusi.oftly.web"]
    now = int(time.time())
    web = {"iss": A.ISSUER, "aud": "com.mouryadusi.oftly.web", "iat": now, "exp": now + 600, "sub": "w1"}
    A._jwks.update(keys=[jwk(KEY)], at=time.time(), refetch_at=0.0)
    try:
        assert A.verify_identity_token(token(web), A.audience(), fetcher=lambda: [jwk(KEY)])["sub"] == "w1"
        with pytest.raises(A.AppleError):
            A.verify_identity_token(token({**web, "aud": "com.other.app"}), A.audience(), fetcher=lambda: [jwk(KEY)])
    finally:
        A._jwks.update(keys=None, at=0.0, refetch_at=0.0)


def test_security_headers_stay_strict_unless_a_provider_is_configured(env, monkeypatch):
    monkeypatch.delenv("OFTLY_GOOGLE_CLIENT_ID"); monkeypatch.delenv("OFTLY_APPLE_SIGNIN", raising=False)
    h = security.headers_for_request()
    assert h["Content-Security-Policy"] == security.CSP and h["Cross-Origin-Opener-Policy"] == "same-origin"
    monkeypatch.setenv("OFTLY_GOOGLE_CLIENT_ID", CID)
    h = security.headers_for_request()
    assert "https://accounts.google.com/gsi/client" in h["Content-Security-Policy"] and "'unsafe-eval'" not in h["Content-Security-Policy"]
    assert "script-src 'self' https://accounts.google.com/gsi/client;" in h["Content-Security-Policy"] and "appleid" not in h["Content-Security-Policy"]
    assert h["Cross-Origin-Opener-Policy"] == "same-origin-allow-popups" and "frame-ancestors 'none'" in h["Content-Security-Policy"]
