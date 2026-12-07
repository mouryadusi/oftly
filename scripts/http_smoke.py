#!/usr/bin/env python3
"""Real HTTP smoke test against a RUNNING server (stdlib only). It creates two throwaway accounts, exercises auth, wardrobe CRUD, batch upload,
cross-account isolation and account deletion, and prints PASS/FAIL per check. It never touches existing accounts.

    python3 scripts/http_smoke.py http://127.0.0.1:8000                 # full run
    python3 scripts/http_smoke.py http://127.0.0.1:8000 --keep A.json   # leave account A in place and save its login, for the restart test
    python3 scripts/http_smoke.py http://127.0.0.1:8000 --verify A.json # after RESTARTING the server: A's session and wardrobe must survive; then A is deleted

Exit code 0 only if every check passed. NOT RUN in the sandbox that wrote it (no FastAPI/argon2 there)."""
import http.cookiejar, io, json, struct, sys, time, urllib.error, urllib.request, uuid, zlib

BASE = sys.argv[1].rstrip("/") if len(sys.argv) > 1 else ""
results = []


def check(name, ok, detail=""):
    results.append(ok); print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else f"   [{detail}]"), flush=True)


def png(w=64, h=64, rgb=(40, 70, 140)):
    raw = b"".join(b"\x00" + bytes(rgb) * w for _ in range(h))
    def ch(t, d): c = struct.pack(">I", len(d)) + t + d; return c + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
    return b"\x89PNG\r\n\x1a\n" + ch(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + ch(b"IDAT", zlib.compress(raw)) + ch(b"IEND", b"")


class Client:
    def __init__(self):
        self.jar = http.cookiejar.CookieJar()
        self.op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(self.jar))

    def csrf(self):
        return next((c.value for c in self.jar if c.name == "oftly_csrf"), "")

    def call(self, method, path, body=None, raw=None, ctype=None, headers=None):
        data, h = raw, {"Origin": BASE, **(headers or {})}
        if body is not None:
            data, h["Content-Type"] = json.dumps(body).encode(), "application/json"
        if ctype: h["Content-Type"] = ctype
        if method not in ("GET", "HEAD") and self.csrf(): h["X-CSRF-Token"] = self.csrf()
        req = urllib.request.Request(BASE + path, data=data, method=method, headers=h)
        try:
            with self.op.open(req, timeout=60) as r:
                b = r.read(); return r.status, (json.loads(b) if b[:1] in (b"{", b"[") else b), r.headers
        except urllib.error.HTTPError as e:
            b = e.read()
            try: return e.code, json.loads(b), e.headers
            except Exception: return e.code, b, e.headers


def multipart(files):
    bd = uuid.uuid4().hex; out = b""
    for name, data in files:
        out += f'--{bd}\r\nContent-Disposition: form-data; name="files"; filename="{name}"\r\nContent-Type: image/png\r\n\r\n'.encode() + data + b"\r\n"
    return out + f"--{bd}--\r\n".encode(), f"multipart/form-data; boundary={bd}"


def register(c, tag):
    email, pw = f"smoke-{tag}-{uuid.uuid4().hex[:8]}@example.invalid", "Smoke-test-pass-" + uuid.uuid4().hex[:6]
    s, b, _ = c.call("POST", "/api/auth/register", {"email": email, "password": pw, "display_name": "Smoke", "age_band": "18_plus"})
    return s, email, pw


