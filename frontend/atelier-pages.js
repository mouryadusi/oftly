/* OFTLY Atelier pages: Home and the outfit presentation. Loaded last; replaces the legacy renderers
   (pages.today, renderGen) while reusing their data layer (api, GEN, generate, ACTIONS) untouched.
   Nothing here talks to a new endpoint: every button maps to an API call that already existed. */
(() => {
  "use strict";
  const $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const initial = n => (String(n || "").trim()[0] || "·").toUpperCase();
  const HEARTI = typeof HEART !== "undefined" ? HEART : "♥";
  const hex = c => (typeof FX !== "undefined" && FX.hex ? FX.hex(c) : "#ccc");
  const when = o => GEN.occ ? cap(GEN.occ) : ((o.items[0] && o.items[0].occasions && o.items[0].occasions[0]) || "everyday");

  /* ---------- shared garment card (used by Home rails and Wardrobe) ---------- */
  window.atCard = (it, o = {}) => `<a class="at-card" href="#/item/${it.id}" data-id="${it.id}">
    <span class="at-card-ph">${img(it)}${it.favorite ? `<i class="at-fav" aria-label="Favourite">${HEARTI}</i>` : ""}</span>
    <span class="at-card-meta"><b>${esc(it.name)}</b><small>${esc([it.category_label || catLabel(it.category), o.extra || (it.primary_color ? cap(it.primary_color) : "")].filter(Boolean).join(" · "))}</small></span></a>`;

  /* ---------- outfit presentation (replaces renderGen) ---------- */
  const piece = (o, it, i, big) => `<figure class="st-piece${big ? " big" : ""}">
    <a class="st-ph" href="#/item/${it.id}" aria-label="Open ${esc(it.name)}">${img(it)}</a>
    <figcaption><span><b>${esc(it.name)}</b><small>${esc(noteOf(o, it.id) || (it.category_label || ""))}</small></span>
    <button class="st-swap" type="button" data-act="swap" data-i="${i}" data-id="${it.id}" aria-label="Replace ${esc(it.name)}">Replace</button></figcaption></figure>`;

  window.atStage = (o, i = 0) => {
    const s = o.style, cols = [...new Set(o.items.map(x => x.primary_color).filter(Boolean))].slice(0, 5);
    const form = Math.round(o.items.reduce((a, x) => a + (x.formality || 3), 0) / Math.max(1, o.items.length));
    const w = GEN.weather, wx = w && w.available ? `${Math.round(w.temp_c)}°, ${({ winter: "cold", autumn: "cool", spring: "mild", summer: "hot" })[w.band] || ""}` : "";
    const sug = (o.suggested_additions || []).map(a => `<figure class="st-piece sug"><div class="st-ph" role="img" aria-label="Idea, not in your wardrobe: ${esc(a.label)}">${OFTLY_CATS.icon(a.slot === "shoes" ? "shoes" : a.slot === "bottom" ? "pants" : "shirts")}</div><figcaption><span><b>${esc(cap(a.label))}</b><small><em>Idea, not in your wardrobe.</em> ${esc(a.reason)}</small></span></figcaption></figure>`).join("");
    const [first, ...rest] = o.items;
    return `<article class="stage st" data-ref="${esc(o.signature)}">
      <div class="st-pieces n${Math.min(4, o.items.length)}">${first ? piece(o, first, i, true) : ""}${rest.map(x => piece(o, x, i, false)).join("")}${sug}</div>
      <div class="st-panel look-panel">
        <p class="at-eyebrow">${esc(when(o))} · ${esc(FORMAL[form] || "Smart casual")}${wx ? " · " + esc(wx) : ""}</p>
        <h2 class="st-title look-title">${esc(s.title)}</h2>
        <p class="st-story">${esc(s.story || s.intention)}</p>
        <div class="st-cols" aria-label="Colour story"><span class="swatches" aria-hidden="true">${cols.map(c => `<i style="background:${hex(c)}"></i>`).join("")}</span><span>${esc(s.colour_story || cols.map(cap).join(", ") || "Colours not set")}</span></div>
        ${o.complete === false ? `<p class="st-note"><b>Built from what you own.</b> Missing: ${esc(o.missing.join(", "))}. Dashed pieces are ideas only.</p>` : ""}
        ${(s.why_for_you || []).length ? `<div class="st-why"><h3>Why it works</h3><ul>${s.why_for_you.slice(0, 3).map(t => `<li>${esc(t)}</li>`).join("")}</ul></div>` : ""}
        <div class="st-actions look-actions">
          <button class="at-btn primary" type="button" data-act="wearnew" data-i="${i}">Wear this</button>
          <button class="at-btn heart" type="button" data-act="save" data-i="${i}" aria-pressed="false" aria-label="Save this look">${HEARTI}<span>Save</span></button>
          <button class="at-btn" type="button" data-act="plannew" data-i="${i}">Add to planner</button>
        </div>
        <div class="st-sub"><button class="at-link" type="button" data-act="more">Shuffle</button><button class="at-link" type="button" data-act="reject" data-i="${i}">Not for me</button><button class="at-link" type="button" data-act="why" data-i="${i}">Full explanation</button></div>
      </div></article>`;
  };

  const altCard = (o, k) => `<button class="st-alt" type="button" data-act="promote" data-i="${k}" aria-label="Show ${esc(o.style.title)}"><span class="st-alt-ph">${o.items.slice(0, 3).map(x => `<span>${img(x)}</span>`).join("")}</span><b>${esc(o.style.title)}</b><small>${o.items.length} pieces</small></button>`;

  const state = (title, body, actions) => `<div class="at-empty"><h3>${esc(title)}</h3><p>${body}</p><div class="at-empty-actions">${actions}</div></div>`;

  window.renderGen = function renderGen() {
    const el = $("#gen"); if (!el) return;
    if (!GEN.list.length && GEN.error) { el.innerHTML = state("We couldn’t build your outfits", esc(GEN.error), `<button class="at-btn primary" data-act="more">Try again</button><a class="at-btn" href="#/wardrobe">Open wardrobe</a>`); return; }
    if (!GEN.list.length && GEN.ideas && GEN.ideas.length) {
      el.innerHTML = `<div class="at-sec"><h2>Ideas to <em>start with</em></h2></div><p class="at-lead">${esc(GEN.msg || "Add a top, a bottom or a dress and OFTLY will style what you own.")} These are sample looks: nothing below is in your wardrobe.</p>
        <div class="st-ideas">${GEN.ideas.map(x => `<article class="st-idea"><h3>${esc(x.title)}</h3><p>${esc(x.about)}</p><p class="swatches" aria-label="Palette: ${esc(x.palette.join(", "))}">${x.palette.map(c => `<i style="background:${hex(c)}"></i>`).join("")}</p><ul>${x.pieces.map(t => `<li>${esc(t)}</li>`).join("")}</ul></article>`).join("")}</div>
        <div class="at-empty-actions"><a class="at-btn primary" href="#/add">Add a piece</a></div>`; return;
    }
    if (!GEN.list.length) {
      const d = GEN.diag, blocked = d && d.code !== "ok", steps = blocked ? d.next_steps || [] : [];
      const head = !d ? "No outfit to suggest yet" : d.code === "none_available" ? "Everything is resting" : blocked ? "Nearly there: a few pieces are missing" : "You’ve seen every outfit for now";
      const have = blocked ? `Available now: ${Object.entries(d.counts).filter(([, n]) => n).map(([k, n]) => `${n} ${esc(k)}`).join(", ") || "nothing"}. ` : "";
      el.innerHTML = state(head, esc(GEN.msg || (d && d.message) || "OFTLY has no outfit to suggest right now.") + " " + have + (steps.length ? `<br>${steps.map(esc).join("<br>")}` : ""), `<button class="at-btn primary" data-act="more">Start again</button><a class="at-btn" href="#/add">Add clothing</a>`); return;
    }
    el.innerHTML = `${atStage(GEN.list[0])}
      ${GEN.list.length > 1 ? `<div class="at-sec"><h2>More ways to <em>wear it</em></h2></div><div class="st-alts rail-x">${GEN.list.slice(1).map((o, k) => altCard(o, k + 1)).join("")}</div>` : ""}
      ${GEN.msg ? `<p class="at-lead" style="font-size:.9rem">${esc(GEN.msg)}</p>` : ""}`;
    FX.after(el);
  };


  /* ---------- weather strip: one calm line, honest when unavailable ---------- */
  window.renderWx = function renderWx() {
    const el = $("#wxcard"); if (!el) return; const w = GEN.weather;
    if (!PREFS.use_weather) el.innerHTML = `<p><b>Plan around the forecast.</b> Turn weather on and OFTLY styles for the temperature and rain where you are going. Only the place name is sent to Open-Meteo.</p><button class="at-link" type="button" data-act="wxon">Turn weather on</button>`;
    else if (w && w.available) el.innerHTML = `<p><b>${esc(w.city)}${w.country ? ", " + esc(w.country) : ""}</b> · ${Math.round(w.temp_c)}° ${esc(({ winter: "cold", autumn: "cool", spring: "mild", summer: "hot" })[w.band] || "")}${w.rain_chance != null ? ` · ${Math.round(w.rain_chance)}% rain` : ""}${w.wind_kph != null ? ` · wind ${Math.round(w.wind_kph)} km/h` : ""}</p><small>${esc(w.source || "")}</small>`;
    else el.innerHTML = `<p><b>No forecast right now.</b> ${esc((w && w.reason) || (GEN.place ? "Weather is unavailable." : "Add a destination, or set a home city in Settings."))} Styling continues without it; OFTLY will not guess.</p>`;
    FX.after(el);
  };

  /* ---------- add to planner: save the look, then choose a day ---------- */
  const dayChoices = () => Array.from({ length: 7 }, (_, k) => { const d = new Date(Date.now() + k * 864e5); return { iso: iso(d), label: k === 0 ? "Today" : k === 1 ? "Tomorrow" : d.toLocaleDateString(undefined, { weekday: "long" }), sub: d.toLocaleDateString(undefined, { day: "numeric", month: "short" }) }; });
  Object.assign(ACTIONS, {
    async plannew({ i }) {
      const o = GEN.list[+i];
      const d = sheet(`<h2>Add to planner</h2><p class="at-lead" style="font-size:.95rem">${esc(o.style.title)}. Pick the day you plan to wear it.</p>
        <div class="at-days">${dayChoices().map(x => `<button type="button" class="at-day" data-d="${x.iso}"><b>${esc(x.label)}</b><small>${esc(x.sub)}</small></button>`).join("")}</div>
        <div class="at-sheet-foot"><button class="at-btn" type="button" data-close>Cancel</button></div>`);
      d.querySelector("[data-close]").onclick = closeSheet;
      d.querySelectorAll("[data-d]").forEach(b => b.onclick = guard(async () => {
        b.disabled = true;
        const saved = await api("/outfits", { method: "POST", body: { name: o.style.title || "", item_ids: o.item_ids, score: o.score, reason: o.reason } });
        await api("/calendar", { method: "POST", body: { date: b.dataset.d, outfit_id: saved.id } });
        closeSheet(); toast(`Planned for ${b.querySelector("b").textContent.toLowerCase()}`);
      }));
    },
  });

  /* ---------- Home ---------- */
  const longDate = d => d.toLocaleDateString(undefined, { weekday: "long", day: "numeric", month: "long" });
  async function pageHome() {
    document.body.dataset.page = "today";
    const [sum, recent, saved] = await Promise.all([api("/summary"), api("/items?sort=recent&page_size=8"), api("/outfits")]);
    if (!PREFS.walkthrough_done) { location.hash = "#/start"; return; }
    const now = new Date(), name = PREFS.preferred_name;
    const head = `<header class="hm-head"><div><p class="at-eyebrow">${esc(longDate(now))}</p><h1 class="at-display">${greeting(now, name)}</h1><p class="at-lead">${esc(dayLine(now))}</p></div>
      <a class="hm-me" href="#/profile" aria-label="Your profile"><span aria-hidden="true">${esc(initial(name))}</span></a></header>`;
    if (!sum.total) {
      main.innerHTML = `<div class="hm">${head}<div class="hm-first"><h2>Start with <em>one piece.</em></h2><p class="at-lead">Add a top, a bottom or a pair of shoes and OFTLY begins styling what you own. Until then, here is some inspiration.</p><div class="at-empty-actions"><a class="at-btn primary lg" href="#/add">Add your first piece</a>${CFG.demo_enabled ? `<button class="at-btn" data-act="demo">Load sample items (testing only)</button>` : ""}</div></div><div id="gen"></div></div>`;
      GEN.list = []; await generate(); return;
    }
    if (!GEN.init) { GEN.occ = PREFS.default_occasion || ""; GEN.init = true; }
    const days = Array.from({ length: 7 }, (_, k) => k === 0 ? "Today" : k === 1 ? "Tomorrow" : new Date(Date.now() + k * 864e5).toLocaleDateString(undefined, { weekday: "long" }));
    const occ = ["", "casual", "work", "party", "date", "formal", "travel", "wedding"];
    const rail = (id, title, link, inner) => `<section class="hm-sec" aria-labelledby="${id}"><div class="at-sec"><h2 id="${id}">${title}</h2>${link}</div>${inner}</section>`;
    main.innerHTML = `<div class="hm">${head}
      <div class="hm-occ" role="group" aria-label="Dress for">${occ.map(o => `<button type="button" class="chip${GEN.occ === o ? " on" : ""}" data-occ="${o}" aria-pressed="${GEN.occ === o}">${o ? cap(o) : "Anything"}</button>`).join("")}<button type="button" class="chip ghost" id="openplan">Plan a place or day</button></div>
      <aside class="at-wx" id="wxcard" aria-live="polite"></aside>
      <section class="hm-today" aria-label="Today’s outfit"><div id="gen" aria-live="polite"><div class="skeleton" style="min-height:420px"></div></div></section>
      ${rail("hm-new", "Recently <em>added</em>", `<a class="at-link" href="#/wardrobe">Open wardrobe (${sum.total})</a>`, recent.items.length ? `<div class="hm-rail rail-x">${recent.items.map(it => atCard(it)).join("")}</div>` : `<p class="at-lead">Nothing here yet.</p>`)}
      ${rail("hm-saved", "Saved <em>outfits</em>", `<a class="at-link" href="#/outfits">See all</a>`, saved.length ? `<div class="hm-saved rail-x">${saved.slice(0, 8).map(o => `<a class="st-alt" href="#/outfit/${o.id}"><span class="st-alt-ph">${o.items.slice(0, 3).map(x => `<span>${img(x)}</span>`).join("")}</span><b>${esc(o.name || "Outfit " + o.id)}</b><small>${o.items.length} pieces</small></a>`).join("")}</div>` : `<p class="at-lead">Save a look you love and it will wait for you here.</p>`)}
      <section class="hm-stylist" aria-labelledby="hm-st"><div><p class="at-eyebrow">Your stylist</p><h2 id="hm-st">Ask for a <em>look.</em></h2><p class="at-lead">Describe the day, a piece you want to build around, or a mood.</p></div>
        <form id="askbox" class="hm-ask" role="search"><label class="sr" for="askbar">Ask for a look</label><input id="askbar" maxlength="300" placeholder="Style my white shirt for work"><button class="at-btn primary" type="submit">Ask</button></form>
        <div class="hm-links"><a class="at-link" href="#/ask">Open the styling studio</a><a class="at-link" href="#/planner">Open planner</a><a class="at-link" href="#/log">Log what you wore</a></div></section></div>`;
    const apply = () => { GEN.seen = []; closeSheet(); return guard(generate)(); };
    $("#askbox").onsubmit = e => { e.preventDefault(); const v = $("#askbar").value.trim(); if (v) location.hash = `#/ask?q=${encodeURIComponent(v)}`; };
    $$("[data-occ]", $(".hm-occ")).forEach(b => b.onclick = () => { GEN.occ = b.dataset.occ; GEN.seen = []; $$("[data-occ]", $(".hm-occ")).forEach(x => { const on = x === b; x.classList.toggle("on", on); x.setAttribute("aria-pressed", on); }); $("#gen").setAttribute("aria-busy", "true"); guard(generate)(); });
    $("#openplan").onclick = () => {
      const d = sheet(`<h2>Plan a look</h2><form id="plan" class="f"><label>Destination<input id="dest" list="dests" maxlength="80" autocomplete="off" placeholder="${esc(PREFS.city || "City or place")}" value="${esc(GEN.dest)}"></label>
        <label>When<select id="day">${days.map((x, k) => `<option value="${k}" ${GEN.day === k ? "selected" : ""}>${esc(x)}</option>`).join("")}</select></label><datalist id="dests">${RECENT().map(x => `<option value="${esc(x)}">`).join("")}</datalist>
        <div class="wide row"><button class="at-btn primary" type="submit">Style me</button>${PREFS.city ? `<button type="button" class="at-btn" id="home">Use ${esc(PREFS.city)}</button>` : ""}<button type="button" class="at-btn" data-close>Cancel</button></div></form>`);
      d.querySelector("[data-close]").onclick = closeSheet;
      d.querySelector("#plan").onsubmit = e => { e.preventDefault(); GEN.dest = $("#dest").value.trim(); GEN.day = +$("#day").value; remember(GEN.dest); apply(); };
      d.querySelector("#home")?.addEventListener("click", () => { GEN.dest = ""; GEN.day = +$("#day").value; apply(); });
    };
    FX.after(main); renderWx(); if (GEN.list.length) renderGen(); else await generate();
  }
  pages.today = pageHome;

  /* ---------- Wardrobe ---------- */
  const store = { get: k => { try { return localStorage.getItem(k); } catch (e) { return null; } }, set: (k, v) => { try { localStorage.setItem(k, v); } catch (e) { /* private mode */ } } };
  const SORT_LABEL = { recent: "Recently added", name: "Name", most_worn: "Most worn", least_worn: "Least worn" };
  const IC = { grid: '<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.6" aria-hidden="true"><rect x="4" y="4" width="6.5" height="6.5" rx="1.2"/><rect x="13.5" y="4" width="6.5" height="6.5" rx="1.2"/><rect x="4" y="13.5" width="6.5" height="6.5" rx="1.2"/><rect x="13.5" y="13.5" width="6.5" height="6.5" rx="1.2"/></svg>',
    list: '<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" aria-hidden="true"><path d="M4 7h16M4 12h16M4 17h16"/></svg>',
    more: '<svg viewBox="0 0 24 24" width="18" height="18" fill="currentColor" aria-hidden="true"><circle cx="5" cy="12" r="1.6"/><circle cx="12" cy="12" r="1.6"/><circle cx="19" cy="12" r="1.6"/></svg>',
    search: '<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" aria-hidden="true"><circle cx="11" cy="11" r="6.5"/><path d="M16 16l4 4"/></svg>',
    heart: '<svg viewBox="0 0 24 24" width="17" height="17" fill="none" stroke="currentColor" stroke-width="1.7" aria-hidden="true"><path d="M12 20s-7-4.4-7-10a4 4 0 017-2.6A4 4 0 0119 10c0 5.600-7 10-7 10z"/></svg>' };
  const wdCard = (it, view) => {
    const meta = [it.category_label || catLabel(it.category), it.primary_color ? cap(it.primary_color) : ""].filter(Boolean).join(" · ");
    const worn = it.wear_count ? `Worn ${it.wear_count}×` : "Not worn yet";
    const stat = it.status && it.status !== "available" ? `<span class="wd-stat">${esc(cap(it.status))}</span>` : "";
    return `<div class="wd-item" data-id="${it.id}"><a class="wd-link" href="#/item/${it.id}" aria-label="${esc(it.name)}${it.favorite ? ", favourite" : ""}">
      <span class="wd-ph">${img(it)}${stat}</span><span class="wd-meta"><b>${esc(it.name)}</b><small>${esc(meta)}</small>${view === "list" ? `<small class="wd-worn">${esc(worn)}</small>` : ""}</span></a>
      <button class="wd-fav" type="button" data-act="wdfav" data-id="${it.id}" data-v="${it.favorite ? 0 : 1}" aria-pressed="${!!it.favorite}" aria-label="${it.favorite ? "Remove from favourites" : "Add to favourites"}: ${esc(it.name)}">${IC.heart}</button>
      <button class="wd-more" type="button" data-act="wdmore" data-id="${it.id}" aria-label="Manage ${esc(it.name)}">${IC.more}</button></div>`;
  };
  Object.assign(ACTIONS, {
    async wdfav({ id, v }, btn) {
      await api(`/items/${id}`, { method: "PATCH", body: { favorite: v === "1" } });
      const on = v === "1"; btn.dataset.v = on ? 0 : 1; btn.setAttribute("aria-pressed", on);
      btn.setAttribute("aria-label", (on ? "Remove from favourites" : "Add to favourites") + btn.getAttribute("aria-label").replace(/^[^:]*/, ""));
      toast(on ? "Added to favourites" : "Removed from favourites");
    },
    async wdmore({ id }) {
      const el = document.querySelector(`.wd-item[data-id="${id}"] .wd-meta b`), name = el ? el.textContent : "this piece";
      const d = sheet(`<h2>${esc(name)}</h2><div class="wd-menu"><a class="at-btn" href="#/item/${id}" id="wd-open">Open and edit</a>
        <button class="at-btn danger" type="button" id="wd-del">Delete…</button><button class="at-btn" type="button" data-close>Cancel</button></div>
        <div class="wd-confirm" hidden><p><b>Delete “${esc(name)}”?</b> Saved outfits that use it will lose this piece. This can’t be undone.</p><div class="wd-menu"><button class="at-btn danger" type="button" id="wd-yes">Yes, delete</button><button class="at-btn" type="button" id="wd-no">Keep it</button></div></div>`);
      d.querySelector("[data-close]").onclick = closeSheet; d.querySelector("#wd-open").onclick = closeSheet;
      const menu = d.querySelector(".wd-menu"), conf = d.querySelector(".wd-confirm");
      d.querySelector("#wd-del").onclick = () => { menu.hidden = true; conf.hidden = false; d.querySelector("#wd-no").focus(); };
      d.querySelector("#wd-no").onclick = () => { conf.hidden = true; menu.hidden = false; };
      d.querySelector("#wd-yes").onclick = guard(async () => { await api(`/items/${id}`, { method: "DELETE" }); closeSheet(); toast("Piece deleted"); window.dispatchEvent(new CustomEvent("wd-refresh")); });
    },
  });

  async function pageWardrobe(_, q) {
    document.body.dataset.page = "wardrobe";
    const f = { q: "", category: "", color: "", brand: "", style: "", occasion: "", season: "", favorite: "", status: "", sort: "recent", unworn_days: "", palette: "", min_formality: "", page: 1, ...q };
    const FK = ["color", "brand", "style", "occasion", "favorite", "status", "unworn_days", "min_formality", "palette"];
    let view = store.get("oftly.wd.view") === "list" ? "list" : "grid";
    const fac = await api("/facets");
    const nOn = () => FK.filter(k => f[k] !== "").length;
    const grp = groupOf(f.category), gdef = GROUPS.find(x => x[0] === grp), subs = gdef ? gdef[2].split(",").length > 1 || grp === "accessories" : false;
    const subIds = !subs ? [] : grp === "accessories" ? ["accessories", ...CATS.filter(c => c.parent).map(c => c.id)] : gdef[2].split(",");
    main.innerHTML = `<div class="wd">
      <header class="wd-head"><div><p class="at-eyebrow">Your wardrobe</p><h1 class="at-display">Everything you <em>own.</em></h1><p class="at-lead" id="wd-count" aria-live="polite">Loading your pieces…</p></div><a class="at-btn primary" href="#/add">Add clothing</a></header>
      <div class="wd-bar">
        <label class="at-search"><span class="sr">Search your wardrobe</span>${IC.search}<input id="wq" type="search" value="${esc(f.q)}" placeholder="Search by name, brand or type" maxlength="80" autocomplete="off"></label>
        <label class="at-select"><span class="sr">Sort by</span><select id="wsort">${Object.entries(SORT_LABEL).map(([k, l]) => `<option value="${k}" ${f.sort === k ? "selected" : ""}>${l}</option>`).join("")}</select></label>
        <button class="at-btn" type="button" id="fbtn">Filters<span class="wd-n" id="fcount" ${nOn() ? "" : "hidden"}>${nOn()}</span></button>
        <div class="wd-view" role="group" aria-label="Layout"><button type="button" data-view="grid" aria-pressed="${view === "grid"}" aria-label="Grid view">${IC.grid}</button><button type="button" data-view="list" aria-pressed="${view === "list"}" aria-label="List view">${IC.list}</button></div></div>
      <div class="wd-cats" role="navigation" aria-label="Categories"><a class="chip${f.category ? "" : " on"}" href="#/wardrobe"${f.category ? "" : ' aria-current="true"'}>All</a>${GROUPS.map(([k, l, ids]) => `<a class="chip${grp === k ? " on" : ""}" href="#/wardrobe?category=${ids}"${grp === k ? ' aria-current="true"' : ""}>${l}</a>`).join("")}</div>
      ${subs ? `<div class="wd-cats sub" role="navigation" aria-label="${esc(gdef[1])} types">${subIds.map(id => `<a class="chip${f.category === id ? " on" : ""}" href="#/wardrobe?category=${id}">${id === "accessories" ? "All accessories" : esc(catLabel(id))}</a>`).join("")}</div>` : ""}
      <div id="wd-res" class="wd-res" aria-live="polite"></div></div>`;
    const params = () => new URLSearchParams(Object.entries(f).filter(([, v]) => v !== "" && v !== false));
    let loaded = [];
    const paint = r => {
      const hasFilter = f.q || f.category || nOn();
      $("#wd-count").textContent = r.total ? `${r.total} ${r.total === 1 ? "piece" : "pieces"}${hasFilter ? " match" : ""}` : (hasFilter ? "No matches" : "Nothing here yet");
      $("#fcount").hidden = !nOn(); $("#fcount").textContent = nOn();
      if (!r.total) {
        $("#wd-res").innerHTML = hasFilter
          ? `<div class="at-empty"><h3>No pieces match</h3><p>Try removing a filter, or search for something else.</p><div class="at-empty-actions"><button class="at-btn" type="button" id="wd-clear">Clear search and filters</button><a class="at-btn primary" href="#/add">Add clothing</a></div></div>`
          : `<div class="at-empty"><h3>Your wardrobe starts with one piece</h3><p>Photograph something you wear often, or pick photos from your gallery. OFTLY keeps your original photo and organises the details for you.</p><div class="at-empty-actions"><a class="at-btn primary lg" href="#/add">Add your first piece</a></div></div>`;
        const c = $("#wd-clear"); if (c) c.onclick = () => { location.hash = "#/wardrobe"; }; return;
      }
      $("#wd-res").innerHTML = `<div class="wd-grid ${view}">${loaded.map(it => wdCard(it, view)).join("")}</div>${r.page < r.pages ? `<div class="wd-more-row"><button class="at-btn" type="button" id="wd-next">Show more (${r.total - loaded.length} left)</button></div>` : ""}`;
      const nx = $("#wd-next"); if (nx) nx.onclick = guard(async () => { f.page = r.page + 1; await draw(true); });
    };
    const draw = async append => {
      const r = await api("/items?" + params());
      loaded = append ? loaded.concat(r.items) : r.items; paint(r);
    };
    window.addEventListener("wd-refresh", () => { if (document.body.dataset.page === "wardrobe") { f.page = 1; guard(draw)(); } }, { once: true });
    $$("[data-view]").forEach(b => b.onclick = () => { view = b.dataset.view; store.set("oftly.wd.view", view); $$("[data-view]").forEach(x => x.setAttribute("aria-pressed", x === b)); const g = $(".wd-grid"); if (g) { g.className = "wd-grid " + view; g.innerHTML = loaded.map(it => wdCard(it, view)).join(""); } });
    $("#wsort").onchange = e => { f.sort = e.target.value; f.page = 1; guard(draw)(); };
    let t; $("#wq").addEventListener("input", e => { f.q = e.target.value; f.page = 1; clearTimeout(t); t = setTimeout(guard(draw), 250); });
    $("#fbtn").onclick = () => {
      const sel = (n, l, list, blank = "Any") => `<label>${l}<select name="${n}">${opts(list, f[n], blank)}</select></label>`;
      const d = sheet(`<h2>Filters</h2><form class="f" id="flt">
        ${sel("color", "Colour", fac.colors)}<label>Brand<input name="brand" list="brands" value="${esc(f.brand)}"></label><datalist id="brands">${fac.brands.map(b => `<option value="${esc(b)}">`).join("")}</datalist>
        ${sel("occasion", "Occasion", OCC)}${sel("style", "Style", STYLES)}
        <label>Formality<select name="min_formality"><option value="">Any</option><option value="4" ${f.min_formality === "4" ? "selected" : ""}>Dressy or formal</option></select></label>
        <label>Show<select name="favorite"><option value="">Everything</option><option value="true" ${f.favorite === "true" ? "selected" : ""}>Favourites only</option></select></label>
        <label>Worn<select name="unworn_days"><option value="">Any</option><option value="30" ${f.unworn_days === "30" ? "selected" : ""}>Not worn in 30 days</option><option value="60" ${f.unworn_days === "60" ? "selected" : ""}>Not worn in 60 days</option></select></label>
        ${sel("status", "Status", ["available", "laundry", "retired"])}
        <div class="wide row"><button class="at-btn primary" type="submit">Show pieces</button><button class="at-btn" type="button" id="fclear">Clear all</button></div></form>`);
      d.querySelector("#flt").onsubmit = e => { e.preventDefault(); [...d.querySelectorAll("#flt select,#flt input")].forEach(x => { if (x.name) f[x.name] = x.value; }); f.page = 1; closeSheet(); guard(draw)(); };
      d.querySelector("#fclear").onclick = () => { FK.forEach(k => f[k] = ""); f.page = 1; closeSheet(); guard(draw)(); };
    };
    await draw();
  }
  pages.wardrobe = pageWardrobe;
})();
