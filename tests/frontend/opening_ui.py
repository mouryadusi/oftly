"""Browser checks for the cinematic opening, real frontend files against the mock API. Reports measured timings; see docs/OPENING.md for what this does NOT prove
(no real phone, no battery/thermal/memory measurement; CPU throttling is a simulation)."""
import functools, http.server, json, sys, threading, time
from pathlib import Path
from playwright.sync_api import sync_playwright
sys.path.insert(0, str(Path(__file__).parent))
from mock_backend import MockBackend, valid_wardrobe
ROOT = Path(__file__).resolve().parents[2]
passes, fails, notes = [], [], []
def check(c, l, d=""): (passes if c else fails).append(l if c else f"{l} {d}")
class Q(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Q, directory=str(ROOT / "frontend"))); threading.Thread(target=srv.serve_forever, daemon=True).start()
PORT = srv.server_address[1]; base = f"http://127.0.0.1:{PORT}"
SNAP = json.dumps({"p": [{"c": "#ffffff", "l": "Shirts"}, {"c": "#1b2a4a", "l": "Pants & Trousers"}, {"c": "#6b4a2f", "l": "Shoes & Footwear"}], "n": "Tester"})
def ctx(b, be, w=390, h=844, scheme="light", motion="no-preference", hint=True, snap=True, init="", api=True):
    c = b.new_context(viewport={"width": w, "height": h}, color_scheme=scheme, reduced_motion=motion, is_mobile=w < 700, has_touch=w < 700)
    if api: c.route("**/api/**", be.handle)
    if hint: c.add_cookies([{"name": "oftly_csrf", "value": "x", "url": base}])
    c.add_init_script((f"try{{localStorage.setItem('oftly.open1',{json.dumps(SNAP)})}}catch(e){{}};" if snap else "") + init)
    return c