def main():
    if not BASE: print(__doc__); return 2
    keep = sys.argv[sys.argv.index("--keep") + 1] if "--keep" in sys.argv else None
    verify = sys.argv[sys.argv.index("--verify") + 1] if "--verify" in sys.argv else None
    if verify:
        saved = json.load(open(verify)); a = Client()
        s, _, _ = a.call("POST", "/api/auth/login", {"email": saved["email"], "password": saved["password"]})
        check("login after server restart", s == 200, s)
        s, items, _ = a.call("GET", "/api/items")
        check("wardrobe survived the restart", s == 200 and any(i["name"] == "Persist test shirt" for i in items.get("items", [])), s)
        s, _, _ = a.call("DELETE", "/api/auth/account", {"password": saved["password"]}); check("account deletion", s in (200, 204), s)
        return 0 if all(results) else 1
    s, b, _ = Client().call("GET", "/api/health"); check("health", s == 200, s)
    anon = Client()
    for p in ("/api/items", "/api/outfits", "/api/collections", "/api/insights"):
        s, _, _ = anon.call("GET", p); check(f"unauthenticated {p} is refused", s == 401, s)
    a, b = Client(), Client()
    sa, ea, pa = register(a, "a"); check("register A", sa in (200, 201), sa)
    sb, eb, pb = register(b, "b"); check("register B", sb in (200, 201), sb)
    s, me, _ = a.call("GET", "/api/auth/me"); check("session works after register (/me)", s == 200, s)
    s, _, h = Client().call("POST", "/api/auth/login", {"email": ea, "password": "wrong-password-123"})
    check("wrong password -> 401 tagged 'rejected'", s == 401 and h.get("X-OFTLY-Auth") == "rejected", (s, h.get("X-OFTLY-Auth")))
    cats = a.call("GET", "/api/categories")[1]; cat = (cats[0]["id"] if isinstance(cats, list) and cats else "shirts")
    s, it, _ = a.call("POST", "/api/items", {"name": "Persist test shirt", "category": cat, "primary_color": "blue"}); check("add garment", s == 201, (s, it))
    iid = it.get("id") if isinstance(it, dict) else None
    s, _, _ = a.call("PATCH", f"/api/items/{iid}", {"name": "Persist test shirt", "brand": "Smoke"}); check("edit garment", s == 200, s)
    s, got, _ = a.call("GET", f"/api/items/{iid}"); check("edit persisted", s == 200 and got.get("brand") == "Smoke", s)
    s, _, _ = b.call("GET", f"/api/items/{iid}"); check("account B cannot read A's garment", s in (403, 404), s)
    s, _, _ = b.call("PATCH", f"/api/items/{iid}", {"name": "hijack"}); check("account B cannot edit A's garment", s in (403, 404), s)
    s, _, _ = b.call("DELETE", f"/api/items/{iid}"); check("account B cannot delete A's garment", s in (403, 404), s)
    body, ct = multipart([("a.png", png(rgb=(20, 40, 120))), ("b.png", png(rgb=(120, 40, 20)))])
    s, jb, _ = a.call("POST", "/api/extract/jobs", raw=body, ctype=ct); check("batch upload accepted (202)", s == 202, (s, jb))
    jid = jb.get("job_id") if isinstance(jb, dict) else None
    st = {}
    for _ in range(90):
        s, st, _ = a.call("GET", f"/api/extract/jobs/{jid}")
        if isinstance(st, dict) and st.get("status") in ("done", "failed", "cancelled"): break
        time.sleep(1)
    check("batch job finishes", isinstance(st, dict) and st.get("status") in ("done", "failed"), st if not isinstance(st, dict) else st.get("status"))
    s, lst, _ = a.call("GET", "/api/items"); n = len(lst.get("items", []))
    check("recognition saved nothing to the closet by itself", n == 1, n)
    s, _, _ = b.call("GET", f"/api/extract/jobs/{jid}"); check("account B cannot read A's job", s == 404, s)
    s, _, _ = a.call("POST", "/api/collections", {"name": "Smoke collection"}); check("create collection", s in (200, 201), s)
    s, _, _ = a.call("GET", "/api/outfits/generate"); check("outfit generation responds", s == 200, s)
    s, _, _ = a.call("POST", "/api/auth/logout"); check("logout", s in (200, 204), s)
    s, _, _ = a.call("GET", "/api/items"); check("session is dead after logout", s == 401, s)
    if keep:
        json.dump({"email": ea, "password": pa}, open(keep, "w")); a.call("POST", "/api/auth/login", {"email": ea, "password": pa})
        print(f"kept account A; restart the server then run with --verify {keep}")
    else:
        a.call("POST", "/api/auth/login", {"email": ea, "password": pa})
        s, _, _ = a.call("DELETE", "/api/auth/account", {"password": pa}); check("delete account A", s in (200, 204), s)
        s, _, _ = Client().call("POST", "/api/auth/login", {"email": ea, "password": pa}); check("deleted account cannot log in", s == 401, s)
    s, _, _ = b.call("DELETE", "/api/auth/account", {"password": pb}); check("delete account B", s in (200, 204), s)
    print(f"\n{sum(results)}/{len(results)} passed"); return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main())
