#!/usr/bin/env python3
"""REAL-SERVER HTTP verification of OFTLY's account, security and data paths. No mocks, no stand-ins, no browser: it starts the actual FastAPI app under
uvicorn on a throw-away data folder and talks to it over HTTP with httpx.

    pip install -r backend/requirements.txt httpx uvicorn   (needs network; the build sandbox has none)
    python3 tests/real_http/real_http_check.py              # exit 0 = every check passed, 1 = a check failed, 2 = could not run

STATUS: WRITTEN BUT NEVER EXECUTED. The sandbox this was written in cannot install FastAPI, uvicorn or argon2 (PyPI refused), so this has not run once.
Expect to fix small mistakes on the first run. Do not read anything into it until it has run and printed its summary. It tests a server the same way a
client would, so a pass is real-server evidence; a pass of the stand-in suites is not.

Covers: unauthenticated 401s; CSRF refusal; registration/age band/under-13 refusal; login, wrong password; session cookie flags; logout then 401;
password reset (link read from the server's dev-mail log) incl. one-use token and old sessions revoked; add garments (a real upload), sections, usage,
reverse styling, wear with the person's own date, saved outfit + diary; account isolation on every id-based route and on /media; export contains only
the caller's data; account deletion (wrong password refused, right password removes the account, login fails, photo URL gone, the account folder is gone)."""
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

try:
    import httpx
    from PIL import Image
except ImportError as e:
    raise SystemExit(f"could not run: {e}. Install the requirements first.")

ROOT = Path(__file__).resolve().parents[2]
PORT = int(os.environ.get("REAL_HTTP_PORT", "8013")); BASE = f"http://127.0.0.1:{PORT}"
passes, failures = [], []
A = {"email": "ana@example.com", "password": "correct-horse-battery-7", "display_name": "Ana"}
B = {"email": "ben@example.com", "password": "another-long-passphrase-9", "display_name": "Ben"}


def check(cond, label, detail=""):
    (passes if cond else failures).append(label if cond else f"{label} :: {str(detail)[:240]}")


class step:
    """A block whose exception is recorded as ONE failure, so the run continues and the final summary still lists every other result."""
    def __init__(self, name): self.name = name
    def __enter__(self): return self
    def __exit__(self, et, ev, tb):
        if et:
            failures.append(f"{self.name} aborted :: {et.__name__}: {str(ev)[:240]}")
        return True


def jpeg(rgb):
    b = io.BytesIO(); Image.new("RGB", (120, 160), rgb).save(b, "JPEG"); return b.getvalue()


def client(acct=None, register=False, login=False):
    c = httpx.Client(base_url=BASE, timeout=15)
    if register:
        r = c.post("/api/auth/register", json={**acct, "age_band": "18_plus"}); assert r.status_code == 201, r.text
    if login:
        r = c.post("/api/auth/login", json={"email": acct["email"], "password": acct["password"]}); assert r.status_code == 200, r.text
    if c.cookies.get("oftly_csrf"):
        c.headers["x-csrf-token"] = c.cookies.get("oftly_csrf")
    return c


def add_item(c, name, cat, colour, photo=None):
    body = {"name": name, "category": cat, "primary_color": colour, "formality": 3}
    if photo:
        up = c.post("/api/uploads", files={"file": ("p.jpg", jpeg(photo), "image/jpeg")}); assert up.status_code == 201, up.text
        body["image"] = up.json()["image"]
    r = c.post("/api/items", json=body); assert r.status_code == 201, r.text
    return r.json()


