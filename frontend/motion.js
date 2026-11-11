/* OFTLY motion system. One small module, no dependencies.
   - Viewport reveals (IntersectionObserver): content below the fold fades/rises in as it enters, and re-animates when scrolled back, from the matching direction.
   - Magnetic buttons and image tilt: fine pointers only (mouse/trackpad). Nothing depends on hover; touch and keyboard get the same controls.
   - Everything uses transform + opacity. It switches itself off for prefers-reduced-motion and the in-app Animation setting (reduce/none), and if
     IntersectionObserver is missing content simply stays visible. Content already in view when it appears is never hidden. */
(() => {
  "use strict";
  const root = document.documentElement, mq = matchMedia("(prefers-reduced-motion: reduce)");
  const fine = matchMedia("(hover: hover) and (pointer: fine)");
  const on = () => !mq.matches && root.dataset.motion !== "reduce" && root.dataset.motion !== "none";
  const TARGETS = ".sect-head,.mcard,.piece,.altcard,.look-panel,.mod,.guide-card,.day,.empty,.menu,.insight,.plan-card,.faceo,.tilebox";
  const seen = new WeakSet();
  const io = "IntersectionObserver" in window ? new IntersectionObserver(entries => {
    let n = 0;
    entries.forEach(e => {
      const el = e.target;
      if (e.isIntersecting) { el.style.transitionDelay = Math.min(n++, 5) * 70 + "ms"; el.classList.add("mo-in"); el.classList.remove("mo-top"); }
      else { el.style.transitionDelay = "0ms"; el.classList.remove("mo-in"); el.classList.toggle("mo-top", e.boundingClientRect.top < 0); }
    });
  }, { threshold: .08, rootMargin: "0px 0px -4% 0px" }) : null;
  function attach(scope) {
    if (!io || !on()) return;
    (scope || document).querySelectorAll(TARGETS).forEach(el => {
      if (seen.has(el) || el.closest(".reveal") || el.closest("dialog")) return;
      seen.add(el);
      const r = el.getBoundingClientRect();
      el.classList.add("mo-r");
      if (r.top < innerHeight * .96 && r.bottom > 0) el.classList.add("mo-in", "mo-now"); // already visible: never hide it
      io.observe(el);
    });
  }
  let queued = false;
  const schedule = () => { if (queued) return; queued = true; requestAnimationFrame(() => { queued = false; attach(document.querySelector("main")); }); };
  function magnet(e) {
    const b = e.currentTarget, r = b.getBoundingClientRect();
    const x = (e.clientX - (r.left + r.width / 2)) / r.width, y = (e.clientY - (r.top + r.height / 2)) / r.height;
    b.style.transform = `translate(${(x * 8).toFixed(1)}px,${(y * 6).toFixed(1)}px)`;
  }
  const unmagnet = e => { e.currentTarget.style.transform = ""; };
  function tilt(e) {
    const el = e.currentTarget, r = el.getBoundingClientRect();
    const x = (e.clientX - r.left) / r.width - .5, y = (e.clientY - r.top) / r.height - .5;
    el.style.setProperty("--ry", (x * 5).toFixed(2) + "deg"); el.style.setProperty("--rx", (-y * 5).toFixed(2) + "deg");
  }
  const untilt = e => { e.currentTarget.style.setProperty("--ry", "0deg"); e.currentTarget.style.setProperty("--rx", "0deg"); };
  function pointerFx(scope) {
    if (!fine.matches || !on()) return;
    (scope || document).querySelectorAll(".btn.primary:not([data-mg]),.top-actions .btn.add:not([data-mg])").forEach(b => { b.dataset.mg = "1"; b.addEventListener("pointermove", magnet); b.addEventListener("pointerleave", unmagnet); });
    (scope || document).querySelectorAll(".piece .ph:not([data-tl]),.item-hero .ph:not([data-tl]),.lookcard .ph:not([data-tl])").forEach(p => { p.dataset.tl = "1"; p.classList.add("tilt"); p.addEventListener("pointermove", tilt); p.addEventListener("pointerleave", untilt); });
  }
  function start() {
    const m = document.querySelector("main"); if (!m) return;
    attach(m); pointerFx(m);
    new MutationObserver(() => { schedule(); pointerFx(m); }).observe(m, { childList: true, subtree: true });
    addEventListener("hashchange", () => { schedule(); });
    mq.addEventListener && mq.addEventListener("change", () => { if (!on()) document.querySelectorAll(".mo-r").forEach(el => el.classList.add("mo-in")); });
  }
  root.classList.add("mo-ready");
  document.readyState === "loading" ? document.addEventListener("DOMContentLoaded", start) : start();
})();
