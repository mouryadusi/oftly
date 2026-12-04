"""Sign in with Apple server logic against REAL cryptography: tokens are signed with a freshly generated RSA key and verified by the module's own stdlib
RSA check, with the key served as a JWKS like Apple's. Endpoint functions run through the FastAPI stand-in (handler_harness). Not covered: HTTP routing, the CSRF
middleware, Apple's real keys, the iOS authorisation sheet, real Apple-issued tokens. Those need a device and an Apple-enabled App ID (docs/APPLE_SIGN_IN.md)."""
import base64
import hashlib
import json
import sqlite3
import sys
import time
import uuid
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
import handler_harness  # noqa: E402
handler_harness.install()
pytest.importorskip("cryptography")
from cryptography.hazmat.primitives import hashes  # noqa: E402
from cryptography.hazmat.primitives.asymmetric import padding, rsa  # noqa: E402
from app import apple_signin as A, auth, config, db  # noqa: E402
from test_security_30 import Req, Resp  # noqa: E402

AUD = "com.mouryadusi.oftly"
KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
OTHER = rsa.generate_private_key(public_exponent=65537, key_size=2048)


def b64(b): return base64.urlsafe_b64encode(b).rstrip(b"=").decode()
def ib(i): return i.to_bytes((i.bit_length() + 7) // 8, "big")


def jwk(key, kid="K1"):
    n = key.public_key().public_numbers()
    return {"kty": "RSA", "kid": kid, "use": "sig", "alg": "RS256", "n": b64(ib(n.n)), "e": b64(ib(n.e))}


def token(claims, key=KEY, kid="K1", alg="RS256", sign=True):
    h = b64(json.dumps({"alg": alg, "kid": kid}).encode()); p = b64(json.dumps(claims).encode())
    sig = key.sign(f"{h}.{p}".encode(), padding.PKCS1v15(), hashes.SHA256()) if sign else b"x" * 256
    return f"{h}.{p}.{b64(sig)}"


def claims(nonce_raw, **kw):
    now = int(time.time())
    return {"iss": A.ISSUER, "aud": AUD, "iat": now, "exp": now + 600, "sub": "001234.abcdef", "email": "Ana@Example.com", "email_verified": "true",
            "nonce": hashlib.sha256(nonce_raw.encode()).hexdigest(), **kw}


@pytest.fixture
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("OFTLY_DATA", str(tmp_path)); monkeypatch.setenv("OFTLY_APPLE_SIGNIN", "1"); monkeypatch.delenv("OFTLY_APPLE_AUDIENCE", raising=False)
    monkeypatch.delenv("OFTLY_INVITE_CODES", raising=False)
    db._ready.clear(); auth._init_done.clear(); auth.limiter.__dict__.get("hits", {}).clear() if hasattr(auth.limiter, "hits") else None
    A._jwks.update(keys=[jwk(KEY)], at=time.time(), refetch_at=0.0)
    monkeypatch.setattr(A, "fetch_jwks", lambda: [jwk(KEY)])
    yield tmp_path
    A._jwks.update(keys=None, at=0.0, refetch_at=0.0)


def users():
    c = sqlite3.connect(config.accounts_db_path()); c.row_factory = sqlite3.Row; return c


def verify(tok, **kw): return A.verify_identity_token(tok, AUD, fetcher=lambda: [jwk(KEY)], **kw)


# ---------------------------------------------------------------- token verification
def test_valid_token_verifies(env):
    assert verify(token(claims("n")))["sub"] == "001234.abcdef"


@pytest.mark.parametrize("name,make", [
    ("tampered payload", lambda: token(claims("n")).rsplit(".", 2)[0] + "." + b64(json.dumps(claims("n", sub="attacker")).encode()) + "." + token(claims("n")).rsplit(".", 1)[1]),
    ("signed with another key", lambda: token(claims("n"), key=OTHER)),
    ("garbage signature", lambda: token(claims("n"), sign=False)),
    ("alg none", lambda: token(claims("n"), alg="none")),
    ("alg HS256", lambda: token(claims("n"), alg="HS256")),
    ("wrong issuer", lambda: token(claims("n", iss="https://evil.example"))),
    ("wrong audience", lambda: token(claims("n", aud="com.someone.else"))),
    ("expired", lambda: token(claims("n", exp=int(time.time()) - 3600))),
    ("issued in the future", lambda: token(claims("n", iat=int(time.time()) + 3600))),
    ("no subject", lambda: token({k: v for k, v in claims("n").items() if k != "sub"})),
    ("unknown key id", lambda: token(claims("n"), kid="ZZZ")),
    ("not a jwt", lambda: "abc"), ("empty", lambda: ""), ("four parts", lambda: "a.b.c.d")])
def test_bad_tokens_are_rejected(env, name, make):
    with pytest.raises(A.AppleError):
        verify(make())


def test_audience_list_and_key_rotation_refetch(env):
    assert verify(token(claims("n", aud=["x", AUD])))                       # aud may be a list
    A._jwks.update(keys=[jwk(OTHER, "OLD")], at=time.time(), refetch_at=0.0)   # cache holds old keys: unknown kid triggers ONE refetch
    assert verify(token(claims("n")))["sub"]
    A._jwks.update(keys=[jwk(OTHER, "OLD")], at=time.time(), refetch_at=time.time())   # but not again within 5 minutes
    with pytest.raises(A.AppleError):
        verify(token(claims("n")))


def test_apple_keys_unreachable_fails_closed(env):
    A._jwks.update(keys=None, at=0.0, refetch_at=0.0)
    def boom(): raise OSError("offline")
    with pytest.raises(A.AppleError):
        A.verify_identity_token(token(claims("n")), AUD, fetcher=boom)


def test_rsa_check_rejects_short_modulus_and_bad_lengths():
    assert A.rsa_verify_pkcs1_sha256(3233, 17, b"m", b"\x00" * 2) is False           # toy key
    assert A.rsa_verify_pkcs1_sha256(KEY.public_key().public_numbers().n, 65537, b"m", b"short") is False


# ---------------------------------------------------------------- nonces
def test_nonce_is_single_use_and_must_match(env):
    raw = A.issue_nonce()
    h = A.check_nonce(raw, claims(raw))
    with pytest.raises(A.AppleError):
        A.check_nonce(raw, claims("something else"))
    assert A.consume_nonce(h) is True and A.consume_nonce(h) is False
    with pytest.raises(A.AppleError):
        A.check_nonce(raw, claims(raw))                                       # replay
    with pytest.raises(A.AppleError):
        A.check_nonce("never issued", claims("never issued"))


def test_expired_nonce_is_refused(env, monkeypatch):
    raw = A.issue_nonce()
    with auth.acct() as c:
        c.execute("UPDATE apple_nonces SET expires=?", (time.time() - 1,))
    with pytest.raises(A.AppleError):
        A.check_nonce(raw, claims(raw))


# ---------------------------------------------------------------- endpoints
def signin(raw, first="Ana", **kw):
    return A.sign_in(A.AppleIn(identity_token=token(claims(raw, **kw)), nonce=raw, first_name=first), Req(), Resp())


def test_new_apple_user_is_created_with_name_and_needs_age(env):
    raw = A.issue_nonce(); r = Resp(); out = A.sign_in(A.AppleIn(identity_token=token(claims(raw)), nonce=raw, first_name=" Ana "), Req(), r)
    assert out["display_name"] == "Ana" and out["email"] == "ana@example.com" and out["age_needed"] is True
    assert users().execute("SELECT COUNT(*) FROM apple_identities").fetchone()[0] == 1
    u = users().execute("SELECT * FROM users").fetchone(); assert u["pw_hash"] and u["age_band"] is None


def test_first_name_is_required_and_nonce_survives_the_retry(env):
    raw = A.issue_nonce(); body = A.AppleIn(identity_token=token(claims(raw)), nonce=raw, first_name="")
    r = A.sign_in(body, Req(), Resp())
    assert getattr(r, "status_code", None) == 428 or r.kwargs.get("status_code") == 428
    assert users().execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0
    body.first_name = "Ana"; assert A.sign_in(body, Req(), Resp())["display_name"] == "Ana"       # same token + nonce, second try


def test_token_cannot_be_replayed_after_success(env):
    raw = A.issue_nonce(); signin(raw)
    with pytest.raises(handler_harness.HTTPException) as e:
        signin(raw)
    assert e.value.status_code == 401


def test_returning_apple_user_signs_into_the_same_account(env):
    r1 = A.issue_nonce(); a = signin(r1); r2 = A.issue_nonce(); b = signin(r2, first="")
    assert a["id"] == b["id"] and users().execute("SELECT COUNT(*) FROM users").fetchone()[0] == 1


def test_apple_email_matching_a_password_account_is_not_auto_linked(env):
    auth.register(auth.Register(email="ana@example.com", password="correct horse battery 91", age_band="18_plus", display_name="Real"), Req(), Resp())
    raw = A.issue_nonce()
    with pytest.raises(handler_harness.HTTPException) as e:
        signin(raw)
    assert e.value.status_code == 409 and users().execute("SELECT COUNT(*) FROM apple_identities").fetchone()[0] == 0


def test_missing_email_still_creates_an_account_with_an_undeliverable_address(env):
    raw = A.issue_nonce(); c = claims(raw); c.pop("email")
    out = A.sign_in(A.AppleIn(identity_token=token(c), nonce=raw, first_name="Ana"), Req(), Resp())
    assert out["email"].endswith("@users.oftly.invalid")


def test_invite_code_still_applies(env, monkeypatch):
    monkeypatch.setenv("OFTLY_INVITE_CODES", "beta1")
    raw = A.issue_nonce()
    with pytest.raises(handler_harness.HTTPException) as e:
        signin(raw)
    assert e.value.status_code == 403
    raw = A.issue_nonce()
    assert A.sign_in(A.AppleIn(identity_token=token(claims(raw)), nonce=raw, first_name="Ana", invite="beta1"), Req(), Resp())["display_name"] == "Ana"


def test_disabled_by_default(env, monkeypatch):
    monkeypatch.delenv("OFTLY_APPLE_SIGNIN")
    with pytest.raises(handler_harness.HTTPException) as e:
        A.nonce(Req())
    assert e.value.status_code == 404
    assert auth.public_config()["apple_signin"] is False


def make_user():
    raw = A.issue_nonce(); out = signin(raw); return out["id"]


def test_link_to_signed_in_account_and_refuse_a_sub_owned_by_someone_else(env):
    me = auth.register(auth.Register(email="pw@example.com", password="correct horse battery 91", age_band="18_plus", display_name="Pat"), Req(), Resp())
    rq = Req(); rq.scope["oftly_user"] = {"id": me["id"]}
    raw = A.issue_nonce()
    assert A.link(A.AppleProof(identity_token=token(claims(raw, sub="sub-pat", email="pat@apple.example")), nonce=raw), rq) == {"linked": True}
    raw = A.issue_nonce(); other = Req(); other.scope["oftly_user"] = {"id": "someone-else"}
    with pytest.raises(handler_harness.HTTPException) as e:
        A.link(A.AppleProof(identity_token=token(claims(raw, sub="sub-pat")), nonce=raw), other)
    assert e.value.status_code == 409


def test_apple_account_can_be_deleted_without_a_password_and_only_by_its_owner(env):
    uid = make_user(); rq = Req(); rq.scope["oftly_user"] = {"id": uid}
    (config.data_dir() / "users" / uid).mkdir(parents=True, exist_ok=True) if hasattr(config, "data_dir") else None
    raw = A.issue_nonce()
    with pytest.raises(handler_harness.HTTPException) as e:                          # a different Apple identity may not delete it
        A.delete_with_apple(A.AppleProof(identity_token=token(claims(raw, sub="not-the-owner")), nonce=raw), rq, Resp())
    assert e.value.status_code == 403 and users().execute("SELECT COUNT(*) FROM users").fetchone()[0] == 1
    raw = A.issue_nonce()
    A.delete_with_apple(A.AppleProof(identity_token=token(claims(raw)), nonce=raw), rq, Resp())
    assert users().execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0 and users().execute("SELECT COUNT(*) FROM apple_identities").fetchone()[0] == 0
