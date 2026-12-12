"""Sign in with Apple, native iOS flow. Server side verification of the identity token the phone gets from Apple.

What is verified, in order: the token is three base64url parts with alg RS256 and a key id; the signature checks out against Apple's published public keys
(https://appleid.apple.com/auth/keys); issuer is https://appleid.apple.com; audience is THIS app's bundle id (OFTLY_APPLE_AUDIENCE, default com.mouryadusi.oftly);
the token has not expired; `sub` (Apple's stable user id) is present; and its nonce equals SHA-256 of a nonce THIS server issued, which is single-use (so a
captured token cannot be replayed). No secret is needed for this flow: only Apple's public keys and your bundle id. (Revoking Apple tokens when an account is deleted
and the web flow DO need your Apple private key; see docs/APPLE_SIGN_IN.md.)

Signature verification is implemented here with the standard library (RSASSA-PKCS1-v1_5 / SHA-256: the expected padded block is rebuilt and compared exactly) so the
server needs no extra package. It is covered by tests that sign with a real RSA key and try tampering, wrong keys, wrong algorithms and other claims.

Account rules: an Apple identity (`sub`) maps to one OFTLY account. A new identity creates an account (first name required; age is confirmed by the app's existing age screen).
An Apple email that already belongs to a password account is NEVER auto-linked (anyone can register someone else's address without proof); the person signs in with the
password and links Apple from inside the app, which proves they own both."""
import base64
import hashlib
import hmac
import json
import secrets
import time
import urllib.request
import uuid

from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from . import auth, config, db

ISSUER = "https://appleid.apple.com"
JWKS_URL = "https://appleid.apple.com/auth/keys"
NONCE_TTL = 600
LEEWAY = 60
router = APIRouter(prefix="/api/auth/apple")

# DER prefix of DigestInfo for SHA-256 (RFC 8017, section 9.2)
_SHA256_PREFIX = bytes.fromhex("3031300d060960864801650304020105000420")


class AppleError(Exception):
    """A token that must not be trusted. The message is for the audit log only; the person is told a generic sentence."""


def _b64(s: str) -> bytes:
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def rsa_verify_pkcs1_sha256(n: int, e: int, message: bytes, signature: bytes) -> bool:
    k = (n.bit_length() + 7) // 8
    if len(signature) != k or e < 3 or e % 2 == 0 or n < (1 << 1000):
        return False
    s = int.from_bytes(signature, "big")
    if s >= n:
        return False
    em = pow(s, e, n).to_bytes(k, "big")
    t = _SHA256_PREFIX + hashlib.sha256(message).digest()
    expected = b"\x00\x01" + b"\xff" * (k - len(t) - 3) + b"\x00" + t
    return hmac.compare_digest(em, expected)


_jwks = {"keys": None, "at": 0.0, "refetch_at": 0.0}


def fetch_jwks():
    with urllib.request.urlopen(JWKS_URL, timeout=10) as r:           # fixed address: nothing from the request decides where this goes
        return json.loads(r.read())["keys"]


def _key_for(kid, fetcher, now):
    fresh = _jwks["keys"] is not None and now - _jwks["at"] < 3600
    if not fresh:
        _jwks.update(keys=fetcher(), at=now)
    hit = next((k for k in _jwks["keys"] if k.get("kid") == kid and k.get("kty") == "RSA"), None)
    if hit is None and now - _jwks["refetch_at"] > 300:               # Apple rotated keys: look once more, but never let a stranger make us refetch on every call
        _jwks.update(keys=fetcher(), at=now, refetch_at=now)
        hit = next((k for k in _jwks["keys"] if k.get("kid") == kid and k.get("kty") == "RSA"), None)
    return hit


