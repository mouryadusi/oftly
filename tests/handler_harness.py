"""TEST-ONLY STAND-IN for FastAPI/argon2, used when the real packages cannot be installed (as in the sandbox where 2.0 was built).

It lets the route FUNCTIONS in app/main.py be imported and called directly, so their logic (SQL, validation, helper calls, error codes) executes for
real against a real per-account SQLite database. It does NOT test HTTP, routing, request parsing, CSRF, sessions, auth, rate limiting, middleware or
response serialisation. Those need the real server (`./scripts/test.sh`). Never use this to claim the HTTP API works."""
import sys
import types


class HTTPException(Exception):
    def __init__(self, status_code, detail=None, headers=None):
        super().__init__(detail); self.status_code, self.detail, self.headers = status_code, detail, headers


class _Dummy:
    def __init__(self, *a, **k): self.routes = {}
    def _deco(self, *a, **k):
        def wrap(fn):
            self.routes[(getattr(fn, "__name__", "?"))] = fn
            return fn
        return wrap
    def __getattr__(self, n): return self._deco
    def mount(self, *a, **k): pass


def install():
    if "fastapi" in sys.modules and getattr(sys.modules["fastapi"], "_stub", False):
        return
    fa = types.ModuleType("fastapi"); fa._stub = True
    fa.FastAPI = _Dummy; fa.APIRouter = _Dummy; fa.HTTPException = HTTPException
    fa.Body = lambda default=None, **k: default; fa.Query = lambda default=None, **k: default; fa.File = lambda *a, **k: None
    fa.UploadFile = type("UploadFile", (), {}); fa.Request = type("Request", (), {}); fa.Response = type("Response", (), {}); fa.Depends = lambda *a, **k: None
    fa.Form = lambda default=None, **k: default; fa.Cookie = lambda default=None, **k: default; fa.Header = lambda default=None, **k: default
    sys.modules["fastapi"] = fa
    for name, attrs in {"fastapi.responses": ["FileResponse", "Response", "JSONResponse", "HTMLResponse", "RedirectResponse", "PlainTextResponse", "StreamingResponse"],
                        "fastapi.staticfiles": ["StaticFiles"], "fastapi.middleware.cors": ["CORSMiddleware"], "fastapi.testclient": ["TestClient"]}.items():
        m = types.ModuleType(name)
        for a in attrs: setattr(m, a, type(a, (), {"__init__": lambda self, *x, **k: (setattr(self, "args", x), setattr(self, "kwargs", k)) and None}))
        sys.modules[name] = m
    try:
        import argon2  # noqa: F401
    except ImportError:
        ar = types.ModuleType("argon2"); ex = types.ModuleType("argon2.exceptions")
        class PasswordHasher:
            def __init__(self, *a, **k): pass
            def hash(self, p): return "stub$" + p                      # NOT secure: test stand-in only
            def verify(self, h, p):
                if h != "stub$" + p: raise ex.VerifyMismatchError()
                return True
            def check_needs_rehash(self, h): return False
        ex.VerifyMismatchError = type("VerifyMismatchError", (Exception,), {}); ex.InvalidHashError = type("InvalidHashError", (Exception,), {}); ex.VerificationError = type("VerificationError", (Exception,), {})
        ar.PasswordHasher = PasswordHasher; ar.exceptions = ex; ar.low_level = types.ModuleType("argon2.low_level")
        sys.modules["argon2"], sys.modules["argon2.exceptions"], sys.modules["argon2.low_level"] = ar, ex, ar.low_level
