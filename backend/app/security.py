"""Hardening for a local, unauthenticated, single-user API.

A web page on another site can make your browser talk to http://127.0.0.1:8000, and DNS rebinding can make an
attacker's hostname resolve to it. Without accounts these are the realistic attacks, so:
  * Host header must be loopback (or listed in OFTLY_ALLOWED_HOSTS)   -> blocks DNS rebinding
  * state-changing requests with a foreign Origin are refused           -> blocks cross-site form/fetch writes
  * strict response headers (CSP, nosniff, no framing, no referrer)
Authentication is in auth.py; this file is defence in depth, not a substitute. See docs/SECURITY_REPORT.md."""
from urllib.parse import urlparse

from . import config

from starlette.responses import PlainTextResponse

SAFE = {"GET", "HEAD", "OPTIONS"}
CSP = ("default-src 'self'; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; script-src 'self'; "
       "font-src 'self'; connect-src 'self'; object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'")
HEADERS = {"Content-Security-Policy": CSP, "X-Content-Type-Options": "nosniff", "Referrer-Policy": "no-referrer",
           "X-Frame-Options": "DENY", "Permissions-Policy": "geolocation=(), microphone=(), payment=(), camera=(self)", "Cross-Origin-Resource-Policy": "same-origin",
           "Cross-Origin-Opener-Policy": "same-origin", "Cache-Control": "no-store"}


def web_signin_hosts():
    """Third-party hosts a sign-in button needs, added to the policy ONLY when that provider is configured (otherwise the strict policy above stays as is)."""
    g = bool(str(config.env("GOOGLE_CLIENT_ID", "")).strip())
    a = bool(str(config.env("APPLE_SIGNIN", "")).strip() == "1" and str(config.env("APPLE_WEB_CLIENT_ID", "")).strip())
    return g, a


def headers_for_request():
    """The static security headers, relaxed only as far as an enabled web sign-in provider needs: its script and frame hosts, and
    Cross-Origin-Opener-Policy same-origin-allow-popups (the provider's popup must be able to report back)."""
    g, a = web_signin_hosts()
    if not (g or a):
        return HEADERS
    script, frame, connect, style = ["'self'"], [], ["'self'"], ["'self'", "'unsafe-inline'"]
    if g:
        script += ["https://accounts.google.com/gsi/client"]; frame += ["https://accounts.google.com/gsi/"]; connect += ["https://accounts.google.com/gsi/"]; style += ["https://accounts.google.com/gsi/style"]
    if a:
        script += ["https://appleid.cdn-apple.com"]; frame += ["https://appleid.apple.com"]; connect += ["https://appleid.apple.com"]
    csp = ("default-src 'self'; img-src 'self' data: blob:; style-src %s; script-src %s; font-src 'self'; connect-src %s; frame-src %s; "
           "object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'") % (" ".join(style), " ".join(script), " ".join(connect), " ".join(frame))
    return {**HEADERS, "Content-Security-Policy": csp, "Cross-Origin-Opener-Policy": "same-origin-allow-popups"}


STATIC_EXT = (".js", ".css", ".woff2", ".png", ".webmanifest", ".svg", ".ico")


def cache_policy(path, existing=None):
    """Cache-Control for a response. Everything private (API, pages, anything unknown) stays no-store. Public app files (scripts, styles, fonts, icons)
    use no-cache: the browser may keep them but must revalidate (ETag), so a new release is picked up at once and repeat visits cost a 304, not a download.
    Uploaded photos keep the app's own `private` header (they are one person's files) and are never shared-cacheable."""
    if path.startswith("/media/"):
        return existing or "private, max-age=3600"
    if not path.startswith("/api/") and path.lower().endswith(STATIC_EXT):
        return "no-cache"
    return "no-store"


def allowed_hosts():
    extra = [h.strip().lower() for h in str(config.env("ALLOWED_HOSTS", "")).split(",") if h.strip()]
    return {"127.0.0.1", "localhost", "[::1]", "::1", "testserver", *extra}


MAX_JSON, MAX_UPLOAD = 1_000_000, 10_000_000


class BodyLimit:
    """Refuses oversized or length-less request bodies before they are read (uploads 10 MB, everything else 1 MB)."""
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http" and scope["method"] in ("POST", "PUT", "PATCH", "DELETE"):
            h = {k.decode().lower(): v.decode("latin-1") for k, v in scope["headers"]}
            limit = MAX_UPLOAD if h.get("content-type", "").startswith("multipart/form-data") else MAX_JSON
            cl = h.get("content-length")
            if cl is None and "transfer-encoding" in h:
                return await PlainTextResponse("Length required", status_code=411)(scope, receive, send)
            if cl is not None and (not cl.isdigit() or int(cl) > limit):
                return await PlainTextResponse("Request too large", status_code=413)(scope, receive, send)
        await self.app(scope, receive, send)


class LocalGuard:
    """Pure-ASGI middleware (no buffering)."""
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        h = {k.decode().lower(): v.decode("latin-1") for k, v in scope["headers"]}
        host = h.get("host", "").lower()
        host = host.rsplit(":", 1)[0] if not host.endswith("]") and ":" in host else host
        if host not in allowed_hosts():
            return await PlainTextResponse("Unrecognised host", status_code=400)(scope, receive, send)
        origin = h.get("origin")
        if scope["method"] not in SAFE and origin and origin != "null":
            o = urlparse(origin)
            if (o.hostname or "").lower() not in allowed_hosts() or (o.netloc.lower() != h.get("host", "").lower()):
                return await PlainTextResponse("Cross-site request refused", status_code=403)(scope, receive, send)
        elif scope["method"] not in SAFE and origin == "null":
            return await PlainTextResponse("Cross-site request refused", status_code=403)(scope, receive, send)

        async def send_secure(msg):
            if msg["type"] == "http.response.start":
                path = scope.get("path", "")
                existing = next((v.decode() for k, v in msg["headers"] if k.decode().lower() == "cache-control"), None)
                hdrs = [(k, v) for k, v in msg["headers"] if k.decode().lower() not in {x.lower() for x in HEADERS}]
                if scope.get("scheme") == "https" or h.get("x-forwarded-proto") == "https":
                    hdrs.append((b"strict-transport-security", b"max-age=31536000; includeSubDomains"))
                for k, v in headers_for_request().items():
                    if k == "Cache-Control":
                        v = cache_policy(path, existing)
                    hdrs.append((k.lower().encode(), v.encode()))
                msg = {**msg, "headers": hdrs}
            await send(msg)
        await self.app(scope, receive, send_secure)
