"""Sign in with Google for the web app (Google Identity Services ID token).

The browser gets a signed ID token from Google; this module verifies it the same way the Apple flow does, with the standard library only: RS256 signature against
Google's published keys (https://www.googleapis.com/oauth2/v3/certs), issuer accounts.google.com, audience = THIS app's OAuth client id (OFTLY_GOOGLE_CLIENT_ID), not expired,
`sub` present, and a single-use server-issued nonce (the browser passes SHA-256 of the raw nonce to Google, so a captured token cannot be replayed).
Needs no secret: only the PUBLIC client id. Nothing here is turned on until OFTLY_GOOGLE_CLIENT_ID is set (see docs/WEB_SIGN_IN.md).

Account rules match Apple: one Google identity (`sub`) maps to one OFTLY account; a Google email is only used for a NEW account and only when Google says it is verified;
an email that already belongs to a password account is never auto-linked (the person signs in with the password and links Google from inside the app)."""
import hashlib
import json
import secrets
import time
import urllib.request
import uuid

from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from . import apple_signin as _a, auth, config, db

ISSUERS = ("https://accounts.google.com", "accounts.google.com")
JWKS_URL = "https://www.googleapis.com/oauth2/v3/certs"
LEEWAY = 60
router = APIRouter(prefix="/api/auth/google")
GoogleError = _a.AppleError
_jwks = {"keys": None, "at": 0.0, "refetch_at": 0.0}


def fetch_jwks():
    with urllib.request.urlopen(JWKS_URL, timeout=10) as r:           # fixed address: nothing from the request decides where this goes
        return json.loads(r.read())["keys"]


def _key_for(kid, fetcher, now):
    if not (_jwks["keys"] is not None and now - _jwks["at"] < 3600):
        _jwks.update(keys=fetcher(), at=now)
    hit = next((k for k in _jwks["keys"] if k.get("kid") == kid and k.get("kty") == "RSA"), None)
    if hit is None and now - _jwks["refetch_at"] > 300:
        _jwks.update(keys=fetcher(), at=now, refetch_at=now)
        hit = next((k for k in _jwks["keys"] if k.get("kid") == kid and k.get("kty") == "RSA"), None)
    return hit


def verify_id_token(token: str, client_id: str, fetcher=fetch_jwks, now=None) -> dict:
    """-> claims. Raises GoogleError for anything that is not a valid, current Google ID token for this client. The nonce is checked by the caller."""
    now = time.time() if now is None else now
    try:
        h64, p64, s64 = token.split(".")
        header, claims = json.loads(_a._b64(h64)), json.loads(_a._b64(p64))
        sig = _a._b64(s64)
    except Exception:
        raise GoogleError("malformed token")
    if header.get("alg") != "RS256" or not header.get("kid"):
        raise GoogleError("unexpected algorithm or missing key id")
    try:
        jwk = _key_for(header["kid"], fetcher, now)
    except Exception as e:
        raise GoogleError(f"could not obtain Google's keys ({type(e).__name__})")
    if not jwk:
        raise GoogleError("unknown signing key")
    try:
        n, e = int.from_bytes(_a._b64(jwk["n"]), "big"), int.from_bytes(_a._b64(jwk["e"]), "big")
    except Exception:
        raise GoogleError("bad key")
    if not _a.rsa_verify_pkcs1_sha256(n, e, f"{h64}.{p64}".encode(), sig):
        raise GoogleError("bad signature")
    if claims.get("iss") not in ISSUERS:
        raise GoogleError("wrong issuer")
    aud = claims.get("aud")
    if not client_id or not (aud == client_id or (isinstance(aud, list) and client_id in aud)):
        raise GoogleError("wrong audience")
    if not isinstance(claims.get("exp"), (int, float)) or claims["exp"] < now - LEEWAY:
        raise GoogleError("expired")
    if isinstance(claims.get("iat"), (int, float)) and claims["iat"] > now + LEEWAY:
        raise GoogleError("issued in the future")
    if not isinstance(claims.get("sub"), str) or not claims["sub"]:
        raise GoogleError("no subject")
    return claims


def client_id() -> str:
    return str(config.env("GOOGLE_CLIENT_ID", "")).strip()


def enabled() -> bool:
    return bool(client_id())


def _need_enabled():
    if not enabled():
        raise HTTPException(404, "Sign in with Google is not turned on for this server.")


def _verified(body, request, event):
    ip = auth.client_ip(request)
    try:
        claims = verify_id_token(body.credential, client_id())
        return claims, _a.check_nonce(body.nonce, claims)          # the same single-use, server-issued nonce table as Apple
    except GoogleError as e:
        auth.audit(f"{event}_failed:{str(e)[:40]}", None, ip)
        raise HTTPException(401, "Google sign-in could not be verified. Please try again.", headers={"X-OFTLY-Auth": "rejected"})


