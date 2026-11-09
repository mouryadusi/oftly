"""Screenshot helper: python3 tests/frontend/shots.py OUTDIR  -> every main screen, 390px and 1280px, light and dark."""
import functools, http.server, sys, threading
from pathlib import Path
from playwright.sync_api import sync_playwright
sys.path.insert(0, str(Path(__file__).parent))
from mock_backend import MockBackend, valid_wardrobe
ROOT = Path(__file__).resolve().parents[2]
ROUTES = ["", "discover", "look/old-money", "wardrobe", "item/1", "planner", "profile", "collections", "faceoff", "refresh", "memory", "learn", "settings", "add"]
out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
only = sys.argv[2].split(",") if len(sys.argv) > 2 else None
class Q(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Q, directory=str(ROOT / "frontend"))); threading.Thread(target=srv.serve_forever, daemon=True).start()
base = f"http://127.0.0.1:{srv.server_address[1]}"
with sync_playwright() as p:
    b = p.chromium.launch(); be = MockBackend(items=valid_wardrobe(), signed_in=True, support_contact="")
    for w, h in ((390, 844), (1280, 800)):
        for theme in ("light", "dark"):
            ctx = b.new_context(viewport={"width": w, "height": h}, reduced_motion="reduce", color_scheme=theme, is_mobile=w < 700, has_touch=w < 700)
            ctx.route("**/api/**", be.handle); page = ctx.new_page()
            for r in ROUTES:
                n = (r or "today").replace("/", "_")
                if only and n not in only: continue
                page.goto(f"{base}/#/{r}")
                try: page.wait_for_function("(() => { const m = document.querySelector('main'); return m && !m.hasAttribute('aria-busy') && m.innerText.trim().length > 15 && !m.querySelector('.skeleton'); })()", timeout=8000)
                except Exception: pass
                page.wait_for_timeout(300); page.screenshot(path=str(out / f"{n}-{w}-{theme}.png"))
            ctx.close()
    b.close()
