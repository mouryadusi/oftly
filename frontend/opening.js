/* OFTLY opening: a 3 to 4 second brand introduction on a cold launch, handing off into the real Today screen.
   Runs at the top of <body> so it paints before the app loads; never waits for the network. It is skipped (Today opens immediately) when:
   not a cold launch of Today, no sign of a returning signed-in user, in-app Animation is Off, device memory of 1 GB or less, data-saver, or the frames come out slow (2 GB devices get a calm identity-only version).
   Tap, Escape or any key skips it. Personalisation uses only a small on-device snapshot of the last Today outfit (colours, category names, first name),
   cleared on sign-out, session expiry and account deletion. Nothing is invented: with no snapshot a signed-in user sees original shapes, not fake items. */
(() => {
  "use strict";
  const KEY = "oftly.open1", FLAG = "oftly.opened";
  const root = document.documentElement;
  const read = () => { try { return JSON.parse(localStorage.getItem(KEY) || "null"); } catch { return null; } };
  window.OFTLY_OPEN = {
    save(pieces, name) { try { localStorage.setItem(KEY, JSON.stringify({ p: pieces.slice(0, 3), n: (name || "").slice(0, 24) })); } catch { /* storage blocked: opening just shows the generic composition */ } },
    clear() { try { localStorage.removeItem(KEY); } catch { /* ignore */ } },
  };
  let seen = false; try { seen = sessionStorage.getItem(FLAG) === "1"; } catch { /* treat as unseen */ }
  const h = location.hash.replace(/^#\/?/, "");
  const snap = read(), hint = /(?:^|;\s*)oftly_csrf=/.test(document.cookie);
  const conn = navigator.connection || {};
  const mem = navigator.deviceMemory || 8, lowEnd = mem <= 1 || conn.saveData; // CPU core count is a poor signal; the frame probe below is the real gate
  if (seen || (h !== "" && h !== "today") || !(snap || hint) || root.dataset.motion === "none" || lowEnd || !document.body) return;
  try { sessionStorage.setItem(FLAG, "1"); } catch { /* ignore */ }

  const calm = root.dataset.motion === "reduce" || matchMedia("(prefers-reduced-motion: reduce)").matches || mem <= 2; // 2 GB devices get the calm identity only
  const dark = root.dataset.theme === "dark" || (root.dataset.theme === "system" && matchMedia("(prefers-color-scheme: dark)").matches);
  const DEF = dark ? ["#2a2c43", "#8f84d8", "#6d6a85"] : ["#d8ccb8", "#6b62b8", "#2b2a33"];
  const lum = hex => { const m = /^#?([0-9a-f]{6})$/i.exec(hex || ""); if (!m) return .5; const n = parseInt(m[1], 16); return (.2126 * (n >> 16) + .7152 * ((n >> 8) & 255) + .0722 * (n & 255)) / 255; };
  const SHAPE = {
    top: "M30 18 L10 34 L20 48 L30 42 L30 104 L70 104 L70 42 L80 48 L90 34 L70 18 Q50 32 30 18Z",
    bottom: "M30 12 L70 12 L74 108 L54 108 L50 48 L46 108 L26 108Z",
    shoe: "M12 66 L42 62 L54 76 Q80 78 94 90 L94 102 L12 102Z",
    other: "M28 46 H72 L78 104 H22Z M38 46 Q38 20 50 20 Q62 20 62 46",
  };
  const kind = l => /shoe|boot|sneaker|loafer|footwear|heel|sandal/i.test(l) ? "shoe" : /pant|trouser|jean|short|skirt|chino/i.test(l) ? "bottom" : /bag|watch|access|belt|scarf|hat|jewel|tote/i.test(l) ? "other" : "top";
  const pieces = snap && snap.p && snap.p.length ? snap.p.map(x => ({ c: x.c, l: x.l })) : [{ c: DEF[0], l: "" }, { c: DEF[1], l: "" }, { c: DEF[2], l: "" }].map((x, i) => ({ ...x, k: ["top", "bottom", "shoe"][i] }));
  const el = document.createElement("div");
  el.id = "opening"; el.setAttribute("aria-hidden", "true"); if (calm) el.className = "op-calm";
  const d = new Date(), date = d.toLocaleDateString(undefined, { weekday: "short", day: "numeric", month: "short" });
  const personal = !!(snap && snap.p && snap.p.length);
  const panels = pieces.map(x => { const k = x.k || kind(x.l), ink = lum(x.c) > .55 ? "#1d1c24" : "rgba(255,253,249,.9)"; return `<div class="op-p" style="background:${/^#[0-9a-f]{6}$/i.test(x.c || "") ? x.c : DEF[0]}"><svg viewBox="0 0 100 120" style="stroke:${ink}"><path d="${SHAPE[k]}"/></svg>${x.l ? `<small style="color:${ink}">${x.l.replace(/[<>&"]/g, ch => ({ "<": "&lt;", ">": "&gt;", "&": "&amp;", '"': "&quot;" })[ch])}</small>` : ""}</div>`; }).join("");
  el.innerHTML = `<div class="op-bg"></div><div class="op-in"><div class="op-top"><span class="op-mark"><svg viewBox="0 0 64 64" aria-hidden="true"><circle cx="32" cy="41" r="18.5" fill="none" stroke="currentColor" stroke-width="3.5"/><circle cx="32" cy="41" r="5" fill="var(--accent,#3A2835)"/><path d="M32 22.5 v-11 a7 7 0 1 1 7 7" fill="none" stroke="var(--gold,#7C581B)" stroke-width="3.5" stroke-linecap="round" stroke-linejoin="round"/></svg>OFTLY</span><span class="op-date">${date}</span></div>
    <div class="op-panels">${panels}</div>
    <div class="op-copy"><h2 class="op-head">${(personal ? "Style begins with what you own." : "Getting dressed, reconsidered.").split(" ").map(w => `<span>${w}</span>`).join(" ")}</h2><p class="op-sub">${personal ? "Made from what you already own." : "A little more intention. Every day."}</p><div class="op-line"></div></div>
    <button class="op-skip" type="button">Skip</button></div>`;
  document.body.prepend(el); root.classList.add("op-on");

  let done = false, t1, t2, mo, ready = false;
  const cleanup = () => { clearTimeout(t1); clearTimeout(t2); mo && mo.disconnect(); removeEventListener("hashchange", onHash); removeEventListener("keydown", skip, true); document.removeEventListener("visibilitychange", onVis); el.remove(); root.classList.remove("op-on"); };
  function finish(instant) {
    if (done) return; done = true; clearTimeout(t1); clearTimeout(t2);
    if (instant) return cleanup();
    el.classList.add("op-out");
    const targets = [...document.querySelectorAll(".stage .piece .ph")], ps = [...el.querySelectorAll(".op-p")];
    let flown = 0;
    if (targets.length && !calm) ps.forEach((p, i) => {
      const t = targets[i]; if (!t) return; const a = p.getBoundingClientRect(), b = t.getBoundingClientRect(); if (!a.width || !b.width || b.top > innerHeight * .85 || b.bottom < 0) return; // only fly to pieces that are actually on screen
      flown++; p.style.animation = "none"; p.style.opacity = "1"; p.style.clipPath = "none";
      p.animate([{ transform: "none" }, { transform: `translate(${b.left - a.left}px,${b.top - a.top}px) scale(${b.width / a.width},${b.height / a.height})` }], { duration: 650, easing: "cubic-bezier(.2,.7,.2,1)", fill: "forwards" });
    });
    if (!flown) ps.forEach(p => { p.style.transition = "opacity .4s ease,transform .5s cubic-bezier(.2,.7,.2,1)"; p.style.opacity = "0"; p.style.transform = "translateY(-18px)"; });
    setTimeout(() => { el.classList.add("op-gone"); setTimeout(cleanup, 280); }, flown ? 640 : 450);
  }
  const skip = () => finish(false);
  const onHash = () => { if (!/^#\/?(today)?$/.test(location.hash)) finish(true); }; // app sent the user elsewhere (login, deep link): get out of the way at once
  const onVis = () => { if (document.hidden) finish(true); };
  el.addEventListener("click", skip); addEventListener("keydown", skip, true); addEventListener("hashchange", onHash); document.addEventListener("visibilitychange", onVis);
  // exit when Today is on screen (earliest 2.4 s so the sentence can be read), at the latest 3.6 s
  const MIN = calm ? 700 : 2400, MAX = calm ? 1100 : 3600, t0 = performance.now();
  const go = () => { const wait = Math.max(0, MIN - (performance.now() - t0)); clearTimeout(t1); t1 = setTimeout(skip, wait); };
  const watch = () => { const main = document.querySelector("main"); if (!main || !("MutationObserver" in window)) return; if (document.querySelector(".stage .piece .ph")) { ready = true; return go(); }
    mo = new MutationObserver(() => { if (!ready && document.querySelector(".stage .piece .ph")) { ready = true; mo.disconnect(); go(); } }); mo.observe(main, { childList: true, subtree: true }); };
  document.querySelector("main") ? watch() : document.addEventListener("DOMContentLoaded", watch, { once: true }); // <main> is not parsed yet when this script runs
  t2 = setTimeout(skip, MAX);
  // slow-frame probe: ten frames; if the device can't keep up, skip straight to Today
  let n = 0, last = 0, sum = 0;
  const probe = ts => { if (done) return; if (last) { sum += ts - last; n++; } last = ts; if (n < 10) requestAnimationFrame(probe); else if (sum / n > 45) finish(true); };
  requestAnimationFrame(probe);
})();