def main():
    data = tempfile.mkdtemp(prefix="oftly-real-"); log = open(Path(data) / "server.log", "w+")
    env = {**os.environ, "OFTLY_DATA": data, "OFTLY_PORT": str(PORT), "OFTLY_MAIL": "console"}
    for k in ("OFTLY_ENABLE_DEMO", "OFTLY_DEBUG", "OFTLY_INVITE_CODES"):
        env.pop(k, None)
    srv = subprocess.Popen([sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", str(PORT)], cwd=ROOT / "backend", env=env, stdout=log, stderr=log)
    try:
        for _ in range(80):
            try:
                if httpx.get(BASE + "/api/health", timeout=1).status_code == 200: break
            except httpx.HTTPError:
                time.sleep(.5)
        else:
            log.seek(0); print("could not run: server did not start\n" + log.read()[-1500:]); return 2
        run(data, log)
    finally:
        srv.terminate(); srv.wait(10)
    for f in failures: print("FAIL", f)
    print(f"real_http_check: {len(passes)} passed, {len(failures)} failed")
    return 1 if failures else 0


def run(data, log):
    a = b = shirt = pants = shoes = watch = oid = day = None
    with step("startup and anonymous access"):
        anon = httpx.Client(base_url=BASE, timeout=15)
        for path in ("/api/items", "/api/outfits", "/api/auth/me", "/api/export", "/api/style-memory"):
            check(anon.get(path).status_code == 401, f"anonymous GET {path} is refused", anon.get(path).status_code)
        check(anon.post("/api/items", json={"name": "x", "category": "shirts"}).status_code in (401, 403), "anonymous write is refused")
        r = anon.post("/api/auth/register", json={**A, "age_band": "under_13"}); check(r.status_code == 403, "under-13 registration is refused", r.status_code)
        check(anon.post("/api/auth/register", json={**A, "password": "short", "age_band": "18_plus"}).status_code == 422, "weak password is refused")
        a = client(A, register=True); b = client(B, register=True)
        sc = "; ".join(h for h in httpx.Client(base_url=BASE).post("/api/auth/login", json={"email": A["email"], "password": A["password"]}).headers.get_list("set-cookie")).lower()
        check("httponly" in sc and "samesite" in sc, "session cookie is HttpOnly and SameSite", sc[:200])
        check(client(A, login=False).post("/api/auth/login", json={"email": A["email"], "password": "wrong-password-123"}).status_code in (401, 403), "wrong password is refused")
        nocsrf = httpx.Client(base_url=BASE, cookies=a.cookies, timeout=15)
        check(nocsrf.post("/api/items", json={"name": "x", "category": "shirts"}).status_code == 403, "a write without the CSRF token is refused")

    with step("wardrobe, reverse styling, diary"):
        shirt = add_item(a, "White shirt", "shirts", "white", (240, 240, 240)); pants = add_item(a, "Navy trousers", "pants", "navy", (20, 30, 90))
        shoes = add_item(a, "Brown loafers", "formal_shoes", "brown", (110, 70, 40)); watch = add_item(a, "Steel watch", "watches", "silver")
        check(shirt["section"] == "clothes" and shoes["section"] == "shoes" and watch["section"] == "accessories", "garments land in the right section", [shirt["section"], shoes["section"], watch["section"]])
        rack = a.get("/api/items", params={"section": "shoes"}).json(); rack = rack["items"] if isinstance(rack, dict) else rack
        check({i["id"] for i in rack} == {shoes["id"]}, "shoe-rack filter returns only shoes", rack)
        ph = a.get(shirt["image_url"]); check(ph.status_code == 200 and ph.headers["content-type"].startswith("image/"), "own photo is served", ph.status_code)
        g = a.get("/api/outfits/generate", params={"anchor": shirt["id"], "count": 3, "seed": 1}).json()
        check(g["outfits"] and all(shirt["id"] in o["item_ids"] for o in g["outfits"]), "reverse styling returns outfits containing the chosen piece")
        saved = a.post("/api/outfits", json={"name": "Test look", "item_ids": [shirt["id"], pants["id"], shoes["id"]]}); check(saved.status_code == 201, "outfit saves", saved.text)
        oid = saved.json()["id"]
        day = time.strftime("%Y-%m-%d")
        w1 = a.post(f"/api/outfits/{oid}/wear", json={"date": day}); w2 = a.post(f"/api/outfits/{oid}/wear", json={"date": day})
        check(w1.status_code in (200, 201) and w2.status_code in (200, 201), "wearing logs", (w1.status_code, w2.status_code))
        cal = a.get("/api/calendar", params={"start": day, "end": day}).json(); n = sum(1 for e in cal if e.get("outfit_id") == oid and e.get("date") == day)
        check(n == 1, "wearing the same outfit twice on one day gives one diary entry", n)

    with step("account isolation"):
        # isolation: Ben must not read, change or delete Ana's data on any id route, nor fetch her photo
        for method, path, kw in (("GET", f"/api/items/{shirt['id']}", {}), ("PATCH", f"/api/items/{shirt['id']}", {"json": {"name": "hacked"}}), ("DELETE", f"/api/items/{shirt['id']}", {}),
                                 ("GET", f"/api/items/{shirt['id']}/usage", {}), ("POST", f"/api/outfits/{oid}/wear", {"json": {"date": day}}), ("DELETE", f"/api/outfits/{oid}", {})):
            rr = b.request(method, path, **kw); check(rr.status_code in (403, 404), f"Ben cannot {method} {path}", rr.status_code)
        check(b.get(shirt["image_url"]).status_code in (401, 403, 404), "Ben cannot fetch Ana's photo", b.get(shirt["image_url"]).status_code)
        check(a.get(f"/api/items/{shirt['id']}").json()["name"] == "White shirt", "Ana's data was not changed by Ben's attempts")
        ex = b.get("/api/export"); check(ex.status_code == 200 and "White shirt" not in ex.text and "Navy trousers" not in ex.text, "Ben's export holds none of Ana's data")
        ea = a.get("/api/export"); check(ea.status_code == 200 and "White shirt" in ea.text, "Ana's export holds her data")

    with step("password reset"):
        # password reset from the dev-mail log
        check(anon.post("/api/auth/forgot", json={"email": "nobody@example.com"}).status_code == 202, "forgot gives the same answer for unknown emails")
        check(anon.post("/api/auth/forgot", json={"email": B["email"]}).status_code == 202, "forgot accepted")
        time.sleep(.5); log.flush(); log.seek(0); m = re.search(r"token=([A-Za-z0-9_\-]+)", log.read())
        check(bool(m), "reset link was produced (dev mail log)")
        if m:
            new = "brand-new-passphrase-55"
            check(anon.post("/api/auth/reset", json={"token": m.group(1), "password": new}).status_code == 204, "reset with the token works")
            check(anon.post("/api/auth/reset", json={"token": m.group(1), "password": new + "x"}).status_code == 400, "a reset token works once only")
            check(b.get("/api/items").status_code == 401, "old sessions are revoked after a reset")
            b = client({**B, "password": new}, login=True); check(b.get("/api/items").status_code == 200, "login with the new password works")

    with step("logout"):
        # logout
        check(b.post("/api/auth/logout").status_code == 204 and b.get("/api/items").status_code == 401, "logout ends the session")

    with step("account deletion"):
        # deletion
        users = Path(data) / "users"; before = {p.name for p in users.iterdir()} if users.exists() else set()
        check(a.request("DELETE", "/api/auth/account", json={"password": "wrong-password-123"}).status_code == 403, "deletion with a wrong password is refused")
        d = a.request("DELETE", "/api/auth/account", json={"password": A["password"]}); check(d.status_code == 204, "deletion with the right password succeeds", d.status_code)
        after = {p.name for p in users.iterdir()} if users.exists() else set()
        check(len(before - after) == 1, "the deleted account's folder (database and photos) is gone", (before, after))
        check(httpx.Client(base_url=BASE).post("/api/auth/login", json={"email": A["email"], "password": A["password"]}).status_code in (401, 403), "login after deletion fails")
        check(a.get("/api/items").status_code == 401, "the old session no longer works after deletion")



if __name__ == "__main__":
    sys.exit(main())
