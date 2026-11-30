/* OFTLY categories: custom icons, the swipe picker, the "Edit categories" sheet, gender setup, and photo preparation for upload.
   Loaded before app.js; uses app.js globals (CATS, PREFS, api, esc, guard, toast, $) only when called. No dependencies. */
(function () {
  const S = 'viewBox="0 0 48 48" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false"';
  const ICONS = {
    jackets: '<path d="M17 6 7 11l2 26 6-1.500V42h18V35.500l6 1.500 2-26-10-5-7 7z"/><path d="M24 13v29M17 6l7 7 7-7"/>',
    coats: '<path d="M17 5 7 10l2 33h9l1-20h10l1 20h9l2-33-10-5-7 8z"/><path d="M24 13v10M17 5l7 8 7-8"/>',
    traditional: '<path d="M18 5l6 6 6-6 4 4-2 8 1 26H15l1-26-2-8z"/><path d="M24 11v31M18 20h12"/>',
    other_clothing: '<path d="M16 8h16l6 12-6 3v19H16V23l-6-3z"/>',
    shirts: '<path d="M17 6 7 11l3 25 5-1.5 1-14V42h16V20.5l1 14 5 1.5 3-25-10-5c-1.5 3-4 5-7 5s-5.5-2-7-5z"/><path d="M24 11v31M24 11l-4-5M24 11l4-5"/><circle cx="24" cy="18" r=".6"/><circle cx="24" cy="25" r=".6"/><circle cx="24" cy="32" r=".6"/>',
    tshirts: '<path d="M16 7 4 13l4.5 8L14 18.5V41h20V18.5l5.5 2.500 4.5-8L32 7c-1 3.500-4 5.5-8 5.5S17 10.500 16 7z"/><path d="M16 7c1 4 4 6 8 6s7-2 8-6" stroke-dasharray="0"/>',
    tops_blouses: '<path d="M16 5l8 11 8-11 5 5-3 9-4 1.5L33 42H15l2-11.5-4-1.5-3-9z"/><path d="M17 31c4 2 10 2 14 0M24 16v6"/>',
    pants: '<path d="M14 5h20l3 37h-9.500L24 20l-3.500 22H11z"/><path d="M14 10h20M24 10v10"/>',
    jeans_shorts: '<path d="M12 7h24l4 26H27.5L24 22l-3.500 11H8z"/><path d="M12 12h24M24 12v10M15 17c3 0 4 1 5 3"/>',
    skirts: '<path d="M16 8h16l9 33H7z"/><path d="M16 14h16M20 14l-4 27M28 14l4 27M24 14v27"/>',
    dresses: '<path d="M18 4l6 8 6-8 2 12-4.5 5L41 43H7l9.500-22L12 16z" transform="translate(0 0)"/><path d="M16.500 21h15"/>',
    shoes: '<path d="M5 31c7 0 8-8 10-13l5 4c3 2 8 3.500 14 5 5 1.200 8 3 8 7v2H5z"/><path d="M5 37h38M20 22l3-3M25 25l3-3M30 27l3-3"/>',
    bags: '<path d="M10 18h28l3 24H7z"/><path d="M17 18v-5a7 7 0 0 1 14 0v5M14 26h20"/>',
    accessories: '<path d="M7 33c0-4 5-6 17-6s17 2 17 6-7 6-17 6S7 37 7 33z"/><path d="M14.5 28.500C14.5 18 18 12 24 12s9.500 6 9.500 16.500M15 25h18"/>',
    watches: '<path d="M18 5h12l1.5 8h-15zM18 43h12l1.5-8h-15z"/><circle cx="24" cy="24" r="11"/><path d="M24 17.500V24l4.5 3"/>',
    sunglasses: '<circle cx="13.5" cy="28" r="7.500"/><circle cx="34.5" cy="28" r="7.500"/><path d="M21 27c2-2.500 4-2.500 6 0M6 27l-2-7M42 27l2-7"/>',
    jewelry: '<path d="M14 13h20l7 9-17 20L7 22z"/><path d="M7 22h34M18 13l6 9 6-9M24 22v20"/>',
    belts: '<rect x="4" y="17" width="40" height="14" rx="2"/><rect x="18" y="13.5" width="12" height="21" rx="2.500"/><path d="M24 24h5M9 24h.1M13 24h.1"/>',
  };
  const parentOf = id => { const c = (typeof CATS !== "undefined" ? CATS : []).find(x => x.id === id); return c && c.parent ? c.parent : ""; };
  const icon = (id, cls = "") => `<svg class="cico ${cls}" ${S}>${ICONS[id] || ICONS[parentOf(id)] || ICONS.accessories}</svg>`;
  const CHILD_LABEL = { shoes: "Any footwear", accessories: "Any accessory", watches: "Watches", sunglasses: "Glasses & sunglasses", jewelry: "Jewelry", belts: "Belts" };
  const E = s => (window.esc ? window.esc(s) : String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c])));
  const tops = () => CATS.filter(c => !c.parent);
  const kids = (p = "accessories") => CATS.filter(c => c.parent === p);
  const topOf = id => { const c = CATS.find(x => x.id === id); return c ? (c.parent || c.id) : id; };
  const hidden = () => (typeof PREFS !== "undefined" && PREFS && PREFS.hidden_categories) || [];
  /* Clothes first, then shoes, then accessories; a category the person made keeps its place at the end. */
  const ORDER = ["shirts", "tshirts", "tops_blouses", "jackets", "coats", "dresses", "pants", "jeans_shorts", "skirts", "traditional", "other_clothing", "shoes", "bags", "accessories"];
  const rank = id => { const i = ORDER.indexOf(id); return i < 0 ? ORDER.length : i; };
  const shown = keep => tops().filter(c => !hidden().includes(c.id) || c.id === topOf(keep)).map((c, n) => [c, n]).sort((a, b) => rank(a[0].id) - rank(b[0].id) || a[1] - b[1]).map(x => x[0]);
  const reduce = () => document.documentElement.dataset.motion === "reduce" || matchMedia("(prefers-reduced-motion: reduce)").matches;

  /* ---------- the swipe picker ---------- */
  function picker(initial) {
    return `<div class="cp" data-cp><input type="hidden" name="category" value="${E(initial || "")}" data-cp-input>
      <div class="cp-head"><span class="cp-title" id="cp-t">Category <b aria-hidden="true">*</b></span><button type="button" class="link" data-cp-edit>Edit categories</button></div>
      <div class="cp-stage"><button type="button" class="cp-nav prev" aria-label="Previous category" data-cp-prev>‹</button>
        <div class="cp-track" role="radiogroup" aria-labelledby="cp-t" data-cp-track tabindex="-1"></div>
        <button type="button" class="cp-nav next" aria-label="Next category" data-cp-next>›</button></div>
      <p class="cp-hint muted" data-cp-hint>Swipe, tap or use the arrow keys to choose.</p>
      <div class="cp-sub" role="radiogroup" aria-label="Type of accessory" data-cp-sub hidden></div></div>`;
  }
  function mountPicker(root, onChange) {
    const input = root.querySelector("[data-cp-input]"), track = root.querySelector("[data-cp-track]"), sub = root.querySelector("[data-cp-sub]"), hint = root.querySelector("[data-cp-hint]");
    const nativeSet = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value").set;
    let value = input.value, user = false, timer = 0, progTimer = 0, programmatic = false;
    const render = () => {
      track.innerHTML = shown(value).map(c => `<button type="button" role="radio" class="cp-card" data-id="${c.id}" aria-checked="false" tabindex="-1">${icon(c.id)}<span>${E(c.label)}</span></button>`).join("");
      sync(false);
    };
    const cards = () => [...track.querySelectorAll(".cp-card")];
    const sync = center => {
      const t = topOf(value);
      cards().forEach((b, i) => { const on = b.dataset.id === t; b.setAttribute("aria-checked", on); b.classList.toggle("on", on); b.tabIndex = on || (!t && i === 0) ? 0 : -1; });
      const acc = t === "accessories" || t === "shoes";
      sub.hidden = !acc;
      if (acc) sub.innerHTML = [t, ...kids(t).map(k => k.id)].map(id => `<button type="button" role="radio" class="chip cp-chip ${value === id ? "on" : ""}" aria-checked="${value === id}" data-sub="${id}">${icon(id, "sm")}${E(CHILD_LABEL[id] || id)}</button>`).join("");
      hint.textContent = value ? `Chosen: ${(CATS.find(c => c.id === value) || {}).label || value}.` : "Swipe, tap or use the arrow keys to choose.";
      if (center) { const el = cards().find(b => b.dataset.id === t); if (el) { programmatic = true; user = false; clearTimeout(timer); clearTimeout(progTimer); track.scrollTo({ left: el.offsetLeft - (track.clientWidth - el.offsetWidth) / 2, behavior: reduce() ? "auto" : "smooth" }); progTimer = setTimeout(() => programmatic = false, 450); } }
    };
    const set = (id, { center = true, fire = true } = {}) => { value = id || ""; nativeSet.call(input, value); input.dataset.v = value; sync(center); if (fire) { input.dispatchEvent(new Event("change", { bubbles: true })); onChange && onChange(value); } };
    /* the importer and recogniser assign form.elements.category.value: keep the picker in step with it */
    Object.defineProperty(input, "value", { get: () => value, set: v => { if (v && !CATS.some(c => c.id === v)) return; value = v || ""; nativeSet.call(input, value); render(); sync(true); }, configurable: true });
    track.addEventListener("click", e => { const b = e.target.closest(".cp-card"); if (b) set(b.dataset.id === topOf(value) ? value : b.dataset.id); });
    sub.addEventListener("click", e => { const b = e.target.closest("[data-sub]"); if (b) set(b.dataset.sub, { center: false }); });
    ["pointerdown", "touchstart", "wheel"].forEach(ev => track.addEventListener(ev, () => user = true, { passive: true }));
    track.addEventListener("scroll", () => {                                   /* choose the card that settles in the centre, only after the person swiped */
      if (!user || programmatic) return; clearTimeout(timer);
      timer = setTimeout(() => {
        const mid = track.scrollLeft + track.clientWidth / 2; let best = null, d = 1e9;
        cards().forEach(b => { const x = Math.abs(b.offsetLeft + b.offsetWidth / 2 - mid); if (x < d) { d = x; best = b; } });
        if (best && best.dataset.id !== topOf(value)) set(best.dataset.id, { center: false }); user = false;
      }, 110);
    }, { passive: true });
    const step = dir => { const list = cards(), i = list.findIndex(b => b.dataset.id === topOf(value)); const n = list[Math.max(0, Math.min(list.length - 1, (i < 0 ? (dir > 0 ? -1 : list.length) : i) + dir))]; if (n) { set(n.dataset.id); n.focus({ preventScroll: true }); } };
    root.querySelector("[data-cp-prev]").onclick = () => step(-1); root.querySelector("[data-cp-next]").onclick = () => step(1);
    track.addEventListener("keydown", e => { if (e.key === "ArrowRight" || e.key === "ArrowDown") { e.preventDefault(); step(1); } else if (e.key === "ArrowLeft" || e.key === "ArrowUp") { e.preventDefault(); step(-1); } else if (e.key === "Home") { e.preventDefault(); const f = cards()[0]; if (f) set(f.dataset.id); } else if (e.key === "End") { e.preventDefault(); const l = cards().pop(); l && set(l.dataset.id); } });
    root.querySelector("[data-cp-edit]").onclick = () => editSheet(() => { render(); sync(true); });
    render(); requestAnimationFrame(() => sync(true));
    return { set, get: () => value };
  }

  /* ---------- "Edit categories": hide what you do not wear, bring it back any time ---------- */
  function editSheet(done) {
    const dlg = document.createElement("dialog"); dlg.className = "cp-sheet"; dlg.setAttribute("aria-labelledby", "cps-t");
    let hid = new Set(hidden());
    const draw = () => {
      dlg.innerHTML = `<form method="dialog"><h2 id="cps-t">Edit categories</h2><p class="muted">Tap a category to hide it from your lists, or to bring it back. Nothing is deleted and any item you already own stays in your wardrobe.</p>
      <div class="cp-grid">${tops().map(c => `<button type="button" class="cp-tile ${hid.has(c.id) ? "off" : "on"}" aria-pressed="${!hid.has(c.id)}" data-id="${c.id}">${icon(c.id)}<span>${E(c.label)}</span><em>${hid.has(c.id) ? "Hidden" : "Shown"}</em></button>`).join("")}</div>
      <p class="err" role="alert" data-err></p><div class="row"><button class="btn primary" value="save" data-save>Save</button><button class="btn" type="button" data-all>Show all</button><button class="btn" type="button" data-cancel>Cancel</button></div></form>`;
      dlg.querySelectorAll(".cp-tile").forEach(b => b.onclick = () => { hid.has(b.dataset.id) ? hid.delete(b.dataset.id) : hid.add(b.dataset.id); const f = b.dataset.id; draw(); dlg.querySelector(`[data-id="${f}"]`).focus(); });
      dlg.querySelector("[data-all]").onclick = () => { hid = new Set(); draw(); };
      dlg.querySelector("[data-cancel]").onclick = () => dlg.close();
      dlg.querySelector("[data-save]").onclick = async e => {
        e.preventDefault();
        if (tops().every(c => hid.has(c.id))) { dlg.querySelector("[data-err]").textContent = "Keep at least one category shown."; return; }
        try { PREFS = await api("/preferences", { method: "PUT", body: { hidden_categories: [...hid] } }); dlg.close(); toast("Categories updated"); done && done(); }
        catch (err) { dlg.querySelector("[data-err]").textContent = err.message; }
      };
    };
    draw(); document.body.append(dlg); dlg.addEventListener("close", () => dlg.remove()); dlg.showModal();
  }

  /* ---------- gender at sign-up (optional) ---------- */
  const GENDERS = [["male", "Male"], ["female", "Female"], ["other", "Others"]];
  const genderField = () => `<fieldset class="gf"><legend>Gender <small>(optional)</small></legend><div class="gf-row" role="radiogroup">${GENDERS.map(([v, l]) => `<label class="chip"><input type="radio" name="gender" value="${v}"><span>${l}</span></label>`).join("")}</div><small>Only used to tidy your starting categories. You can change any category later; nothing is ever locked.</small></fieldset>`;
  const normGender = g => ({ man: "male", woman: "female", male: "male", female: "female" }[g] || (g ? "other" : ""));
  async function applyGender(g) {                           /* a default, never a restriction */
    if (!g) return;
    const r = await api(`/categories/personalise?gender=${encodeURIComponent(g)}`);
    PREFS = await api("/preferences", { method: "PUT", body: { gender: g, hidden_categories: r.hidden_categories } });
  }

  /* ---------- photo preparation: orientation, size, HEIC ---------- */
  const MAXSIDE = 1600;
  async function preparePhoto(file) {
    const type = (file.type || "").toLowerCase(), heic = /hei[cf]/.test(type) || /\.hei[cf]$/i.test(file.name || "");
    if (!window.createImageBitmap) { if (heic) throw new Error("This browser can't read HEIC photos. Export it as JPEG and try again."); return file; }
    let bmp;
    try { bmp = await createImageBitmap(file, { imageOrientation: "from-image" }); }
    catch (e) { try { bmp = await createImageBitmap(file); } catch (e2) { throw new Error(heic ? "This browser can't read HEIC photos. On iPhone choose Most Compatible in Camera settings, or export the photo as JPEG." : "That file couldn't be read as a photo. Try a JPEG, PNG or WebP."); } }
    const k = Math.min(1, MAXSIDE / Math.max(bmp.width, bmp.height));
    if (k === 1 && !heic && file.size <= 3e6 && /jpe?g|png|webp/.test(type)) { bmp.close && bmp.close(); return file; }
    const c = document.createElement("canvas"); c.width = Math.round(bmp.width * k); c.height = Math.round(bmp.height * k);
    const g = c.getContext("2d"); g.fillStyle = "#fff"; g.fillRect(0, 0, c.width, c.height); g.drawImage(bmp, 0, 0, c.width, c.height); bmp.close && bmp.close();
    const blob = await new Promise(r => c.toBlob(r, "image/jpeg", 0.86));
    if (!blob) throw new Error("The photo couldn't be prepared. Try another one.");
    return new File([blob], (file.name || "photo").replace(/\.[^.]+$/, "") + ".jpg", { type: "image/jpeg" });
  }

  window.OFTLY_CATS = { icon, ICONS, picker, mountPicker, editSheet, genderField, applyGender, normGender, GENDERS, preparePhoto, topOf, shown };
})();