def today_ready(p): p.wait_for_selector(".stage .piece", timeout=12000)
with sync_playwright() as pw:
    b = pw.chromium.launch(); be = MockBackend(items=valid_wardrobe(), signed_in=True, support_contact="")
    # 1. returning user, cold launch: appears at once, personalised, finishes in time, hands off to the real Today, no replay
    c = ctx(b, be); p = c.new_page(); errs = []; p.on("pageerror", lambda e: errs.append(str(e)))
    t0 = time.time(); p.goto(base + "/", wait_until="commit"); p.wait_for_selector("#opening", timeout=3000, state="attached"); t_show = time.time() - t0
    check(t_show < 1.5, "opening is in the DOM within 1.5 s of navigation", round(t_show, 2))
    txt = p.inner_text("#opening")
    check("OFTLY" in txt and "Style begins with what you own" in txt and "Made from what you already own" in txt, "wordmark, headline and personal line shown", txt[:80])
    cols = p.evaluate("[...document.querySelectorAll('#opening .op-p')].map(e => getComputedStyle(e).backgroundColor)")
    check(cols == ["rgb(255, 255, 255)", "rgb(27, 42, 74)", "rgb(107, 74, 47)"], "panels use the colours of the user's last Today outfit", cols)
    check(p.evaluate("document.querySelector('#opening').getAttribute('aria-hidden')") == "true", "opening is hidden from assistive technology")
    p.screenshot(path=str(Path(sys.argv[1]) / "opening-mid.png")) if len(sys.argv) > 1 else None
    today_ready(p); t_ready = time.time() - t0
    p.wait_for_selector("#opening", state="detached", timeout=6000); t_gone = time.time() - t0
    notes.append(f"returning launch: opening attached at {t_show:.2f}s, Today ready at {t_ready:.2f}s, opening gone at {t_gone:.2f}s")
    check(t_gone <= 5.0, "whole opening completes within 5 s", round(t_gone, 2))
    check(p.locator(".stage .piece").count() >= 3 and p.locator("html.op-on").count() == 0, "real Today is visible and scroll lock released")
    p.click("#nav a[data-nav=discover]"); p.wait_for_selector("#feed .lookcard", timeout=8000); p.click("#nav a[data-nav=today]"); p.wait_for_timeout(500)
    check(p.locator("#opening").count() == 0, "navigating between screens does not replay the opening")
    p.reload(); p.wait_for_timeout(800)
    check(p.locator("#opening").count() == 0, "reload / resume within the same session does not replay it")
    check(not errs, "no page errors", errs[:2]); c.close()
    # 2. skip by tap and by key
    for how in ("tap", "key"):
        c = ctx(b, be); p = c.new_page(); p.goto(base + "/", wait_until="commit"); p.wait_for_selector("#opening", state="attached"); p.wait_for_timeout(700)
        p.mouse.click(195, 400) if how == "tap" else p.keyboard.press("Escape")
        t = time.time(); p.wait_for_selector("#opening", state="detached", timeout=4000)
        check(time.time() - t < 1.6, f"{how} skips the opening promptly", round(time.time() - t, 2)); c.close()
    # 3. who must NOT see it
    for label, kw, path in (("brand-new visitor (no cookie, no snapshot)", dict(hint=False, snap=False), "/"), ("deep link to Discover", {}, "/#/discover"),
                            ("low-memory device", dict(init="Object.defineProperty(navigator,'deviceMemory',{get:()=>1});"), "/"),
                            ("in-app Animation = Off", dict(init="localStorage.setItem('oftly.a11y3',JSON.stringify({active:[],over:{motion:'none'}}));"), "/")):
        c = ctx(b, be, **kw); p = c.new_page(); p.goto(base + path); p.wait_for_timeout(1200)
        check(p.locator("#opening").count() == 0, f"no opening for: {label}"); c.close()
    c = ctx(b, be, init="Object.defineProperty(navigator,'deviceMemory',{get:()=>2});"); p = c.new_page(); p.goto(base + "/", wait_until="commit"); p.wait_for_selector("#opening", state="attached")
    check(p.locator("#opening.op-calm").count() == 1, "a 2 GB device gets the calm identity-only opening"); c.close()
    # 4. reduced motion: calm identity, then straight into Today
    c = ctx(b, be, motion="reduce"); p = c.new_page(); t0 = time.time(); p.goto(base + "/", wait_until="commit"); p.wait_for_selector("#opening", state="attached")
    check(p.locator("#opening.op-calm").count() == 1 and not p.locator("#opening .op-p").first.is_visible(), "reduced motion shows the calm identity only (no panels)")
    p.wait_for_selector("#opening", state="detached", timeout=4000); t = time.time() - t0; notes.append(f"reduced-motion launch: opening gone at {t:.2f}s")
    check(t < 2.6, "reduced-motion opening is over within 2.6 s", round(t, 2)); c.close()
    # 5. stale session: app redirects to login, the opening gets out of the way at once
    be_out = MockBackend(items=valid_wardrobe(), signed_in=False, support_contact="")
    c = ctx(b, be_out); p = c.new_page(); p.goto(base + "/", wait_until="commit")
    try: p.wait_for_selector("#opening", state="attached", timeout=2000)
    except Exception: pass
    p.wait_for_selector("#lf, [name=email]", timeout=8000); p.wait_for_timeout(600)
    check(p.locator("#opening").count() == 0 and "login" in p.url, "signed-out launch: opening yields immediately to the login screen", p.url); c.close()
    be = MockBackend(items=valid_wardrobe(), signed_in=True, support_contact="")
    # 6. network down: no waiting on the API
    c = ctx(b, be, api=False); c.route("**/api/**", lambda r: r.abort()); p = c.new_page(); t0 = time.time(); p.goto(base + "/", wait_until="commit")
    p.wait_for_selector("#opening", state="attached"); p.wait_for_selector("#opening", state="detached", timeout=6000); t = time.time() - t0
    notes.append(f"API unreachable: opening gone at {t:.2f}s")
    check(t <= 5.0, "with the API unreachable the opening still ends by 5 s and the page remains usable", round(t, 2)); c.close()
    # 7. both themes + tablet/desktop render
    for scheme in ("light", "dark"):
        for w, h in ((360, 740), (430, 932), (844, 390), (820, 1180), (1440, 900)):
            c = ctx(b, be, w=w, h=h, scheme=scheme); p = c.new_page(); p.goto(base + "/", wait_until="commit"); p.wait_for_selector("#opening", state="attached"); p.wait_for_timeout(2300)
            r = p.evaluate("(() => { const o = document.querySelector('#opening'); if (!o) return null; const q = s => o.querySelector(s).getBoundingClientRect(); const h = q('.op-head'), m = q('.op-mark'), ps = [...o.querySelectorAll('.op-p')].map(e => e.getBoundingClientRect()); const W = innerWidth, H = innerHeight;"
                           " return { over: document.documentElement.scrollWidth > W, head: h.left >= 0 && h.right <= W && h.bottom <= H, mark: m.left >= 0 && m.right <= W, panels: ps.every(r => r.left >= 0 && r.right <= W && r.top >= 0), clash: ps.some(r => r.bottom > h.top + 2), bg: getComputedStyle(o.querySelector('.op-bg')).backgroundColor }; })()")
            if r is None: check(False, f"opening visible at {w}px {scheme}"); c.close(); continue
            check(not r["over"] and r["head"] and r["mark"] and r["panels"] and not r["clash"], f"layout holds at {w}x{h} {scheme}", r)
            if scheme == "dark" and w == 390: check(r["bg"] != "rgb(245, 241, 233)", "dark theme uses the dark palette", r["bg"])
            if len(sys.argv) > 1 and w in (360, 1440): p.screenshot(path=str(Path(sys.argv[1]) / f"opening-{w}-{scheme}.png"))
            c.close()
    # 8. performance: main-thread long tasks and frame pacing while it plays; then a 12x CPU-throttled run
    c = ctx(b, be); p = c.new_page()
    p.add_init_script("window.__lt=[];try{new PerformanceObserver(l=>l.getEntries().forEach(e=>__lt.push(Math.round(e.duration)))).observe({entryTypes:['longtask']})}catch(e){};window.__fr=[];requestAnimationFrame(function f(t){window.__l&&__fr.push(t-window.__l);window.__l=t;if(t<6000)requestAnimationFrame(f)});")
    p.goto(base + "/"); p.wait_for_selector("#opening", state="detached", timeout=7000); p.wait_for_timeout(300)
    lt = p.evaluate("__lt"); fr = sorted(p.evaluate("__fr")[2:]) or [0]; p95 = fr[int(len(fr) * .95) - 1] if len(fr) > 20 else fr[-1]
    notes.append(f"headless Chromium (software rendering): long tasks {lt}; frame interval median {fr[len(fr)//2]:.1f} ms, p95 {p95:.1f} ms, max {fr[-1]:.1f} ms over {len(fr)} frames")
    check(not any(x > 250 for x in lt), "no main-thread task over 250 ms during the opening", lt); c.close()
    c = ctx(b, be); p = c.new_page(); cdp = c.new_cdp_session(p); cdp.send("Emulation.setCPUThrottlingRate", {"rate": 12}); t0 = time.time()
    p.goto(base + "/", wait_until="commit")
    try: today_ready(p); ok = True
    except Exception: ok = False
    p.wait_for_selector("#opening", state="detached", timeout=9000); t = time.time() - t0
    notes.append(f"12x CPU throttle: Today ready={ok}, opening gone at {t:.2f}s (slow-frame probe may skip it)")
    check(ok and t <= 8.0, "under 12x CPU throttling Today still opens and the opening never traps the user", round(t, 2)); c.close()
    # 9. sign-out clears the on-device snapshot
    c = ctx(b, be); p = c.new_page(); p.goto(base + "/#/settings"); p.wait_for_selector("#signout", timeout=10000); p.click("#signout"); p.wait_for_timeout(800)
    check(p.evaluate("localStorage.getItem('oftly.open1')") is None, "signing out removes the stored opening snapshot"); c.close()
    # 10. snapshot written by Today itself (first launch of a populated wardrobe)
    be.signed_in = True
    c = ctx(b, be, snap=False, hint=False); p = c.new_page(); p.goto(base + "/"); today_ready(p); p.wait_for_timeout(300)
    s = json.loads(p.evaluate("localStorage.getItem('oftly.open1')") or "null")
    check(bool(s) and len(s["p"]) >= 3 and all(x["c"].startswith("#") for x in s["p"]), "Today stores the outfit colours for the next launch", s); c.close()
    b.close()
for n in notes: print("NOTE:", n)
print(f"{len(passes)} checks passed, {len(fails)} failed")
for f in fails: print(" FAIL:", f)
sys.exit(1 if fails else 0)