class GoogleIn(BaseModel):
    credential: str = Field(max_length=4096)
    nonce: str = Field(max_length=200)
    first_name: str = Field("", max_length=60)
    invite: str = Field("", max_length=100)


class GoogleProof(BaseModel):
    credential: str = Field(max_length=4096)
    nonce: str = Field(max_length=200)


@router.get("/nonce")
def nonce(request: Request):
    _need_enabled()
    auth.throttle(f"google-nonce:{auth.client_ip(request)}", 30, 600)
    return {"nonce": _a.issue_nonce()}


@router.post("")
def sign_in(body: GoogleIn, request: Request, response: Response):
    _need_enabled()
    ip = auth.client_ip(request)
    auth.throttle(f"google:ip:{ip}", 20, 600)
    claims, nh = _verified(body, request, "google_signin")
    sub = claims["sub"]
    with auth.acct() as c:
        row = c.execute("SELECT u.* FROM google_identities g JOIN users u ON u.id=g.user_id WHERE g.sub=?", (sub,)).fetchone()
    if row:
        _a.consume_nonce(nh)
        with auth.acct() as c:
            c.execute("UPDATE users SET last_login=? WHERE id=?", (time.time(), row["id"]))
        auth.set_cookies(response, request, auth.create_session(row["id"], request.headers.get("user-agent", "")))
        auth.audit("google_login", row["id"], ip)
        return auth.public_user(row)
    if not auth.invite_ok(body.invite):
        auth.audit("register_bad_invite", None, ip)
        raise HTTPException(403, "A valid invite code is required during the private beta.")
    email_claim = claims.get("email")
    verified = claims.get("email_verified") in (True, "true")
    email = auth.norm_email(email_claim) if verified and isinstance(email_claim, str) and email_claim else None
    with auth.acct() as c:
        if email and c.execute("SELECT 1 FROM users WHERE email=?", (email,)).fetchone():
            raise HTTPException(409, "An account with this email already exists. Sign in with your password, then link Google from Settings.")
    name = " ".join((body.first_name or str(claims.get("given_name") or "")).split())
    if not name or any(ord(ch) < 32 for ch in name):
        return JSONResponse({"detail": "Please enter your first name.", "code": "first_name_required"}, status_code=428)
    if not email:
        email = f"google.{hashlib.sha256(sub.encode()).hexdigest()[:20]}@users.oftly.invalid"
    uid = uuid.uuid4().hex
    try:
        with auth.acct() as c:
            c.execute("INSERT INTO users(id,email,pw_hash,display_name,created_at,age_band) VALUES(?,?,?,?,?,NULL)",
                      (uid, email, auth._ph.hash(secrets.token_urlsafe(32)), name, time.time()))
            c.execute("INSERT INTO google_identities(sub,user_id,created_at) VALUES(?,?,?)", (sub, uid, time.time()))
    except Exception as e:
        if "UNIQUE" in str(e):
            raise HTTPException(409, "This Google account is already registered. Please try again.")
        raise
    tok = config.set_user(uid)
    try:
        db.init_db()
        with db.conn() as c:
            c.execute("INSERT OR REPLACE INTO preferences(key,value) VALUES('preferred_name',?)", (json.dumps(name),))
    finally:
        config.reset_user(tok)
    _a.consume_nonce(nh)
    auth.set_cookies(response, request, auth.create_session(uid, request.headers.get("user-agent", "")))
    auth.audit("google_register", uid, ip)
    with auth.acct() as c:
        return auth.public_user(c.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone())


@router.post("/link")
def link(body: GoogleProof, request: Request):
    _need_enabled()
    u = auth.need_user(request)
    auth.throttle(f"google-link:{u['id']}", 10, 600)
    claims, nh = _verified(body, request, "google_link")
    try:
        with auth.acct() as c:
            c.execute("INSERT INTO google_identities(sub,user_id,created_at) VALUES(?,?,?)", (claims["sub"], u["id"], time.time()))
    except Exception as e:
        if "UNIQUE" in str(e) or "PRIMARY" in str(e):
            raise HTTPException(409, "This Google account is already linked to an OFTLY account.")
        raise
    _a.consume_nonce(nh)
    auth.audit("google_linked", u["id"], auth.client_ip(request))
    return {"linked": True}


@router.post("/delete-account", status_code=204)
def delete_with_google(body: GoogleProof, request: Request, response: Response):
    """Deletion for people with no password: proves control of the linked Google identity instead. Same erasure as the password route."""
    _need_enabled()
    u = auth.need_user(request)
    auth.throttle(f"google-del:{u['id']}", 5, 900)
    claims, nh = _verified(body, request, "google_delete")
    with auth.acct() as c:
        own = c.execute("SELECT 1 FROM google_identities WHERE sub=? AND user_id=?", (claims["sub"], u["id"])).fetchone()
    if not own:
        raise HTTPException(403, "That Google account is not linked to this OFTLY account.")
    _a.consume_nonce(nh)
    auth.erase_account(u, request, response)
