/* OFTLY 3D clothes rail (5.1). Real garments on real hangers along a rod, in CSS 3D: drag, swipe, wheel or arrow keys to slide the rail; the
   garment in front is lifted and described; Enter or a second tap opens it. No libraries, no network. Only the ~19 garments near the centre are in the DOM,
   so a large wardrobe stays light. Reduced motion: no inertia, sway or drop-in, jumps instead of glides. Where CSS 3D is missing the grouped list stays.
   Honest limit: a garment is shown from its photograph(s); there is no 360-degree turn because one photo has no back view (see docs/WARDROBE_5_0.md). */
(function () {
  const SP = 150, WINDOW = 9;
  const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const reduce = () => matchMedia("(prefers-reduced-motion: reduce)").matches;
  const supported = () => { try { return !!(window.CSS && CSS.supports("transform-style", "preserve-3d") && CSS.supports("perspective", "1px")); } catch (e) { return false; } };

  function mount(host, items, opts = {}) {
    const open = opts.onOpen || (it => { location.hash = "#/hanger/" + it.id; });
    host.innerHTML = `<div class="r3d" tabindex="0" role="group" aria-roledescription="3D clothes rail" aria-label="Clothes rail, ${items.length} garments. Use the left and right arrow keys to move along the rail, Enter to open the garment in front.">
      <div class="r3d-cam"><div class="r3d-rod" aria-hidden="true"></div><div class="r3d-track"></div></div></div>
      <div class="r3d-info" role="status" aria-live="polite"></div>`;
    const root = host.querySelector(".r3d"), cam = host.querySelector(".r3d-cam"), track = host.querySelector(".r3d-track"), info = host.querySelector(".r3d-info");
    const els = new Map();
    let pos = Math.max(0, Math.min(items.length - 1, opts.start || 0)), sel = Math.round(pos), vel = 0, drag = null, raf = 0, moved = false;
    const clamp = v => Math.max(0, Math.min(items.length - 1, v));
    const photo = it => it.image_url ? `<img src="${esc(it.image_url)}" alt="" draggable="false" decoding="async">` : `<span class="r3d-noimg" aria-hidden="true">${esc((it.name || "?")[0].toUpperCase())}</span>`;
    function make(i) {
      const it = items[i], a = document.createElement("a");
      a.className = "r3d-item" + (opts.addedId === it.id && !reduce() ? " drop" : ""); a.href = "#/hanger/" + it.id; a.tabIndex = -1; a.dataset.i = i;
      a.setAttribute("aria-label", `${it.name}, ${it.category_label || it.category}${it.primary_color ? ", " + it.primary_color : ""}`);
      a.innerHTML = `<svg class="r3d-hook" viewBox="0 0 60 36" aria-hidden="true"><path d="M30 2c5 0 8 3 8 7 0 4-4 5-8 8v4M30 21 4 33h52z" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linejoin="round" stroke-linecap="round"/></svg><span class="r3d-card">${photo(it)}</span><span class="r3d-shadow" aria-hidden="true"></span>`;
      a.onclick = e => { e.preventDefault(); if (moved) return; if (i === sel) open(it); else go(i); };
      return a;
    }
    function layout() {
      const lo = Math.max(0, Math.floor(pos) - WINDOW), hi = Math.min(items.length - 1, Math.ceil(pos) + WINDOW);
      for (const [i, el] of els) if (i < lo || i > hi) { el.remove(); els.delete(i); }
      for (let i = lo; i <= hi; i++) {
        let el = els.get(i); if (!el) { el = make(i); track.appendChild(el); els.set(i, el); }
        const d = i - pos, ad = Math.min(Math.abs(d), 4), front = Math.abs(d) < 0.5;
        el.style.transform = `translate3d(${d * SP}px, 0, ${-ad * 70 + (front ? 40 : 0)}px) rotateY(${Math.max(-1, Math.min(1, -d)) * Math.min(ad, 1.2) * 28}deg)`;
        el.style.zIndex = String(100 - Math.round(Math.abs(d) * 10));
        el.classList.toggle("front", front); el.tabIndex = front ? 0 : -1;
      }
      const s = Math.round(pos);
      if (s !== sel || !info.dataset.set) { sel = s; describe(); }
    }
    function describe() {
      const it = items[sel]; info.dataset.set = "1"; if (!it) return;
      info.innerHTML = `<b>${esc(it.name)}</b><span>${esc(it.category_label || it.category)}${it.primary_color ? " · " + esc(it.primary_color) : ""}${it.status && it.status !== "available" ? " · " + esc(it.status) : ""}</span><a class="btn primary sm" href="#/hanger/${it.id}">Open</a><span class="muted">${sel + 1} of ${items.length}</span>`;
      const f = els.get(sel); if (f && !reduce()) { f.classList.remove("sway"); void f.offsetWidth; f.classList.add("sway"); }
    }
    function tick() {
      raf = 0;
      if (drag) return;
      if (reduce()) { pos = clamp(Math.round(pos)); layout(); return; }
      if (Math.abs(vel) > 0.0004) { pos = clamp(pos + vel * 16); vel *= 0.92; if (pos === 0 || pos === items.length - 1) vel = 0; }
      else { const t = Math.round(pos); vel = 0; pos += (t - pos) * 0.22; if (Math.abs(t - pos) < 0.003) pos = t; }
      layout(); if (Math.abs(vel) > 0.0004 || Math.abs(pos - Math.round(pos)) > 0.0001) raf = requestAnimationFrame(tick);
    }
    const kick = () => { if (!raf) raf = requestAnimationFrame(tick); };
    let target = pos;
    function go(i) { target = clamp(i); animateTo(); }
    function animateTo() {
      cancelAnimationFrame(raf); raf = 0; vel = 0;
      if (reduce()) { pos = target; layout(); return; }
      const step = () => { const dlt = target - pos; if (Math.abs(dlt) < 0.004) { pos = target; layout(); return; } pos += dlt * 0.2; layout(); raf = requestAnimationFrame(step); };
      raf = requestAnimationFrame(step);
    }
    root.addEventListener("pointerdown", e => { if (e.button) return; drag = { x: e.clientX, p: pos, t: performance.now(), lx: e.clientX, lt: performance.now() }; moved = false; vel = 0; cancelAnimationFrame(raf); raf = 0; drag.id = e.pointerId; });
    root.addEventListener("pointermove", e => {
      if (drag) {
        const dx = e.clientX - drag.x; if (!moved && Math.abs(dx) > 5) { moved = true; try { root.setPointerCapture(drag.id); } catch (x) { /* pointer gone */ } root.classList.add("grab"); }
        if (!moved) return;
        pos = clamp(drag.p - dx / SP); const now = performance.now(); vel = (-(e.clientX - drag.lx) / SP) / Math.max(1, now - drag.lt); drag.lx = e.clientX; drag.lt = now; layout();
      } else if (!reduce() && e.pointerType === "mouse") { const r = root.getBoundingClientRect(); cam.style.setProperty("--yaw", ((e.clientX - r.left) / r.width - 0.5) * 7 + "deg"); }
    });
    const end = e => { if (!drag) return; const was = moved; drag = null; root.classList.remove("grab"); try { root.releasePointerCapture(e.pointerId); } catch (x) { /* never captured */ } if (was) { target = Math.round(pos); kick(); } setTimeout(() => { moved = false; }, 0); };
    root.addEventListener("pointerup", end); root.addEventListener("pointercancel", end);
    root.addEventListener("wheel", e => { const d = Math.abs(e.deltaX) > Math.abs(e.deltaY) ? e.deltaX : e.deltaY; if (!d) return; e.preventDefault(); target = clamp(target + Math.sign(d)); animateTo(); }, { passive: false });
    root.addEventListener("keydown", e => {
      const k = e.key;
      if (k === "ArrowRight" || k === "ArrowDown") { e.preventDefault(); target = clamp(target + 1); animateTo(); }
      else if (k === "ArrowLeft" || k === "ArrowUp") { e.preventDefault(); target = clamp(target - 1); animateTo(); }
      else if (k === "Home") { e.preventDefault(); target = 0; animateTo(); }
      else if (k === "End") { e.preventDefault(); target = items.length - 1; animateTo(); }
      else if (k === "Enter" && e.target === root) { e.preventDefault(); open(items[sel]); }
    });
    layout();
    return { select: i => { target = clamp(i); animateTo(); }, index: () => sel, destroy() { cancelAnimationFrame(raf); host.innerHTML = ""; } };
  }
  window.OFTLY3D = { mount, supported };
})();
