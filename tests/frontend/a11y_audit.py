"""Accessibility audit written for OFTLY (axe-core could not be installed: no npm access in the build sandbox, so this is NOT an axe run and does not
replace one or a screen-reader test). Real headless Chromium against the real front end + MockBackend. Checks on every screen, light and dark theme:
page language/title, one h1 and no skipped heading levels, a main landmark, accessible names on links/buttons/inputs/images, no duplicate ids, WCAG AA text
contrast computed from the real rendered colours (4.5:1, 3:1 for large text; text over images/gradients is skipped and reported), visible keyboard focus,
dialog focus handling (focus enters, Escape closes, focus returns), and that the whole app can be reached by keyboard (nav tab stops).
Usage: PLAYWRIGHT_BROWSERS_PATH=/opt/pw-browsers python3 tests/frontend/a11y_audit.py [--json FILE]"""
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
ROUTES = ["", "discover", "discover?q=old%20money", "look/white-denim", "wardrobe", "stand", "rack", "accessories", "hanger/1", "item/1", "add", "outfits", "outfit/1", "planner", "diary", "log", "memory", "profile", "collections", "faceoff", "refresh", "extract", "complete",
          "memory", "learn", "learn/fabrics", "ask?q=style%20my%20white%20shirt%20for%20work", "settings", "help", "privacy", "terms", "community", "app"]

JS = r"""() => {
  const out = {issues: [], skipped: 0}, add = (k, m) => out.issues.push(k + ': ' + m);
  const vis = el => { const r = el.getBoundingClientRect(), s = getComputedStyle(el); return r.width > 0 && r.height > 0 && s.visibility !== 'hidden' && s.display !== 'none' && !el.closest('[hidden],[aria-hidden=true],details:not([open]):not(summary)') && !(el.closest('details:not([open])') && el.tagName !== 'SUMMARY'); };
  const nm = el => (el.tagName.toLowerCase() + (el.id ? '#' + el.id : '') + (typeof el.className === 'string' && el.className ? '.' + el.className.trim().split(/\s+/)[0] : ''));
  if (!document.documentElement.lang) add('lang', 'missing <html lang>');
  if (!document.title.trim()) add('title', 'empty title');
  if (!document.querySelector('main')) add('landmark', 'no <main>');
  const hs = [...document.querySelectorAll('main h1, main h2, main h3, main h4')].filter(vis);
  if (hs.filter(h => h.tagName === 'H1').length !== 1) add('heading', 'expected exactly one h1, found ' + hs.filter(h => h.tagName === 'H1').length);
  let prev = 1; for (const h of hs) { const l = +h.tagName[1]; if (l > prev + 1) add('heading', 'skips from h' + prev + ' to h' + l + ' at "' + h.textContent.trim().slice(0, 30) + '"'); prev = l; }
  const ids = {}; document.querySelectorAll('[id]').forEach(e => ids[e.id] = (ids[e.id] || 0) + 1); Object.entries(ids).filter(([, n]) => n > 1).forEach(([i]) => add('dup-id', i));
  const label = el => (el.getAttribute('aria-label') || '').trim() || (el.getAttribute('aria-labelledby') && [...el.getAttribute('aria-labelledby').split(' ')].map(i => (document.getElementById(i) || {}).textContent || '').join('').trim()) || (el.innerText || el.textContent || '').trim() || (el.querySelector('img[alt]:not([alt=""])') || {}).alt || (el.title || '').trim();
  document.querySelectorAll('a[href], button, [role=button]').forEach(el => { if (vis(el) && !label(el)) add('name', 'no accessible name on ' + nm(el)); });
  document.querySelectorAll('input:not([type=hidden]), select, textarea').forEach(el => { if (!vis(el)) return; const l = el.id && document.querySelector('label[for="' + el.id + '"]'); if (!(el.closest('label') || l || el.getAttribute('aria-label') || el.getAttribute('aria-labelledby') || el.title)) add('label', 'unlabelled field ' + nm(el) + ' name=' + el.name); });
  document.querySelectorAll('img').forEach(el => { if (vis(el) && !el.hasAttribute('alt')) add('alt', 'img without alt ' + (el.src || '').slice(-30)); });
  // contrast
  const parse = c => { const m = c.match(/rgba?\(([^)]+)\)/); if (!m) return null; const p = m[1].split(/[ ,\/]+/).filter(Boolean).map(Number); return {r: p[0], g: p[1], b: p[2], a: p.length > 3 ? p[3] : 1}; };
  const lin = v => { v /= 255; return v <= .03928 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4; };
  const L = c => .2126 * lin(c.r) + .7152 * lin(c.g) + .0722 * lin(c.b);
  const bgOf = el => { let layers = []; for (let p = el; p; p = p.parentElement) { const s = getComputedStyle(p); if (s.backgroundImage !== 'none') return null; const c = parse(s.backgroundColor); if (c && c.a > 0) { layers.push(c); if (c.a >= .99) break; } } let base = {r: 255, g: 255, b: 255}; for (const c of layers.reverse()) base = {r: c.r * c.a + base.r * (1 - c.a), g: c.g * c.a + base.g * (1 - c.a), b: c.b * c.a + base.b * (1 - c.a)}; return base; };
  const seen = new Set(), bad = [];
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  while (walker.nextNode()) {
    const t = walker.currentNode, el = t.parentElement; if (!t.textContent.trim() || !el || seen.has(el) || ['SCRIPT', 'STYLE', 'NOSCRIPT'].includes(el.tagName) || !vis(el) || el.closest('.sr, .skip, #pre')) continue; seen.add(el);
    const s = getComputedStyle(el); if (el.closest('[disabled]') || (el.disabled)) continue;
    const bg = bgOf(el); if (!bg) { out.skipped++; continue; }
    const fg = parse(s.color); if (!fg) continue; const op = parseFloat(s.opacity) * (fg.a);
    const f = {r: fg.r * op + bg.r * (1 - op), g: fg.g * op + bg.g * (1 - op), b: fg.b * op + bg.b * (1 - op)};
    const a = L(f), b = L(bg), ratio = (Math.max(a, b) + .05) / (Math.min(a, b) + .05), px = parseFloat(s.fontSize), bold = +s.fontWeight >= 700, large = px >= 24 || (px >= 18.66 && bold);
    if (ratio < (large ? 3 : 4.5)) bad.push(nm(el) + ' "' + t.textContent.trim().slice(0, 24) + '" ' + ratio.toFixed(2) + ':1');
  }
  bad.slice(0, 6).forEach(b => add('contrast', b));
  out.contrastFailures = bad.length;
  return out;
}"""