def verify_identity_token(token: str, audience: str, fetcher=fetch_jwks, now=None) -> dict:
    """-> claims. Raises AppleError for anything that is not a valid, current Apple token for this app. The nonce is checked by the caller."""
    now = time.time() if now is None else now
    try:
        h64, p64, s64 = token.split(".")
        header, claims = json.loads(_b64(h64)), json.loads(_b64(p64))
        sig = _b64(s64)
    except Exception:
        raise AppleError("malformed token")
    if header.get("alg") != "RS256" or not header.get("kid"):
        raise AppleError("unexpected algorithm or missing key id")
    try:
        jwk = _key_for(header["kid"], fetcher, now)
    except Exception as e:
        raise AppleError(f"could not obtain Apple's keys ({type(e).__name__})")
    if not jwk:
        raise AppleError("unknown signing key")
    try:
        n, e = int.from_bytes(_b64(jwk["n"]), "big"), int.from_bytes(_b64(jwk["e"]), "big")
    except Exception:
        raise AppleError("bad key")
    if not rsa_verify_pkcs1_sha256(n, e, f"{h64}.{p64}".encode(), sig):
        raise AppleError("bad signature")
    if claims.get("iss") != ISSUER:
        raise AppleError("wrong issuer")
    aud = claims.get("aud")
    wanted = [audience] if isinstance(audience, str) else list(audience)          # the app's bundle id, plus the web Services ID when the web button is configured
    got = aud if isinstance(aud, list) else [aud]
    if not any(a in wanted for a in got):
        raise AppleError("wrong audience")
    if not isinstance(claims.get("exp"), (int, float)) or claims["exp"] < now - LEEWAY:
        raise AppleError("expired")
    if isinstance(claims.get("iat"), (int, float)) and claims["iat"] > now + LEEWAY:
        raise AppleError("issued in the future")
    if not isinstance(claims.get("sub"), str) or not claims["sub"]:
        raise AppleError("no subject")
    return claims


def audience() -> list:
    """Accepted token audiences: OFTLY_APPLE_AUDIENCE (comma separated; default the iOS bundle id) plus OFTLY_APPLE_WEB_CLIENT_ID (the Services ID) when set."""
    auds = [a.strip() for a in str(config.env("APPLE_AUDIENCE", "com.mouryadusi.oftly")).split(",") if a.strip()]
    web = web_client_id()
    return auds + ([web] if web and web not in auds else [])


def web_client_id() -> str:
    return str(config.env("APPLE_WEB_CLIENT_ID", "")).strip()


def web_redirect() -> str:
    """The https return URL registered with Apple for the Services ID. Apple's web popup requires one even when the popup is used."""
    return str(config.env("APPLE_WEB_REDIRECT", "")).strip()


def enabled() -> bool:
    return str(config.env("APPLE_SIGNIN", "")).strip() == "1"


def _need_enabled():
    if not enabled():
        raise HTTPException(404, "Sign in with Apple is not turned on for this server.")


# ---------------------------------------------------------------- nonces (single use, server issued)
def issue_nonce() -> str:
    raw = secrets.token_urlsafe(24); now = time.time()
    with auth.acct() as c:
        c.execute("DELETE FROM apple_nonces WHERE expires < ?", (now,))
        c.execute("INSERT INTO apple_nonces(h, expires) VALUES(?,?)", (hashlib.sha256(raw.encode()).hexdigest(), now + NONCE_TTL))
    return raw


def check_nonce(raw: str, claims: dict) -> str:
    """The claim must be SHA-256(raw) and raw must be one we issued and have not consumed. Returns the hash (consume it only when the sign-in succeeds)."""
    h = hashlib.sha256(raw.encode()).hexdigest()
    got = claims.get("nonce")
    if not isinstance(got, str) or not hmac.compare_digest(got, h):
        raise AppleError("nonce mismatch")
    with auth.acct() as c:
        row = c.execute("SELECT expires FROM apple_nonces WHERE h=?", (h,)).fetchone()
    if not row or row["expires"] < time.time():
        raise AppleError("nonce unknown, used or expired")
    return h


def consume_nonce(h: str) -> bool:
    with auth.acct() as c:
        return c.execute("DELETE FROM apple_nonces WHERE h=?", (h,)).rowcount == 1


def _verified(body, request, event):
    ip = auth.client_ip(request)
    try:
        claims = verify_identity_token(body.identity_token, audience())
        return claims, check_nonce(body.nonce, claims)
    except AppleError as e:
        auth.audit(f"{event}_failed:{str(e)[:40]}", None, ip)
        raise HTTPException(401, "Apple sign-in could not be verified. Please try again.", headers={"X-OFTLY-Auth": "rejected"})


# ---------------------------------------------------------------- endpoints
class AppleIn(BaseModel):
    identity_token: str = Field(max_length=4096)
    nonce: str = Field(max_length=200)
    first_name: str = Field("", max_length=60)
    invite: str = Field("", max_length=100)


class AppleProof(BaseModel):
    identity_token: str = Field(max_length=4096)
    nonce: str = Field(max_length=200)


@router.get("/nonce")
def nonce(request: Request):
    _need_enabled()
    auth.throttle(f"apple-nonce:{auth.client_ip(request)}", 30, 600)
    return {"nonce": issue_nonce()}


