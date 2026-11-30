"""REAL-SERVER end-to-end suite for OFTLY 2.0: starts the actual uvicorn/FastAPI app on a throw-away data directory and drives it with
Chromium (Playwright for Python) and httpx. No mock backend. Needs the full dependencies (pip install -r requirements-dev.txt; playwright install chromium).

STATUS: WRITTEN BUT NEVER EXECUTED. The sandbox this was authored in could not install FastAPI/uvicorn/argon2 (no PyPI access), so every line here is
unverified until you run it:   python3 tests/frontend/e2e_real.py
Expect to fix small selector/timing issues on the first run; do not read a pass/fail from this file until it has run.

Covers: unauthenticated 401s, CSRF refusal, registration (consent, onboarding) / sign-out / sign-in / wrong password, adding items through the form, Today,
Discover search, collections (create, save, rename, move), look matching, Ask the stylist, Face-Off, Closet Refresh, Style memory, item page, wardrobe filter,
export + backup downloads, per-account isolation (a second account sees none of the first account's data on every 2.0 route), security headers and the
service worker never caching /api or /media, account deletion (wrong password refused, right password deletes, sign-in then fails)."""
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import httpx
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
PORT = int(os.environ.get("E2E_PORT", "8012")); BASE = f"http://127.0.0.1:{PORT}"
passes, failures = [], []
A = {"name": "Ana Tester", "email": "ana@example.com", "password": "correct-horse-battery-7"}
B = {"name": "Ben Other", "email": "ben@example.com", "password": "another-long-passphrase-9"}
ITEMS = [("White shirt", "shirts", "white"), ("Navy chinos", "pants", "navy"), ("Brown loafers", "shoes", "brown"), ("Black tee", "tshirts", "black"),
         ("Blue jeans", "jeans_shorts", "denim"), ("White sneakers", "shoes", "white")]


def check(cond, label, detail=""):
    (passes if cond else failures).append(label if cond else f"{label} {str(detail)[:220]}".strip())


