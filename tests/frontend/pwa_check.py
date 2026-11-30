"""Real-browser check of the installable-web-app pieces: manifest, icons, service worker (offline shell) and its privacy rule.

Serves the real frontend/ folder over http://127.0.0.1 (a secure context for service workers) and drives headless Chromium.
Proves: the manifest and icons load; the service worker registers and takes control; with the network off the app's screens still
open (and say plainly it cannot reach the server); the cache holds ONLY app-shell files, never /api/ or /media/ responses;
non-GET requests are never intercepted. Does NOT prove anything about iOS Safari or Android install UI (needs real devices).
Usage: PLAYWRIGHT_BROWSERS_PATH=/opt/pw-browsers python3 tests/frontend/pwa_check.py
"""
import functools
import http.server
import json
import sys
import threading
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
passes, failures = [], []
HITS = []


def check(cond, label, detail=""):
    (passes if cond else failures).append(label if cond else f"{label} {detail}".strip())


class Handler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a, **k): pass

    def do_GET(self):
        HITS.append(("GET", self.path))
        if self.path.startswith("/api/"):                         # a stand-in API that returns private-looking data
            body = json.dumps({"secret": "wardrobe-private-data"}).encode()
            self.send_response(200); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body); return
        if self.path.startswith("/media/"):
            body = b"\xff\xd8\xff photo bytes"
            self.send_response(200); self.send_header("Content-Type", "image/jpeg"); self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body); return
        return super().do_GET()

    def do_POST(self):
        HITS.append(("POST", self.path)); self.send_response(204); self.end_headers()


def main():
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Handler, directory=str(ROOT / "frontend")))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_address[1]}"
    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(reduced_motion="reduce")
        page = ctx.new_page()
        errs = []
        page.on("pageerror", lambda e: errs.append(str(e)))

        # manifest + icons
        mf = json.loads(page.goto(base + "/manifest.webmanifest").text())
        check(mf["name"] == "OFTLY" and mf["display"] == "standalone" and mf["start_url"] == "/" and mf["scope"] == "/", "manifest: name, standalone display, start_url, scope")
        sizes = {(i["sizes"], i["purpose"]) for i in mf["icons"]}
        check({("192x192", "any"), ("512x512", "any"), ("512x512", "maskable")} <= sizes, "manifest: 192, 512 and maskable 512 icons declared")
        for i in mf["icons"]:
            r = page.request.get(base + i["src"])
            check(r.status == 200 and r.headers.get("content-type", "").startswith("image/png") and len(r.body()) > 500, f"manifest icon {i['src']} loads as a PNG")

        # register + control
        page.goto(base + "/")
        page.wait_for_function("navigator.serviceWorker && navigator.serviceWorker.ready", timeout=10000)
        page.evaluate("navigator.serviceWorker.ready.then(() => 1)")
        page.wait_for_function("navigator.serviceWorker.controller !== null || true")
        page.reload()
        page.wait_for_function("navigator.serviceWorker.controller !== null", timeout=10000)
        check(page.evaluate("navigator.serviceWorker.controller.scriptURL").endswith("/sw.js"), "service worker registers at /sw.js and controls the page")

        # online: touch the API, a photo and a POST so we can prove they are never cached
        page.evaluate("fetch('/api/items').then(r => r.json())"); page.evaluate("fetch('/media/abc.jpg').then(r => r.blob())")
        page.evaluate("fetch('/api/feedback', {method:'POST', body:'{}'})")
        page.wait_for_timeout(600)
        keys = page.evaluate("caches.keys()")
        check(keys == ["oftly-shell-v10"], "exactly one cache, the app shell", keys)
        urls = page.evaluate("caches.open('oftly-shell-v10').then(c => c.keys()).then(rs => rs.map(r => new URL(r.url).pathname))")
        check({"/", "/app.js", "/cats.js", "/pages.js", "/content.js", "/styles.css", "/fonts/Fraunces.woff2"} <= set(urls), "app shell cached (html, scripts, styles, fonts)", urls)
        check(not [u for u in urls if u.startswith("/api/") or u.startswith("/media/")], "PRIVACY: no /api/ or /media/ response is in the cache", urls)
        body_blob = page.evaluate("""async () => { const c = await caches.open('oftly-shell-v10'); let all = ''; for (const r of await c.keys()) all += await (await c.match(r)).clone().text().catch(() => ''); return all; }""")
        check("wardrobe-private-data" not in body_blob and "photo bytes" not in body_blob, "PRIVACY: no private payload text exists anywhere in the cache")
        check(("POST", "/api/feedback") in HITS, "non-GET requests reach the server untouched")

        # offline
        ctx.set_offline(True)
        page.reload()
        page.wait_for_selector("main", timeout=10000)
        page.wait_for_timeout(800)
        txt = page.inner_text("body")
        check("OFTLY" in page.title() and page.locator("header.top").count() == 1, "OFFLINE: the app shell opens without a network")
        check("Can’t reach OFTLY" in txt or "offline" in txt.lower(), "OFFLINE: the app says plainly it cannot reach the server", txt[:160])
        offline_api = page.evaluate("fetch('/api/items').then(() => 'served').catch(() => 'failed')")
        check(offline_api == "failed", "OFFLINE: API requests fail honestly (no stale private data is served)", offline_api)
        offline_media = page.evaluate("fetch('/media/abc.jpg').then(() => 'served').catch(() => 'failed')")
        check(offline_media == "failed", "OFFLINE: photos are not served from any cache", offline_media)
        ctx.set_offline(False)
        check(not errs, "no uncaught JavaScript errors", errs)
        browser.close()
    srv.shutdown()
    print(f"{len(passes)} checks passed, {len(failures)} failed")
    for f in failures: print(" FAIL:", f)
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