@router.post("")
def sign_in(body: AppleIn, request: Request, response: Response):
    _need_enabled()
    ip = auth.client_ip(request)
    auth.throttle(f"apple:ip:{ip}", 20, 600)
    claims, nh = _verified(body, request, "apple_signin")
    sub = claims["sub"]
    with auth.acct() as c:
        row = c.execute("SELECT u.* FROM apple_identities a JOIN users u ON u.id=a.user_id WHERE a.sub=?", (sub,)).fetchone()
    if row:                                                                           # returning person
        consume_nonce(nh)
        with auth.acct() as c:
            c.execute("UPDATE users SET last_login=? WHERE id=?", (time.time(), row["id"]))
        auth.set_cookies(response, request, auth.create_session(row["id"], request.headers.get("user-agent", "")))
        auth.audit("apple_login", row["id"], ip)
        return auth.public_user(row)
    # a new identity
    if not auth.invite_ok(body.invite):
        auth.audit("register_bad_invite", None, ip)
        raise HTTPException(403, "A valid invite code is required during the private beta.")
    email_claim = claims.get("email")
    email = auth.norm_email(email_claim) if isinstance(email_claim, str) and email_claim else None
    with auth.acct() as c:
        if email and c.execute("SELECT 1 FROM users WHERE email=?", (email,)).fetchone():
            raise HTTPException(409, "An account with this email already exists. Sign in with your password, then link Apple from Settings.")
    name = " ".join(body.first_name.split())
    if not name or any(ord(ch) < 32 for ch in name):                                  # the nonce is NOT consumed: the app asks for the name and sends the same token again
        return JSONResponse({"detail": "Please enter your first name.", "code": "first_name_required"}, status_code=428)
    if not email:                                                                      # Apple only sends the address the first time; ".invalid" can never receive mail
        email = f"apple.{hashlib.sha256(sub.encode()).hexdigest()[:20]}@users.oftly.invalid"
    uid = uuid.uuid4().hex
    try:
        with auth.acct() as c:
            c.execute("INSERT INTO users(id,email,pw_hash,display_name,created_at,age_band) VALUES(?,?,?,?,?,NULL)",
                      (uid, email, auth._ph.hash(secrets.token_urlsafe(32)), name, time.time()))     # nobody knows this password: Apple is the only way in until they set one
            c.execute("INSERT INTO apple_identities(sub,user_id,created_at) VALUES(?,?,?)", (sub, uid, time.time()))
    except Exception as e:
        if "UNIQUE" in str(e):
            raise HTTPException(409, "This Apple account is already registered. Please try again.")
        raise
    tok = config.set_user(uid)
    try:
        db.init_db()
        with db.conn() as c:
            c.execute("INSERT OR REPLACE INTO preferences(key,value) VALUES('preferred_name',?)", (json.dumps(name),))
    finally:
        config.reset_user(tok)
    consume_nonce(nh)
    auth.set_cookies(response, request, auth.create_session(uid, request.headers.get("user-agent", "")))
    auth.audit("apple_register", uid, ip)
    with auth.acct() as c:
        return auth.public_user(c.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone())


@router.post("/link")
def link(body: AppleProof, request: Request):
    """A signed-in person adds Apple to their existing account (proves they control both)."""
    _need_enabled()
    u = auth.need_user(request)
    auth.throttle(f"apple-link:{u['id']}", 10, 600)
    claims, nh = _verified(body, request, "apple_link")
    try:
        with auth.acct() as c:
            c.execute("INSERT INTO apple_identities(sub,user_id,created_at) VALUES(?,?,?)", (claims["sub"], u["id"], time.time()))
    except Exception as e:
        if "UNIQUE" in str(e) or "PRIMARY" in str(e):
            raise HTTPException(409, "This Apple account is already linked to an OFTLY account.")
        raise
    consume_nonce(nh)
    auth.audit("apple_linked", u["id"], auth.client_ip(request))
    return {"linked": True}


@router.post("/delete-account", status_code=204)
def delete_with_apple(body: AppleProof, request: Request, response: Response):
    """Account deletion for people who have no password: proves control of the linked Apple identity instead. Same erasure as the password route."""
    _need_enabled()
    u = auth.need_user(request)
    auth.throttle(f"apple-del:{u['id']}", 5, 900)
    claims, nh = _verified(body, request, "apple_delete")
    with auth.acct() as c:
        own = c.execute("SELECT 1 FROM apple_identities WHERE sub=? AND user_id=?", (claims["sub"], u["id"])).fetchone()
    if not own:
        raise HTTPException(403, "That Apple account is not linked to this OFTLY account.")
    consume_nonce(nh)
    auth.erase_account(u, request, response)