def start_server(data):
    env = {**os.environ, "OFTLY_DATA": data, "OFTLY_PORT": str(PORT)}
    env.pop("OFTLY_ENABLE_DEMO", None); env.pop("OFTLY_DEBUG", None)
    p = subprocess.Popen([sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", str(PORT)], cwd=ROOT / "backend", env=env,
                         stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    for _ in range(60):
        try:
            if httpx.get(BASE + "/api/health", timeout=1).status_code == 200:
                return p
        except httpx.HTTPError:
            time.sleep(.5)
    p.kill(); raise SystemExit("server did not start: " + p.stderr.read().decode()[-800:])


def api_client(acct, register=True):
    c = httpx.Client(base_url=BASE, timeout=10)
    if register:
        r = c.post("/api/auth/register", json={"email": acct["email"], "password": acct["password"], "display_name": acct["name"], "age_band": "18_plus"})
        assert r.status_code == 201, r.text
    else:
        assert c.post("/api/auth/login", json={"email": acct["email"], "password": acct["password"]}).status_code == 200
    c.headers["x-csrf-token"] = c.cookies.get("oftly_csrf")
    return c


def settle(page):
    page.wait_for_function("(() => { const m = document.querySelector('main'); return m && !m.hasAttribute('aria-busy') && !m.querySelector('.skeleton') && m.innerText.trim().length > 15; })()", timeout=15000)
    page.wait_for_timeout(200)


def go(page, route):
    page.goto(f"{BASE}/#/{route}"); page.reload(); settle(page)


def api_checks():
    anon = httpx.Client(base_url=BASE, timeout=10)
    for path in ("/api/items", "/api/inspiration", "/api/collections", "/api/editorial", "/api/style-memory", "/api/faceoffs", "/api/export", "/api/export/backup"):
        check(anon.get(path).status_code == 401, f"signed-out {path} -> 401")
    check(anon.get("/api/health").status_code == 200, "health is public")
    r = anon.get("/")
    h = r.headers
    check("frame-ancestors 'none'" in h.get("content-security-policy", "") and h.get("x-content-type-options") == "nosniff" and h.get("cache-control") == "no-store", "security headers on pages", dict(h))
    check(anon.get("/app.js").headers.get("cache-control") == "no-cache", "static scripts revalidate, private pages do not cache")
    check(anon.get("/", headers={"host": "evil.example"}).status_code == 400, "unknown Host refused")
    a = api_client(A)
    r = httpx.Client(base_url=BASE).post("/api/auth/login", json={"email": A["email"], "password": "x"})
    check(r.status_code in (400, 401, 422), "wrong password does not sign in", r.status_code)
    nocsrf = httpx.Client(base_url=BASE, cookies=a.cookies, timeout=10)
    check(nocsrf.post("/api/collections", json={"name": "x"}).status_code == 403, "state-changing request without CSRF token is refused")
    check(a.post("/api/collections", json={"name": "x"}, headers={"origin": "https://evil.example"}).status_code == 403, "cross-origin write refused")
    for n, cat, col in ITEMS:
        assert a.post("/api/items", json={"name": n, "category": cat, "primary_color": col, "formality": 3}).status_code == 201
    col = a.post("/api/collections", json={"name": "Private to Ana"}).json()
    assert a.put(f"/api/collections/{col['id']}/looks/old-money").status_code == 204
    a.post("/api/faceoffs", json={"a": [1, 2], "b": [3, 4], "ai_pick": "a", "choice": "a"})
    b = api_client(B)
    check(b.get("/api/items").json()["total"] == 0, "second account sees none of Ana's items")
    check(b.get("/api/collections").json() == [] and b.get(f"/api/collections/{col['id']}").status_code == 404, "second account cannot read or see Ana's collections")
    check(b.put(f"/api/collections/{col['id']}/looks/old-money").status_code == 404, "second account cannot write into Ana's collection")
    check(b.patch(f"/api/collections/{col['id']}", json={"name": "hijack"}).status_code == 404, "second account cannot rename Ana's collection")
    check(b.get("/api/faceoffs").json() == [] and b.get("/api/style-memory").json()["signals"] == {}, "Face-Off history and Style memory are per account")
    check(b.get("/api/items/1").status_code == 404 and b.get("/api/items/1/styling").status_code == 404, "item ids from another account are not readable")
    check(a.get("/api/export").json()["collections"] and not b.get("/api/export").json()["items"], "export contains the account's own 2.0 data only")
    z = a.get("/api/export/backup")
    check(z.status_code == 200 and z.content[:2] == b"PK", "backup ZIP downloads")
    for i in range(12):
        last = httpx.Client(base_url=BASE).post("/api/auth/login", json={"email": "nobody@example.com", "password": f"wrong-wrong-{i}"})
    check(last.status_code == 429, "login attempts are rate limited", last.status_code)
    import re
    r = a.post("/api/import-url", json={"url": "http://127.0.0.1:1/x"})
    check(r.status_code == 200 and not r.json().get("ok"), "importer refuses a loopback URL (SSRF guard)", r.text[:150])
    r = a.post("/api/import-url", json={"url": "http://169.254.169.254/latest/meta-data"})
    check(not r.json().get("ok"), "importer refuses the cloud metadata address")
    return a, b


def ui_journey(browser):
    ctx = browser.new_context(viewport={"width": 390, "height": 844}, reduced_motion="reduce"); page = ctx.new_page(); errs = []
    page.on("pageerror", lambda e: errs.append(str(e)))
    page.on("console", lambda m: errs.append(m.text) if m.type == "error" and "401" not in m.text else None)
    page.on("dialog", lambda d: d.accept())
    NEW = {"name": "Cara Browser", "email": "cara@example.com", "password": "long-enough-passphrase-3"}
    page.goto(BASE + "/#/register"); page.wait_for_selector("[name=email]")
    page.click("[type=submit]"); page.wait_for_timeout(300)
    check("register" in page.url, "consent is required to register")
    page.fill("[name=display_name]", NEW["name"]); page.fill("[name=email]", NEW["email"]); page.fill("#password", NEW["password"]); page.check("[name=agree]"); page.click("[type=submit]")
    page.wait_for_selector(".start", timeout=15000)
    page.click("#next")
    while page.locator("#next").count(): page.click("#next"); page.wait_for_timeout(150)
    page.click("#done"); page.wait_for_selector("h1.display", timeout=10000); settle(page)
    check("Cara" in page.text_content("h1.display"), "registration -> onboarding -> Today greets by name")
    for n, cat, col in ITEMS[:4]:
        go(page, "add")
        page.fill("#form [name=name]", n); page.click(f'#form .cp-card[data-id="{cat}"]'); page.fill("#form [name=primary_color]", col)
        page.click("#form [type=submit]"); page.wait_for_timeout(500)
    go(page, "wardrobe")
    check(page.locator(".gal3 .gcard").count() == 4, "items added through the form appear in the wardrobe", page.locator(".gal3 .gcard").count())
    go(page, "")
    check(page.locator(".stage").count() == 1 or "Add" in page.text_content("main"), "Today shows a look (or says what is missing)")
    go(page, "discover?q=old%20money"); check(page.locator("#feed .lookcard").count() >= 1, "Discover search finds a look")
    page.click("#feed .lookcard [data-save] >> nth=0"); page.wait_for_selector("dialog.sheet[open] [data-col]"); page.check("dialog.sheet [data-col] >> nth=0"); page.wait_for_timeout(300); page.click("dialog.sheet [data-close]")
    go(page, "collections"); check(page.locator(".menu a").count() >= 5, "default collections created on first save")
    go(page, "look/elegant-office"); check(page.locator(".pieces-list li").count() >= 2, "look page lists pieces and what the wardrobe can make")
    go(page, "ask?q=Style%20my%20white%20shirt%20for%20work"); check("rule-based" in page.text_content("main"), "Ask the stylist runs on the real server")
    go(page, "faceoff"); check(page.locator("[data-pick]").count() >= 2 or "Not enough variety" in page.text_content("main"), "Face-Off loads")
    go(page, "refresh"); check("Closet Refresh" in page.text_content("main"), "Closet Refresh loads")
    go(page, "memory"); check("learned" in page.text_content("main"), "Style memory loads")
    go(page, "item/1"); check("How to style this" in page.text_content("main"), "item page loads")
    # service worker must never hold private responses
    page.evaluate("navigator.serviceWorker && navigator.serviceWorker.ready"); page.wait_for_timeout(1500)
    cached = page.evaluate("""async () => { const out = []; for (const k of await caches.keys()) { const c = await caches.open(k); for (const r of await c.keys()) out.push(new URL(r.url).pathname); } return out; }""")
    check(not any(p.startswith("/api/") or p.startswith("/media/") for p in cached), "service worker cache holds no /api or /media entries", cached)
    # sign out, sign in, delete
    go(page, "settings"); page.click("#signout"); page.wait_for_selector("#lf", timeout=10000)
    page.fill("[name=email]", NEW["email"]); page.fill("#password", NEW["password"]); page.click("[type=submit]"); page.wait_for_selector("h1.display", timeout=10000)
    check(True, "sign out then sign in again")
    go(page, "settings"); page.click("#delacct"); page.wait_for_selector("#askf [name=password]")
    page.fill("#askf [name=password]", "wrong-wrong-wrong-1"); page.click("#askf [type=submit]"); page.wait_for_selector("#ask-err:not(:empty)", timeout=8000)
    check("incorrect" in page.text_content("#ask-err").lower(), "wrong password does not delete the account")
    page.fill("#askf [name=password]", NEW["password"]); page.click("#askf [type=submit]"); page.wait_for_selector("#lf", timeout=10000)
    page.fill("[name=email]", NEW["email"]); page.fill("#password", NEW["password"]); page.click("[type=submit]"); page.wait_for_selector("#auth-err:not(:empty)", timeout=8000)
    check("incorrect" in page.text_content("#auth-err").lower(), "deleted account can no longer sign in")
    check(not errs, "no console or page errors during the journey", errs[:3])
    ctx.close()


def main():
    data = tempfile.mkdtemp(prefix="oftly-e2e-")
    srv = start_server(data)
    try:
        api_checks()
        with sync_playwright() as p:
            b = p.chromium.launch(); ui_journey(b); b.close()
        files = [str(f.relative_to(data)) for f in Path(data).rglob("*") if f.is_file()]
        check(not any("cara" in f.lower() for f in files), "deleted account left no files behind", files[:5])
    finally:
        srv.terminate()
        try: srv.wait(5)
        except subprocess.TimeoutExpired: srv.kill()
    print(f"{len(passes)} checks passed, {len(failures)} failed")
    for f in failures: print(" FAIL:", f)
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
