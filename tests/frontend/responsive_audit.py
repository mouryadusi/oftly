"""Responsive audit: every page at 13 viewport sizes in real headless Chromium (device EMULATION, not physical devices).

Per page and size it measures: horizontal page overflow; visible elements poking outside the viewport (outside deliberate
scroll areas such as carousels); text clipped inside buttons/chips; interactive targets smaller than the WCAG 2.2 minimum (24px)
and, on touch-sized viewports, below the app's own 44px promise for navigation and buttons; fixed bars (bottom navigation,
add button) overlapping each other; and the last content being hidden under the bottom navigation when scrolled to the end.
The API is tests/frontend/mock_backend.py (real SQLite/engine; see its docstring). Physical phones, foldables and Safari are NOT tested.
Usage: PLAYWRIGHT_BROWSERS_PATH=/opt/pw-browsers python3 tests/frontend/responsive_audit.py [--shots DIR] [--json FILE] [--widths 320,390]
"""
import functools
import http.server
import json
import sys
import threading
from pathlib import Path

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).parent))
from mock_backend import MockBackend, valid_wardrobe  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
arg = lambda name, default=None: sys.argv[sys.argv.index(name) + 1] if name in sys.argv else default
SHOTS = Path(arg("--shots")) if arg("--shots") else None
JSON_OUT = arg("--json")
SIZES = [(280, 653, "fold cover"), (320, 568, "small phone"), (360, 780, "Android"), (375, 667, "iPhone SE"), (390, 844, "iPhone"), (430, 932, "Pro Max"),
         (600, 960, "small tablet / unfolded flip"), (768, 1024, "tablet"), (884, 1104, "unfolded fold"), (1024, 768, "laptop"), (1280, 800, "desktop"),
         (1440, 900, "large desktop"), (844, 390, "phone landscape")]
if arg("--widths"):
    want = {int(w) for w in arg("--widths").split(",")}
    SIZES = [s for s in SIZES if s[0] in want]
SIGNED_IN = ["", "discover", "discover?q=old%20money", "look/white-denim", "wardrobe", "wardrobe?category=shoes", "stand", "rack", "accessories", "hanger/1", "item/1", "add", "outfits", "outfit/1", "planner", "diary", "log", "memory", "profile", "collections", "extract", "complete", "faceoff", "refresh", "memory", "learn", "learn/fabrics", "ask?q=style%20my%20white%20shirt%20for%20work", "settings", "help", "privacy", "terms", "community", "app"]
SIGNED_OUT = ["login", "register", "forgot", "help", "privacy"]

MEASURE = r"""() => {
  const vw = innerWidth, out = {};
  out.overflow = document.documentElement.scrollWidth - vw;
  const inScroller = el => { for (let p = el; p && p !== document.body; p = p.parentElement) { const o = getComputedStyle(p).overflowX; if ((o === 'auto' || o === 'scroll' || o === 'hidden') && p.scrollWidth > p.clientWidth + 1) return true; if (p.classList && (p.classList.contains('marq') || p.classList.contains('carousel') || p.classList.contains('track'))) return true; } return false; };
  const vis = el => { const r = el.getBoundingClientRect(), s = getComputedStyle(el); return r.width > 0 && r.height > 0 && s.visibility !== 'hidden' && s.display !== 'none' && s.opacity !== '0'; };
  const name = el => (el.tagName.toLowerCase() + (el.id ? '#' + el.id : '') + (el.className && typeof el.className === 'string' ? '.' + el.className.trim().split(/\s+/).slice(0, 2).join('.') : '') + ' "' + (el.innerText || el.getAttribute('aria-label') || '').trim().slice(0, 28) + '"');
  out.outside = [...document.querySelectorAll('header *, main *, footer *')].filter(el => vis(el) && !inScroller(el) && el.closest('dialog') == null)
    .filter(el => { const r = el.getBoundingClientRect(); return r.right > vw + 1 || r.left < -1; }).slice(0, 6).map(name);
  out.clipped = [...document.querySelectorAll('.btn, .chip, nav a, summary, button')].filter(el => vis(el) && !inScroller(el) && el.scrollWidth > el.clientWidth + 1 && getComputedStyle(el).overflow !== 'visible').slice(0, 5).map(name);
  const small = [], touch = [];
  for (const el of document.querySelectorAll('a, button, input:not([type=hidden]):not([type=checkbox]):not([type=radio]), select, summary')) {
    if (!vis(el) || el.tagName === 'A' && el.parentElement && (el.parentElement.innerText || '').trim().length > (el.innerText || '').trim().length + 3 && getComputedStyle(el.parentElement).display !== 'flex' || el.closest('p, li, small, .muted') && el.tagName === 'A' || inScroller(el) && el.closest('.track')) continue;
    if (el.hidden || el.closest('[hidden]') || el.closest('.skip') || el.classList.contains('skip') || el.classList.contains('link')) continue;
    const r = el.getBoundingClientRect();
    if (r.height < 24 || r.width < 24) small.push(name(el) + ' ' + Math.round(r.width) + 'x' + Math.round(r.height));
    if ((el.matches('nav a, .btn, .chip, summary, .seg button') ) && r.height < 43.5) touch.push(name(el) + ' h=' + Math.round(r.height));
  }
  out.small = small.slice(0, 6); out.touch = touch.slice(0, 6);
  const nav = document.querySelector('nav'), fab = document.querySelector('.fab-add');
  const fixed = el => el && getComputedStyle(el).position === 'fixed' && vis(el);
  const inter = (a, b) => { const x = a.getBoundingClientRect(), y = b.getBoundingClientRect(); return x.left < y.right && x.right > y.left && x.top < y.bottom && x.bottom > y.top; };
  out.fixedOverlap = fixed(nav) && fixed(fab) && inter(nav, fab);
  out.navFixed = fixed(nav);
  return out;
}"""