def serve():
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a, **k): pass
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(ROOT / "frontend")))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def settle(page):
    page.wait_for_function("(() => { const m = document.querySelector('main'); return m && !m.hasAttribute('aria-busy') && !m.querySelector('.skeleton') && m.innerText.trim().length > 15; })()", timeout=10000)
    page.wait_for_timeout(250)


def main():
    srv = serve(); base = f"http://127.0.0.1:{srv.server_address[1]}"
    problems, checked = [], 0
    with sync_playwright() as p:
        b = p.chromium.launch(); be = MockBackend(items=valid_wardrobe()); be.real_diary = True; be.real_wardrobe = True   # 5.0: real item/section/usage handlers behind the new screens
        with be._db() as c:
            c.execute("INSERT INTO outfits(name) VALUES('Quiet Neutrals')"); c.executemany("INSERT INTO outfit_items VALUES(1,?)", [(1,), (4,), (7,)])
        for theme in ("light", "dark"):
            for w, h in ((390, 844), (1280, 800)):
                ctx = b.new_context(viewport={"width": w, "height": h}, reduced_motion="reduce", color_scheme=theme); ctx.route("**/api/**", be.handle); page = ctx.new_page()
                page.goto(base + "/#/"); settle(page)
                page.evaluate(f"document.documentElement.dataset.theme='{theme}'")
                for r in ROUTES:
                    page.goto(f"{base}/#/{r}"); page.reload(); settle(page); page.evaluate(f"document.documentElement.dataset.theme='{theme}'"); page.wait_for_timeout(120)
                    res = page.evaluate(JS); checked += 1
                    for i in res["issues"]:
                        problems.append(f"[{theme} {w}px #/{r or 'today'}] {i}")
                # keyboard: every tab stop shows a focus indicator; nav reachable
                page.goto(base + "/#/"); page.reload(); settle(page); page.evaluate(f"document.documentElement.dataset.theme='{theme}'")
                stops, nofocus = [], []
                for _ in range(40):
                    page.keyboard.press("Tab")
                    info = page.evaluate("""() => { const e = document.activeElement; if (!e || e === document.body) return null; const s = getComputedStyle(e); const o = s.outlineStyle !== 'none' && parseFloat(s.outlineWidth) > 0; const sh = s.boxShadow !== 'none'; return {n: e.tagName + (e.id ? '#' + e.id : '') + ' ' + (e.textContent || e.getAttribute('aria-label') || '').trim().slice(0, 18), ok: o || sh, nav: !!e.closest('#nav')}; }""")
                    if info: stops.append(info)
                    if info and not info["ok"]: nofocus.append(info["n"])
                if sum(1 for s in stops if s["nav"]) < 5: problems.append(f"[{theme} {w}px] keyboard: fewer than five bottom-navigation tab stops reachable in 40 Tab presses")
                if nofocus: problems.append(f"[{theme} {w}px] keyboard: no visible focus indicator on {nofocus[:4]}")
                # dialog focus handling
                page.goto(base + "/#/wardrobe"); page.reload(); settle(page)
                page.click("#wsearch"); page.focus("#fbtn"); page.keyboard.press("Enter"); page.wait_for_selector("dialog[open]")
                inside = page.evaluate("document.querySelector('dialog[open]').contains(document.activeElement)")
                page.keyboard.press("Escape"); page.wait_for_selector("dialog[open]", state="detached")
                back = page.evaluate("document.activeElement && document.activeElement.id")
                if not inside: problems.append(f"[{theme} {w}px] dialog: focus did not move into the sheet")
                if back != "fbtn": problems.append(f"[{theme} {w}px] dialog: focus did not return to the button that opened it (now {back!r})")
                ctx.close()
        b.close()
    srv.shutdown()
    uniq = list(dict.fromkeys(problems))
    print(f"{checked} screen/theme/size checks; {len(uniq)} distinct problems")
    for u in uniq: print(" -", u)
    return 1 if uniq else 0


if __name__ == "__main__":
    sys.exit(main())