END_COVER = r"""() => {
  window.scrollTo({ top: document.documentElement.scrollHeight, behavior: 'instant' });
  const nav = document.querySelector('nav'); if (!nav || getComputedStyle(nav).position !== 'fixed') return null;
  const nb = nav.getBoundingClientRect(); if (nb.top < innerHeight / 2) return null;   // only a BOTTOM bar can cover the end of the page
  const last = [...document.querySelectorAll('main a, main button, footer a, main p, main li, main h2, main h3')].filter(e => { const r = e.getBoundingClientRect(); return r.width > 0 && r.height > 0 && !e.closest('details:not([open])'); }).pop();
  if (!last) return null; const r = last.getBoundingClientRect();
  return r.bottom > nb.top + 1 ? 'last content ends at ' + Math.round(r.bottom) + ' but bottom nav starts at ' + Math.round(nb.top) : null;
}"""


def serve():
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a, **k): pass
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(ROOT / "frontend")))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def main():
    srv = serve(); base = f"http://127.0.0.1:{srv.server_address[1]}"
    report, problems = [], []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        for w, h, label in SIZES:
            for signed_in, routes in ((True, SIGNED_IN), (False, SIGNED_OUT)):
                be = MockBackend(items=valid_wardrobe(), signed_in=signed_in, support_contact=""); be.real_diary = True; be.real_wardrobe = True   # 5.0: real item/section/usage handlers behind the new screens
                ctx = browser.new_context(viewport={"width": w, "height": h}, reduced_motion="reduce", has_touch=w < 1000, is_mobile=w < 700, device_scale_factor=1)
                ctx.route("**/api/**", be.handle)
                page = ctx.new_page(); errs = []
                page.on("pageerror", lambda e: errs.append(str(e)))
                page.on("console", lambda m: errs.append(m.text) if m.type == "error" and not (not signed_in and "401" in m.text) else None)
                if signed_in:      # one saved outfit so the Outfits pages have content
                    with be._db() as c:
                        c.execute("INSERT INTO outfits(name) VALUES('Quiet Neutrals')"); c.executemany("INSERT INTO outfit_items VALUES(1,?)", [(1,), (4,), (7,)])
                for route in routes:
                    page.goto(f"{base}/#/{route}")
                    try:
                        page.wait_for_function("(() => { const m = document.querySelector('main'); return m && !m.hasAttribute('aria-busy') && m.innerText.trim().length > 15 && !m.querySelector('.skeleton'); })()", timeout=9000)
                    except Exception:
                        problems.append(f"{w}px #/{route}: screen never settled")
                    page.wait_for_timeout(250)
                    m = page.evaluate(MEASURE)
                    end = page.evaluate(END_COVER)
                    page.evaluate("window.scrollTo({top:0,behavior:'instant'})")
                    boom = page.locator("main .empty h2:has-text('didn')").count()
                    row = {"w": w, "h": h, "device": label, "route": route, "signed_in": signed_in, **m, "endCovered": end, "errors": errs[:2], "errorScreen": bool(boom)}
                    report.append(row)
                    tag = f"{w}px #/{route or 'today'}"
                    if m["overflow"] > 1: problems.append(f"{tag}: horizontal overflow {m['overflow']}px")
                    if m["outside"]: problems.append(f"{tag}: elements outside viewport: {m['outside']}")
                    if m["clipped"]: problems.append(f"{tag}: clipped text in {m['clipped']}")
                    if m["small"]: problems.append(f"{tag}: targets under 24px: {m['small']}")
                    if m["fixedOverlap"]: problems.append(f"{tag}: bottom nav and add button overlap")
                    if end: problems.append(f"{tag}: {end}")
                    if boom or errs: problems.append(f"{tag}: error screen or console errors {errs[:2]}")
                    if w <= 820 and m["touch"]: problems.append(f"{tag}: touch targets under 44px: {m['touch']}")
                    if SHOTS and route in ("", "help", "app", "settings", "wardrobe") and w in (320, 390, 768, 1280) and signed_in:
                        SHOTS.mkdir(parents=True, exist_ok=True); page.screenshot(path=str(SHOTS / f"{route or 'today'}-{w}.png"))
                    errs.clear()
                ctx.close()
        browser.close()
    srv.shutdown()
    if JSON_OUT: Path(JSON_OUT).write_text(json.dumps(report, indent=1))
    uniq = list(dict.fromkeys(problems))
    print(f"{len(report)} page/size combinations measured; {len(uniq)} problems")
    for q in uniq: print(" -", q)
    return 1 if uniq else 0


if __name__ == "__main__":
    sys.exit(main())
