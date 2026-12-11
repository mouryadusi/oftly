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
    GEN.colour = ""; GEN.style = "";                 // colour/style are studio choices: Home always shows the everyday looks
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

  /* ---------- Add clothing: photo first, then review, then done ---------- */
  const AIC = {
    gallery: '<svg viewBox="0 0 48 48" width="34" height="34" fill="none" stroke="currentColor" stroke-width="1.5" aria-hidden="true"><rect x="7" y="9" width="34" height="30" rx="4"/><circle cx="18" cy="20" r="3.2"/><path d="M8 35l10-9 7 6 6-5 10 9"/></svg>',
    camera: '<svg viewBox="0 0 48 48" width="34" height="34" fill="none" stroke="currentColor" stroke-width="1.5" aria-hidden="true"><path d="M8 17h8l3-5h10l3 5h8v22H8z"/><circle cx="24" cy="27" r="7"/></svg>',
    manual: '<svg viewBox="0 0 48 48" width="34" height="34" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" aria-hidden="true"><path d="M9 39l3-10L33 8l7 7-21 21z"/><path d="M28 13l7 7"/></svg>',
    tick: '<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12.5l4.5 4.5L19 7.5"/></svg>' };
  const STAGES = ["Uploading your clothing", "Organising your wardrobe", "Your item is ready"];
  const wait = ms => new Promise(r => setTimeout(r, ms));

  async function pageAddClothing(_, q) {
    document.body.dataset.page = "add";
    const root = document.createElement("div"); root.className = "ad"; main.replaceChildren(root);
    let urlsToFree = [];
    const free = () => { urlsToFree.forEach(u => URL.revokeObjectURL(u)); urlsToFree = []; };

    /* step 1 */
    const start = (msg) => {
      free();
      root.innerHTML = `<header class="ad-head"><p class="at-eyebrow">Add clothing</p><h1 class="at-display">Add a piece to your <em>wardrobe.</em></h1><p class="at-lead">Start with a photo. Your original picture is kept exactly as you took it.</p></header>
        ${msg ? `<p class="ad-msg" role="alert">${esc(msg)}</p>` : ""}
        <div class="ad-opts">
          <label class="ad-opt" for="ad-file">${AIC.gallery}<b>Choose from gallery</b><small>JPEG, PNG, WebP or HEIC</small></label><input id="ad-file" class="sr-file" type="file" accept="image/*">
          <label class="ad-opt" for="ad-cam">${AIC.camera}<b>Take a photo</b><small>Use your camera</small></label><input id="ad-cam" class="sr-file" type="file" accept="image/*" capture="environment">
          <button class="ad-opt" type="button" id="ad-manual">${AIC.manual}<b>Enter details manually</b><small>No photo needed</small></button></div>
        <div class="ad-alt"><a class="at-link" href="#/extract">Several pieces in one outfit photo? Add them together</a>
          <details class="ad-link"><summary class="at-link">Import from a product link</summary><div class="ad-link-body"><label>Product page address<span class="ad-row"><input id="ad-url" type="url" inputmode="url" placeholder="https://…" autocomplete="off"><button class="at-btn" type="button" id="ad-imp">Fetch details</button></span></label><p class="ad-hint" id="ad-impmsg" role="status" aria-live="polite">Some shops block automatic import. If it doesn’t work, add the piece with a photo instead.</p></div></details></div>`;
      const pick = e => { const f = e.target.files[0]; e.target.value = ""; if (f) upload(f); };
      $("#ad-file").onchange = pick; $("#ad-cam").onchange = pick;
      $("#ad-manual").onclick = () => review({});
      $("#ad-imp").onclick = guard(importLink);
    };

    /* friendly progress while the photo is prepared and uploaded */
    async function upload(file) {
      free(); const local = URL.createObjectURL(file); urlsToFree.push(local);
      const paint = n => { root.querySelector(".ad-stages").innerHTML = STAGES.map((t, i) => `<li class="${i < n ? "done" : i === n ? "now" : ""}"${i === n ? ' aria-current="step"' : ""}><span class="ad-dot">${i < n ? AIC.tick : ""}</span>${t}</li>`).join(""); };
      root.innerHTML = `<div class="ad-prog"><div class="ad-prev"><img src="${local}" alt="Your photo"></div><div><p class="at-eyebrow">One moment</p><h1 class="at-display sm">Getting it ready…</h1><ol class="ad-stages" role="status" aria-live="polite"></ol></div></div>`;
      paint(0);
      try {
        const fd = new FormData(); fd.append("file", await OFTLY_CATS.preparePhoto(file));
        const d = await api("/uploads", { method: "POST", body: fd });
        paint(1); await wait(window.matchMedia("(prefers-reduced-motion: reduce)").matches ? 0 : 450);
        paint(3); await wait(window.matchMedia("(prefers-reduced-motion: reduce)").matches ? 0 : 350);
        review({ image: d.image, image_url: d.image_url, _d: d });
      } catch (err) { start(`We couldn’t use that photo. ${err.message || ""} Please try another, or enter the details manually.`); }
    }

    /* step 2: review, every suggestion is editable and reversible */
    function review(seed) {
      free(); const d = seed._d || {}; let image = seed.image || null;
      const hint = (d.recognition && d.recognition.available && d.recognition.suggestion) ? d.recognition.suggestion : null;
      const catLabelOf = id => (CATS.find(c => c.id === id) || {}).label || id;
      root.innerHTML = `<header class="ad-head"><p class="at-eyebrow">Step 2 of 2</p><h1 class="at-display">Check the <em>details.</em></h1><p class="at-lead">Everything below is yours to change. Only the name and category are needed.</p></header>
        <form class="ad-form" id="adform" novalidate>
          <div class="ad-photo"><div class="ad-prev lg" id="ad-prev">${seed.image_url ? `<img src="${esc(seed.image_url)}" alt="Your photo of this piece">` : `<div class="noimg"><span>No photo</span></div>`}</div>
            <div class="ad-photo-actions"><label class="at-btn" for="ad-file2">${seed.image_url ? "Replace photo" : "Add a photo"}</label><input id="ad-file2" class="sr-file" type="file" accept="image/*"><p class="ad-hint" id="ad-note" role="status" aria-live="polite"></p></div></div>
          <div class="ad-fields">
            <label>Name<input name="name" required maxlength="120" placeholder="e.g. White cotton shirt" autocomplete="off"></label>
            <div class="ad-cat">${OFTLY_CATS.picker("")}</div>
            <label>Main colour<input name="primary_color" list="ad-colors" placeholder="e.g. Navy" autocomplete="off"></label><datalist id="ad-colors">${COLORS.map(c => `<option value="${c}">`).join("")}</datalist>
            <p class="ad-hint" id="ad-col" role="status" aria-live="polite" hidden></p>
            <fieldset class="ad-occ"><legend>Occasions</legend>${checks("occasions", OCC, [])}</fieldset>
            <details class="ad-more"><summary class="at-link">More details</summary><div class="ad-grid">
              <label>Brand<input name="brand" maxlength="80"></label><label>Fabric<input name="material" maxlength="60" placeholder="e.g. 100% cotton"></label>
              <label>Price<input name="price" type="number" min="0" step="0.01" inputmode="decimal"></label><label>Pattern<select name="pattern">${opts(PATTERNS, "solid")}</select></label>
              <label>Style<select name="style">${opts(STYLES, "", "Not set")}</select></label><label>Formality <output id="ad-fo">${FORMAL[3]}</output><input name="formality" type="range" min="1" max="5" value="3"></label>
              <div class="ad-wide"><span class="ad-lab">Seasons it suits</span>${checks("seasons", SEASONS, [])}</div>
              <label class="ad-wide">Notes<textarea name="notes" maxlength="2000"></textarea></label>
              <label class="ad-check ad-wide"><input type="checkbox" name="favorite"> Add to favourites</label></div></details>
            <p class="err" id="ad-err" role="alert"></p>
            <div class="ad-actions"><button class="at-btn primary lg" type="submit">Add to wardrobe</button><button class="at-btn" type="button" id="ad-back">Start over</button></div></div></form>`;
      const form = $("#adform"), touched = new Set();
      form.addEventListener("input", e => e.target.name && touched.add(e.target.name)); form.addEventListener("change", e => e.target.name && touched.add(e.target.name));
      form.elements.formality.oninput = () => $("#ad-fo").textContent = FORMAL[form.elements.formality.value];
      const picker = OFTLY_CATS.mountPicker(form.querySelector("[data-cp]"));
      const note = $("#ad-note");
      const apply = dd => {                       /* suggestions never overwrite what the person chose */
        const r = dd.recognition, sg = r && r.available && r.suggestion; let line = "";
        if (sg) {
          const before = picker.get();
          if (!touched.has("category") && !before) { picker.set(sg.category, { fire: false }); line = `We think this is a <b>${esc(catLabelOf(sg.category))}</b>. Not right? Choose another category below. <button type="button" class="at-link" id="ad-undo">Undo</button>`; }
        }
        note.innerHTML = line;
        const u = $("#ad-undo"); if (u) u.onclick = () => { picker.set("", { fire: false }); note.textContent = "Suggestion removed."; };
        const col = $("#ad-col");
        if (dd.suggested_color && !touched.has("primary_color")) { col.hidden = false; col.innerHTML = `The main colour looks like <b>${esc(dd.suggested_color)}</b>. <button type="button" class="at-link" id="ad-usec">Use it</button>`; $("#ad-usec").onclick = () => { form.elements.primary_color.value = dd.suggested_color; col.textContent = "Colour set."; }; }
      };
      apply(d);
      $("#ad-file2").onchange = guard(async e => {
        const f = e.target.files[0]; e.target.value = ""; if (!f) return; note.textContent = "Uploading your clothing…";
        try { const fd = new FormData(); fd.append("file", await OFTLY_CATS.preparePhoto(f)); const nd = await api("/uploads", { method: "POST", body: fd }); image = nd.image; $("#ad-prev").innerHTML = `<img src="${esc(nd.image_url)}" alt="Your photo of this piece">`; apply(nd); if (!note.innerHTML) note.textContent = "Photo replaced."; }
        catch (err) { note.textContent = `We couldn’t use that photo. ${err.message || ""}`; }
      });
      $("#ad-back").onclick = () => start();
      form.onsubmit = guard(async e => {
        e.preventDefault(); const err = $("#ad-err"); err.textContent = ""; const v = n => form.elements[n].value.trim();
        if (!v("name")) { err.textContent = "Give this piece a name."; form.elements.name.focus(); return; }
        if (!form.elements.category.value) { err.textContent = "Choose a category: swipe the row above."; form.querySelector(".cp-card").focus(); return; }
        const body = { name: v("name"), category: form.elements.category.value, subcategory: seed.subcategory || "", primary_color: v("primary_color"), pattern: v("pattern"), brand: v("brand"), material: v("material"),
          product_url: seed.product_url || "", price: v("price") === "" ? null : +v("price"), description: seed.description || "", style: v("style"), formality: +v("formality"), status: "available",
          notes: v("notes"), favorite: form.elements.favorite.checked, occasions: checked(form, "occasions"), seasons: checked(form, "seasons"),
          secondary_colors: seed.secondary_colors || [], image };
        const btn = form.querySelector("[type=submit]"); btn.disabled = true;
        try { const saved = await api("/items", { method: "POST", body }); done(saved); } catch (ex) { err.textContent = ex.message; btn.disabled = false; }
      });
      /* a product link fills these fields in; fields the person already typed are never replaced */
      if (seed._fill) Object.entries(seed._fill).forEach(([k, val]) => { const el = form.elements[k]; if (el && val != null && val !== "") { el.value = val; if (k === "category") picker.set(val); } });
      form.elements.name.focus({ preventScroll: true });
    }

    /* step 3 */
    function done(item) {
      free();
      root.innerHTML = `<div class="ad-done"><div class="ad-prev lg">${img(item)}</div><div><p class="at-eyebrow">Added</p><h1 class="at-display">${esc(item.name)} is <em>in your wardrobe.</em></h1><p class="at-lead">It is ready to be styled with the rest of your pieces.</p>
        <div class="at-empty-actions" style="justify-content:flex-start"><button class="at-btn primary" type="button" id="ad-again">Add another piece</button><a class="at-btn" href="#/item/${item.id}">View this piece</a><a class="at-btn" href="#/wardrobe">Open wardrobe</a></div></div></div>`;
      $("#ad-again").onclick = () => start();
      toast("Added to your wardrobe");
    }

    /* product link: keeps the existing import API; the result lands in the review form for checking */
    async function importLink() {
      const b = $("#ad-imp"), msg = $("#ad-impmsg"), url = $("#ad-url").value.trim();
      if (!url) { msg.textContent = "Paste a product link first."; return; }
      b.disabled = true; msg.textContent = "Reading the product page… this can take up to 20 seconds.";
      try {
        const r = await api("/import-url", { method: "POST", body: { url } });
        if (!r.ok) { msg.textContent = (r.error || "The import did not work.") + " Nothing was changed. You can still add this piece with a photo."; return; }
        const fill = {}; for (const row of r.report || []) if (row.status === "filled" && ["name", "brand", "primary_color", "price", "category", "pattern", "material"].includes(row.field)) fill[row.field] = row.value;
        review({ image: r.image || null, image_url: r.image_url || null, product_url: url, subcategory: (r.fields || {}).subcategory || "", description: (r.fields || {}).description || "", secondary_colors: (r.fields || {}).secondary_colors || [], _fill: fill, _d: r });
        const n = $("#ad-note"); if (n) n.textContent = "We filled in what the page told us. Please check each field before saving.";
      } finally { b.disabled = false; }
    }
    start();
  }
  pages.add = pageAddClothing;

  window.anchorBanner = function anchorBanner() {
    const el = $("#gen"); if (!el || !GEN.anchor) return;
    const b = document.createElement("div"); b.className = "anchor-bar"; b.setAttribute("role", "status");
    b.innerHTML = `<span>Styled around <b>${esc(GEN.anchorName || "this piece")}</b></span><button class="at-link" type="button" id="anchorx">Show all outfits</button>`;
    el.prepend(b); $("#anchorx").onclick = () => { GEN.anchor = null; GEN.anchorName = ""; GEN.seen = []; generate(); };
  };

  /* ---------- Personal stylist studio (#/ask) ----------
     Controls map onto what the engine really does: occasion, destination + day (forecast), one owned piece to build
     around, and the two directions the request parser understands (more casual / more elegant). */
  const OCC_SUB = { casual: "Easy, off-duty", college: "Comfortable, put-together", work: "Polished, practical", party: "Sharper, a little bold", date: "Considered, confident", formal: "Dressed up", travel: "Layerable, comfortable", wedding: "Occasion dressing" };
  const DIRS = [["", "As it comes", "Let the stylist choose"], ["more casual", "Relaxed", "Dress it down"], ["more elegant", "Elevated", "Dress it up"]];
  const baseMore = ACTIONS.more;
  let studioMode = "engine";
  ACTIONS.more = async function (...a) {
    if (document.body.dataset.page !== "ask") return baseMore.apply(this, a);
    if (studioMode === "text" && GEN.list.length > 1) { GEN.list.push(GEN.list.shift()); renderGen(); return; }
    return window.studioRun && window.studioRun();
  };

  async function pageStudio(_, q) {
    document.body.dataset.page = "ask";
    const [mine, fac] = await Promise.all([api("/items?sort=most_worn&page_size=40&status=available"), api("/facets").catch(() => ({ colors: [] }))]);
    const S = { occ: GEN.occ || PREFS.default_occasion || "", dir: "", anchor: GEN.anchor || null, anchorName: GEN.anchorName || "", dest: GEN.dest || "", day: GEN.day || 0, colour: GEN.colour || "", style: GEN.style || "", text: (q.q || "").trim() };
    const days = Array.from({ length: 7 }, (_, k) => k === 0 ? "Today" : k === 1 ? "Tomorrow" : new Date(Date.now() + k * 864e5).toLocaleDateString(undefined, { weekday: "long" }));
    const owned = mine.items;
    main.innerHTML = `<div class="sd">
      <header class="sd-head"><p class="at-eyebrow">Personal stylist</p><h1 class="at-display">Your styling <em>studio.</em></h1><p class="at-lead">Tell the stylist about the day. Every look is built only from clothes in your wardrobe.</p></header>
      <div class="sd-grid"><form class="sd-brief" id="sdf" aria-label="Styling brief">
        <fieldset><legend>Occasion</legend><div class="sd-occ" role="group">${["", ...OCC].map(o => `<button type="button" class="sd-tile${S.occ === o ? " on" : ""}" data-occ="${o}" aria-pressed="${S.occ === o}"><b>${o ? cap(o) : "Anything"}</b><small>${o ? OCC_SUB[o] : "No specific plan"}</small></button>`).join("")}</div></fieldset>
        <fieldset><legend>Direction</legend><div class="sd-dir" role="group">${DIRS.map(([v, l, sub]) => `<button type="button" class="sd-tile${S.dir === v ? " on" : ""}" data-dir="${v}" aria-pressed="${S.dir === v}"><b>${l}</b><small>${sub}</small></button>`).join("")}</div>
          <p class="ad-hint" id="sd-dirnote" ${S.dir ? "" : "hidden"}>Directions are read from your request, so the forecast is not used for these looks.</p></fieldset>
        <fieldset><legend>Build around a piece <small>(optional)</small></legend>${owned.length ? `<div class="sd-pieces rail-x" role="group" aria-label="Pieces you own"><button type="button" class="sd-piece none${S.anchor ? "" : " on"}" data-anchor="" aria-pressed="${!S.anchor}"><span class="sd-pp">Any</span><small>Any piece</small></button>${owned.map(it => `<button type="button" class="sd-piece${S.anchor === it.id ? " on" : ""}" data-anchor="${it.id}" data-name="${esc(it.name)}" aria-pressed="${S.anchor === it.id}" aria-label="Build around ${esc(it.name)}"><span class="sd-pp">${img(it)}</span><small>${esc(it.name)}</small></button>`).join("")}</div>` : `<p class="ad-hint">Add a few pieces and you can choose one to build around.</p>`}</fieldset>
        <fieldset><legend>Colour and style <small>(optional)</small></legend>
          <div class="sd-cols" role="group" aria-label="Wear a colour"><button type="button" class="at-chip${S.colour ? "" : " on"}" data-colour="" aria-pressed="${!S.colour}">Any colour</button>${(fac.colors || []).map(c => `<button type="button" class="at-chip${S.colour === c ? " on" : ""}" data-colour="${esc(c)}" aria-pressed="${S.colour === c}"><i class="sd-dot" style="background:${hex(c)}"></i>${esc(cap(c))}</button>`).join("")}</div>
          <label class="sd-style">Style leaning<select id="sd-style-sel"><option value="">No preference</option>${STYLES.map(x => `<option value="${esc(x)}" ${S.style === x ? "selected" : ""}>${esc(cap(x))}</option>`).join("")}</select></label>
          <p class="ad-hint">A colour is a requirement: every look includes one of your pieces in it, or you are told none can. A style only favours pieces you have tagged with it. Both apply to “Style me”, not to a direction or free-text request.</p></fieldset>
        <fieldset><legend>Where and when</legend><div class="sd-where"><label>Destination<input id="sd-dest" maxlength="80" placeholder="${esc(PREFS.city || "City or place")}" value="${esc(S.dest)}" autocomplete="off"></label><label>Day<select id="sd-day">${days.map((x, k) => `<option value="${k}" ${S.day === k ? "selected" : ""}>${esc(x)}</option>`).join("")}</select></label></div></fieldset>
        <div class="sd-go"><button class="at-btn primary lg" type="submit" id="sd-style">Style me</button></div>
        <details class="sd-free"${S.text ? " open" : ""}><summary class="at-link">Or describe it in your own words</summary><label class="sr" for="sd-text">Your request</label><div class="ad-row"><input id="sd-text" maxlength="300" placeholder="Style my white shirt for work" value="${esc(S.text)}"><button class="at-btn" type="button" id="sd-textgo">Style it</button></div><p class="ad-hint">This stylist follows set rules, not a language model. It reads the occasion, a direction like “more casual” and the name of one piece you own.</p></details></form>
      <section class="sd-out" aria-live="polite" aria-label="Your looks"><aside class="at-wx" id="wxcard" hidden></aside><div id="sd-understood"></div><div id="gen"><div class="sd-ph"><p>Your looks appear here.</p><small>Choose an occasion and press “Style me”.</small></div></div></section></div></div>`;
    const sel = (attr, key, extra) => $$(`[${attr}]`, $("#sdf")).forEach(b => b.onclick = () => { $$(`[${attr}]`, $("#sdf")).forEach(x => { const on = x === b; x.classList.toggle("on", on); x.setAttribute("aria-pressed", on); }); extra(b); });
    sel("data-occ", "occ", b => { S.occ = b.dataset.occ; });
    sel("data-dir", "dir", b => { S.dir = b.dataset.dir; $("#sd-dirnote").hidden = !S.dir; });
    sel("data-colour", "colour", b => { S.colour = b.dataset.colour; });
    sel("data-anchor", "anchor", b => { S.anchor = b.dataset.anchor ? +b.dataset.anchor : null; S.anchorName = b.dataset.name || ""; });
    const outEl = () => $("#gen"), under = $("#sd-understood");
    async function textRun(text) {
      outEl().setAttribute("aria-busy", "true");
      try {
        const r = await api("/stylist", { method: "POST", body: { text } });
        studioMode = "text"; GEN.list = r.outfits; GEN.msg = r.message; GEN.diag = null; GEN.weather = null; GEN.place = ""; GEN.error = ""; GEN.ideas = [];
        under.innerHTML = `<p class="sd-und" role="status"><b>Understood:</b> ${r.understood.length ? esc(r.understood.join(", ")) : "nothing specific"}. ${(r.not_understood || []).map(esc).join(" ")}</p>`;
        $("#wxcard").hidden = true;
      } catch (e) { GEN.list = []; GEN.error = e.message; }
      renderGen(); outEl().removeAttribute("aria-busy");
    }
    window.studioRun = async function () {
      under.innerHTML = ""; GEN.occ = S.occ; GEN.dest = S.dest; GEN.day = S.day; GEN.anchor = S.anchor; GEN.anchorName = S.anchorName; GEN.colour = S.colour; GEN.style = $("#sd-style-sel").value; S.style = GEN.style;
      if (S.dir) { const text = `${S.dir} outfit${S.occ ? " for " + S.occ : ""}${S.anchorName ? " with my " + S.anchorName : ""}`; return textRun(text); }
      studioMode = "engine"; $("#wxcard").hidden = false; GEN.seen = []; outEl().setAttribute("aria-busy", "true"); await generate();
    };
    $("#sdf").onsubmit = e => { e.preventDefault(); S.dest = $("#sd-dest").value.trim(); S.day = +$("#sd-day").value; remember(S.dest); guard(window.studioRun)(); };
    $("#sd-textgo").onclick = guard(async () => { const t = $("#sd-text").value.trim(); if (!t) return; await textRun(t); });
    $("#sd-text").addEventListener("keydown", e => { if (e.key === "Enter") { e.preventDefault(); $("#sd-textgo").click(); } });
    if (S.text) await textRun(S.text);
  }
  pages.ask = pageStudio;

  /* ---------- Saved outfits + outfit detail ---------- */
  const miniStrip = o => `<span class="st-alt-ph">${o.items.slice(0, 3).map(x => `<span>${img(x)}</span>`).join("")}</span>`;
  async function pageOutfitsList(_, q) {
    document.body.dataset.page = "outfits";
    const all = await api("/outfits"), favOnly = q.fav === "1", list = favOnly ? all.filter(o => o.favorite) : all;
    main.innerHTML = `<div class="wd"><header class="wd-head"><div><p class="at-eyebrow">Saved outfits</p><h1 class="at-display">Looks you <em>love.</em></h1><p class="at-lead">${all.length ? `${all.length} saved ${all.length === 1 ? "look" : "looks"}` : "Nothing saved yet"}</p></div><a class="at-btn primary" href="#/ask">Create a look</a></header>
      ${all.length ? `<div class="wd-cats" role="group" aria-label="Show"><a class="chip${favOnly ? "" : " on"}" href="#/outfits">All</a><a class="chip${favOnly ? " on" : ""}" href="#/outfits?fav=1">Favourites</a></div>` : ""}
      ${list.length ? `<div class="of-grid">${list.map(o => `<a class="of-card${o.all_available ? "" : " warn"}" href="#/outfit/${o.id}">${miniStrip(o)}<b>${esc(o.name || "Outfit " + o.id)}${o.favorite ? ` <i class="of-heart" aria-label="Favourite">${HEARTI}</i>` : ""}</b><small>${o.items.length} pieces · worn ${o.wear_count}×${o.all_available ? "" : " · needs attention"}</small></a>`).join("")}</div>`
        : all.length ? `<div class="at-empty"><h3>No favourites yet</h3><p>Open a saved look and tap the heart to keep it here.</p></div>`
        : `<div class="at-empty"><h3>Save a look and it will live here</h3><p>Style something in the studio, then press Save.</p><div class="at-empty-actions"><a class="at-btn primary" href="#/ask">Open the styling studio</a></div></div>`}</div>`;
  }
  pages.outfits = pageOutfitsList;

  const longDay = k => { const d = new Date(Date.now() + k * 864e5); return { iso: iso(d), label: k === 0 ? "Today" : k === 1 ? "Tomorrow" : d.toLocaleDateString(undefined, { weekday: "long" }), sub: d.toLocaleDateString(undefined, { day: "numeric", month: "short" }) }; };
  const daySheet = (title, intro, onPick) => {
    const d = sheet(`<h2>${esc(title)}</h2><p class="at-lead" style="font-size:.95rem">${esc(intro)}</p><div class="at-days">${Array.from({ length: 7 }, (_, k) => longDay(k)).map(x => `<button type="button" class="at-day" data-d="${x.iso}"><b>${esc(x.label)}</b><small>${esc(x.sub)}</small></button>`).join("")}</div>
      <label class="at-datepick">Another date<input type="date" id="at-other" value="${iso(new Date())}"></label><div class="at-sheet-foot"><button class="at-btn" type="button" id="at-otherok">Use this date</button><button class="at-btn" type="button" data-close>Cancel</button></div>`);
    d.querySelector("[data-close]").onclick = closeSheet;
    d.querySelectorAll("[data-d]").forEach(b => b.onclick = guard(async () => { b.disabled = true; await onPick(b.dataset.d, b.querySelector("b").textContent); closeSheet(); }));
    d.querySelector("#at-otherok").onclick = guard(async () => { const v = d.querySelector("#at-other").value; if (v) { await onPick(v, v); closeSheet(); } });
  };

  window.renderOutfit = function renderOutfit() {
    const o = OUTFIT, cols = [...new Set(o.items.map(x => x.primary_color).filter(Boolean))].slice(0, 6);
    const note = id => ""; /* per-piece notes arrive with the explanation below */
    const [first, ...rest] = o.items;
    const pc = (it, big) => `<figure class="st-piece${big ? " big" : ""}"><a class="st-ph" href="#/item/${it.id}" aria-label="Open ${esc(it.name)}">${img(it)}</a><figcaption><span><b>${esc(it.name)}</b><small>${esc(it.category_label || "")}${it.status !== "available" ? " · " + esc(it.status) : ""}</small></span><button class="st-swap" type="button" data-act="swap" data-id="${it.id}" aria-label="Replace ${esc(it.name)}">Replace</button></figcaption></figure>`;
    main.innerHTML = `<div class="hm"><a class="at-link od-back" href="#/outfits">← Saved outfits</a>
      <article class="st od" data-id="${o.id}"><div class="st-pieces n${Math.min(4, o.items.length)}">${first ? pc(first, true) : ""}${rest.map(x => pc(x, false)).join("")}</div>
        <div class="st-panel"><p class="at-eyebrow">${o.wear_count ? `Worn ${o.wear_count} ${o.wear_count === 1 ? "time" : "times"}` : "Not worn yet"} · ${o.items.length} pieces</p>
          <h1 class="st-title">${esc(o.name || "Outfit " + o.id)}</h1>
          ${o.all_available ? "" : `<p class="st-note"><b>Needs attention.</b> Some pieces are in the laundry or no longer owned. Replace them to keep this look usable.</p>`}
          <div class="st-cols" aria-label="Colour coordination"><span class="swatches" aria-hidden="true">${cols.map(c => `<i style="background:${hex(c)}"></i>`).join("")}</span><span id="od-cols">${esc(cols.map(cap).join(", ") || "Colours not set")}</span></div>
          <div class="st-why" id="od-why"><h3>Why it works</h3><p class="at-lead" style="font-size:.95rem">Reading this look…</p></div>
          ${o.notes ? `<div class="st-why"><h3>Your notes</h3><p style="white-space:pre-wrap;margin:0">${esc(o.notes)}</p></div>` : ""}
          <div class="st-actions"><button class="at-btn primary" type="button" id="od-wear">Wear this</button><button class="at-btn heart" type="button" id="od-fav" aria-pressed="${!!o.favorite}">${HEARTI}<span>${o.favorite ? "Saved" : "Favourite"}</span></button><button class="at-btn" type="button" id="od-plan">Add to planner</button></div>
          <div class="st-sub"><button class="at-link" type="button" id="od-edit">Edit name and notes</button><button class="at-link" type="button" id="od-copy">Copy summary</button><button class="at-link danger" type="button" id="od-del">Delete</button></div></div></article></div>`;
    $("#od-fav").onclick = guard(async () => { OUTFIT = await api(`/outfits/${o.id}`, { method: "PATCH", body: { favorite: !o.favorite } }); renderOutfit(); toast(OUTFIT.favorite ? "Added to favourites" : "Removed from favourites"); });
    $("#od-wear").onclick = guard(async () => { if (!o.all_available) { toast("Replace the unavailable pieces first"); return; } daySheet("Wear this look", "Log it as worn on a day.", async (d, label) => { await api(`/outfits/${o.id}/wear`, { method: "POST", body: { date: d } }); OUTFIT = await api(`/outfits/${o.id}`); toast(`Logged as worn ${label.toLowerCase()}`); renderOutfit(); }); });
    $("#od-plan").onclick = guard(async () => daySheet("Add to planner", "Pick the day you plan to wear it.", async (d, label) => { await api("/calendar", { method: "POST", body: { date: d, outfit_id: o.id } }); toast(`Planned for ${label.toLowerCase()}`); }));
    $("#od-edit").onclick = () => {
      const d = sheet(`<h2>Edit look</h2><form class="f" id="od-form"><label>Name<input name="name" maxlength="120" value="${esc(o.name)}"></label><label class="wide">Notes<textarea name="notes" maxlength="2000">${esc(o.notes || "")}</textarea></label><div class="wide row"><button class="at-btn primary" type="submit">Save</button><button class="at-btn" type="button" data-close>Cancel</button></div></form>`);
      d.querySelector("[data-close]").onclick = closeSheet;
      d.querySelector("#od-form").onsubmit = guard(async e => { e.preventDefault(); const f = e.target; OUTFIT = await api(`/outfits/${o.id}`, { method: "PATCH", body: { name: f.elements.name.value, notes: f.elements.notes.value } }); closeSheet(); toast("Saved"); renderOutfit(); });
    };
    $("#od-copy").onclick = guard(async () => { await navigator.clipboard.writeText(`${o.name || "Outfit"} (OFTLY)\n` + o.items.map(i => `- ${i.name} (${i.category_label}${i.primary_color ? ", " + i.primary_color : ""})`).join("\n") + (o.notes ? `\nNotes: ${o.notes}` : "")); toast("Summary copied"); });
    $("#od-del").onclick = () => {
      const d = sheet(`<h2>Delete this look?</h2><p class="at-lead" style="font-size:.95rem">Its planner entries will be removed too. This can’t be undone.</p><div class="wd-menu"><button class="at-btn danger" type="button" id="od-yes">Yes, delete</button><button class="at-btn" type="button" data-close>Keep it</button></div>`);
      d.querySelector("[data-close]").onclick = closeSheet;
      d.querySelector("#od-yes").onclick = guard(async () => { await api(`/outfits/${o.id}`, { method: "DELETE" }); closeSheet(); toast("Look deleted"); location.hash = "#/outfits"; });
    };
    /* the explanation comes from the same scoring engine as the stylist; if it is unavailable we say so and show nothing invented */
    evaluate(o.item_ids, { occasion: "", day: 0 }).then(ev => {
      const w = $("#od-why"); if (!w || !OUTFIT || OUTFIT.id !== o.id) return; const s = ev.style || {};
      const lines = [...(s.why_for_you || []).slice(0, 3)];
      w.innerHTML = `<h3>Why it works</h3>${s.story || s.intention ? `<p class="at-lead" style="font-size:.95rem;margin:0 0 .6rem">${esc(s.story || s.intention)}</p>` : ""}${lines.length ? `<ul>${lines.map(t => `<li>${esc(t)}</li>`).join("")}</ul>` : ""}${!lines.length && !(s.story || s.intention) ? `<p class="at-lead" style="font-size:.95rem">No explanation is available for this combination.</p>` : ""}`;
      if (s.colour_story) $("#od-cols").textContent = s.colour_story;
    }).catch(() => { const w = $("#od-why"); if (w) w.innerHTML = `<h3>Why it works</h3><p class="at-lead" style="font-size:.95rem">The explanation could not be loaded right now.</p>`; });
  };
  pages.outfit = async function pageOutfitDetail(id) { document.body.dataset.page = "outfit"; OUTFIT = await api(`/outfits/${id}`); renderOutfit(); };

  /* ---------- Planner: week and month, bottom-sheet add ---------- */
  const monthStart = d => new Date(d.getFullYear(), d.getMonth(), 1);
  const weekStartOf = d => addDays(d, -((d.getDay() + 6) % 7));
  const dayName = d => d.toLocaleDateString(undefined, { weekday: "short" });
  const thumbs = o => `<span class="pl-th">${o.items.slice(0, 3).map(x => `<span>${img(x)}</span>`).join("")}</span>`;
  const entryHTML = e => `<button type="button" class="pl-entry${e.worn ? " worn" : ""}" data-entry="${e.id}" aria-label="${esc(e.outfit.name || "Outfit " + e.outfit_id)} on ${esc(e.date)}${e.worn ? ", worn" : ""}">${thumbs(e.outfit)}<span class="pl-en"><b>${esc(e.outfit.name || "Outfit " + e.outfit_id)}</b>${e.notes ? `<small>${esc(e.notes)}</small>` : ""}${e.worn ? `<small class="ok">Worn</small>` : ""}</span></button>`;

  async function pagePlannerStudio(_, q) {
    document.body.dataset.page = "planner";
    const view = q.view === "month" ? "month" : "week", today = new Date(), todayIso = iso(today);
    const baseDay = view === "month" ? (q.m ? new Date(q.m + "-01T12:00:00") : today) : (q.w ? new Date(q.w + "T12:00:00") : today);
    const first = view === "month" ? weekStartOf(monthStart(baseDay)) : weekStartOf(baseDay);
    const last = view === "month" ? addDays(first, 41) : addDays(first, 6);
    const [cal, outfits, hist] = await Promise.all([api(`/calendar?start=${iso(first)}&end=${iso(last)}`), api("/outfits"), api("/history?days=60")]);
    const byDay = {}; cal.forEach(e => (byDay[e.date] = byDay[e.date] || []).push(e));
    const mo = monthStart(baseDay), moKey = d => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}`;
    const prev = view === "month" ? `#/planner?view=month&m=${moKey(new Date(mo.getFullYear(), mo.getMonth() - 1, 1))}` : `#/planner?w=${iso(addDays(first, -7))}`;
    const next = view === "month" ? `#/planner?view=month&m=${moKey(new Date(mo.getFullYear(), mo.getMonth() + 1, 1))}` : `#/planner?w=${iso(addDays(first, 7))}`;
    const title = view === "month" ? mo.toLocaleDateString(undefined, { month: "long", year: "numeric" }) : `${first.toLocaleDateString(undefined, { day: "numeric", month: "short" })} – ${last.toLocaleDateString(undefined, { day: "numeric", month: "short" })}`;
    const dayCell = (d, outside) => { const k = iso(d), es = byDay[k] || [];
      return `<div class="pl-day${k === todayIso ? " today" : ""}${outside ? " out" : ""}" data-day="${k}"><button type="button" class="pl-dh" data-open="${k}" aria-label="${esc(d.toLocaleDateString(undefined, { weekday: "long", day: "numeric", month: "long" }))}, ${es.length ? es.length + " planned" : "nothing planned"}"><span class="pl-dn">${dayName(d)}</span><b>${d.getDate()}</b></button>
        ${view === "week" ? `<div class="pl-list">${es.map(entryHTML).join("")}<button type="button" class="pl-add" data-open="${k}" aria-label="Plan a look for ${esc(d.toLocaleDateString(undefined, { weekday: "long", day: "numeric", month: "long" }))}">+ Plan a look</button></div>`
          : `<button type="button" class="pl-mini" data-open="${k}" tabindex="-1" aria-hidden="true">${es.slice(0, 1).map(e => thumbs(e.outfit)).join("")}${es.length > 1 ? `<i>+${es.length - 1}</i>` : ""}</button>`}</div>`; };
    const cells = Array.from({ length: view === "month" ? 42 : 7 }, (_, k) => { const d = addDays(first, k); return dayCell(d, view === "month" && d.getMonth() !== mo.getMonth()); });
    const rows = view === "month" && cells.length === 42 && addDays(first, 35).getMonth() !== mo.getMonth() ? cells.slice(0, 35) : cells;
    const recent = hist.entries.slice(0, 8), rest = hist.rotation.not_worn_recently.slice(0, 8);
    main.innerHTML = `<div class="pl">
      <header class="wd-head"><div><p class="at-eyebrow">Planner</p><h1 class="at-display">Your week, <em>dressed.</em></h1><p class="at-lead">Plan a look for any day. Mark it worn when you wear it.</p></div><a class="at-btn primary" href="#/ask">Create a look</a></header>
      <div class="pl-bar"><div class="wd-view" role="group" aria-label="Calendar view"><a class="pl-vt${view === "week" ? " on" : ""}" href="#/planner" aria-current="${view === "week"}">Week</a><a class="pl-vt${view === "month" ? " on" : ""}" href="#/planner?view=month" aria-current="${view === "month"}">Month</a></div>
        <div class="pl-nav"><a class="at-btn sm" href="${prev}" aria-label="Previous ${view}">‹</a><b class="pl-title" aria-live="polite">${esc(title)}</b><a class="at-btn sm" href="${next}" aria-label="Next ${view}">›</a><a class="at-link" href="#/planner${view === "month" ? "?view=month" : ""}">Today</a></div></div>
      ${view === "month" ? `<div class="pl-dow" aria-hidden="true">${Array.from({ length: 7 }, (_, k) => `<span>${dayName(addDays(first, k))}</span>`).join("")}</div>` : ""}
      <div class="pl-grid ${view}" id="pl-grid">${rows.join("")}</div>
      ${!cal.length ? `<p class="at-lead" style="margin-top:1.2rem">Nothing planned ${view === "month" ? "this month" : "this week"} yet. Tap a day to add a look.</p>` : ""}
      ${recent.length ? `<section class="hm-sec"><div class="at-sec"><h2>Recently <em>worn</em></h2></div><div class="hm-saved rail-x">${recent.map(e => `<a class="st-alt" href="#/outfit/${e.outfit_id}">${miniStrip(e.outfit)}<b>${esc(e.outfit.name || "Outfit " + e.outfit_id)}</b><small>${esc(e.date)}${e.repeat_of ? " · repeat" : ""}</small></a>`).join("")}</div></section>` : ""}
      ${rest.length ? `<section class="hm-sec"><div class="at-sec"><h2>Give these <em>a turn</em></h2><span class="at-lead" style="margin:0;font-size:.9rem">Not worn in the last 30 days</span></div><div class="hm-rail rail-x">${rest.map(it => atCard(it)).join("")}</div></section>` : ""}</div>`;

    /* bottom sheet for one day: what is planned, and a way to add */
    const openDay = k => {
      const d = new Date(k + "T12:00:00"), es = byDay[k] || [];
      const sh = sheet(`<h2>${esc(d.toLocaleDateString(undefined, { weekday: "long", day: "numeric", month: "long" }))}</h2>
        <div class="pl-sh-list">${es.length ? es.map(e => `<div class="pl-sh-entry" data-e="${e.id}">${thumbs(e.outfit)}<div class="pl-en"><a href="#/outfit/${e.outfit_id}"><b>${esc(e.outfit.name || "Outfit " + e.outfit_id)}</b></a>${e.notes ? `<small>${esc(e.notes)}</small>` : ""}</div>
          <div class="pl-sh-act"><button class="at-link" type="button" data-worn="${e.id}" data-v="${e.worn ? 0 : 1}">${e.worn ? "Worn ✓ (undo)" : "Mark worn"}</button><button class="at-link danger" type="button" data-rm="${e.id}">Remove</button></div></div>`).join("") : `<p class="at-lead" style="font-size:.95rem">Nothing planned for this day.</p>`}</div>
        <div class="pl-confirm" hidden><p><b>Remove this look from the planner?</b></p><div class="wd-menu"><button class="at-btn danger" type="button" id="pl-yes">Yes, remove</button><button class="at-btn" type="button" id="pl-no">Keep it</button></div></div>
        <h3 class="pl-h3">Plan a look</h3>
        ${outfits.length ? `<label class="pl-label">Label <small>(optional, e.g. Dinner)</small><input id="pl-label" maxlength="60" placeholder="Occasion or note"></label><div class="pl-pick rail-x" role="group" aria-label="Saved looks">${outfits.map(o => `<button type="button" class="st-alt" data-pick="${o.id}" aria-label="Plan ${esc(o.name || "Outfit " + o.id)}">${miniStrip(o)}<b>${esc(o.name || "Outfit " + o.id)}</b></button>`).join("")}</div>`
          : `<p class="at-lead" style="font-size:.95rem">You have no saved looks yet. Create one in the studio, save it, then plan it here.</p><a class="at-btn primary" href="#/ask" id="pl-studio">Open the styling studio</a>`}
        <div class="at-sheet-foot"><button class="at-btn" type="button" data-close>Close</button></div>`);
      sh.querySelector("[data-close]").onclick = closeSheet;
      const studio = sh.querySelector("#pl-studio"); if (studio) studio.onclick = closeSheet;
      sh.querySelectorAll("[data-pick]").forEach(b => b.onclick = guard(async () => { b.disabled = true; await api("/calendar", { method: "POST", body: { date: k, outfit_id: +b.dataset.pick, notes: (sh.querySelector("#pl-label").value || "").trim() } }); closeSheet(); toast("Planned"); route(); }));
      sh.querySelectorAll("[data-worn]").forEach(b => b.onclick = guard(async () => { await api(`/calendar/${b.dataset.worn}`, { method: "PATCH", body: { worn: b.dataset.v === "1" } }); closeSheet(); toast(b.dataset.v === "1" ? "Marked as worn" : "Worn status removed"); route(); }));
      let rmId = null; const menu = sh.querySelector(".pl-sh-list"), conf = sh.querySelector(".pl-confirm");
      sh.querySelectorAll("[data-rm]").forEach(b => b.onclick = () => { rmId = b.dataset.rm; menu.hidden = true; conf.hidden = false; sh.querySelector("#pl-no").focus(); });
      sh.querySelector("#pl-no").onclick = () => { conf.hidden = true; menu.hidden = false; };
      sh.querySelector("#pl-yes").onclick = guard(async () => { await api(`/calendar/${rmId}`, { method: "DELETE" }); closeSheet(); toast("Removed from planner"); route(); });
    };
    $("#pl-grid").addEventListener("click", e => { const b = e.target.closest("[data-open],[data-entry]"); if (!b) return; if (b.dataset.entry) { const ent = cal.find(x => x.id === +b.dataset.entry); return openDay(ent.date); } openDay(b.dataset.open); });
  }
  pages.planner = pagePlannerStudio;

  /* ---------- Profile setup wizard (#/start): visual choices, back/edit, saved through PUT /preferences ---------- */
  const STYLE_SUB = { casual: "Easy everyday", "smart-casual": "Neat, not stiff", formal: "Tailored and sharp", sporty: "Active, comfortable", streetwear: "Relaxed, graphic", classic: "Timeless basics", minimalist: "Clean and quiet", ethnic: "Traditional pieces", bohemian: "Soft and free" };
  const FIT = [["relaxed", "Relaxed", "Room to move"], ["regular", "Regular", "True to size"], ["fitted", "Fitted", "Close to the body"]];
  async function pageSetup(_, qs) {
    document.body.dataset.page = "start";
    const replay = !!(qs && qs.replay), P = PREFS || {};
    const A = { name: P.preferred_name || "", styles: [...(P.preferred_styles || [])], occ: [...(P.preferred_occasions || [])], colors: [...(P.favorite_colors || [])], fit: P.fit || "", city: P.city || "", weather: !!P.use_weather };
    const steps = [
      { id: "name", t: "What should we <em>call you?</em>", p: "Your first name is enough. It is only used to greet you." },
      { id: "styles", t: "Which styles feel like <em>you?</em>", p: "Choose any that appeal. You can change this later." },
      { id: "occ", t: "What do you <em>dress for?</em>", p: "Pick the occasions you style most often." },
      { id: "colors", t: "Colours you <em>reach for</em>", p: "These guide your looks. Choose as many as you like." },
      { id: "fit", t: "How do you like clothes <em>to fit?</em>", p: "A preference only. Sizes are never used to score outfits." },
      { id: "city", t: "Dress for <em>the weather</em>", p: "Optional. Add a home city and OFTLY can style around the forecast. Only the city name is sent to the weather service." },
    ];
    let n = 0;
    const tile = (grp, val, label, sub, on, sw) => `<button type="button" class="sd-tile su-card${on ? " on" : ""}" data-grp="${grp}" data-val="${esc(val)}" aria-pressed="${on}">${sw ? `<i class="su-sw" style="background:${hex(val)}"></i>` : ""}<b>${esc(label)}</b>${sub ? `<small>${esc(sub)}</small>` : ""}</button>`;
    const body = id => id === "name" ? `<label class="sr" for="su-name">Your first name</label><input id="su-name" class="su-input" maxlength="60" autocomplete="given-name" placeholder="First name" value="${esc(A.name)}">`
      : id === "styles" ? `<div class="su-grid">${STYLES.map(x => tile("styles", x, cap(x.replace("-", " ")), STYLE_SUB[x], A.styles.includes(x))).join("")}</div>`
      : id === "occ" ? `<div class="su-grid">${OCC.map(x => tile("occ", x, cap(x), OCC_SUB[x], A.occ.includes(x))).join("")}</div>`
      : id === "colors" ? `<div class="su-grid colors">${COLORS.map(x => tile("colors", x, cap(x), "", A.colors.includes(x), true)).join("")}</div>`
      : id === "fit" ? `<div class="su-grid three">${FIT.map(([v, l, sub]) => tile("fit", v, l, sub, A.fit === v)).join("")}</div>`
      : `<label class="su-lab" for="su-city">Home city</label><input id="su-city" class="su-input" maxlength="80" autocomplete="address-level2" placeholder="e.g. Dubai" value="${esc(A.city)}"><label class="ad-check su-wx"><input type="checkbox" id="su-wx" ${A.weather ? "checked" : ""}> Style around the forecast</label>`;
    const save = async done => {
      const body = { preferred_name: A.name, preferred_styles: A.styles, preferred_occasions: A.occ, favorite_colors: A.colors, fit: A.fit, city: A.city, use_weather: !!(A.city && A.weather) };
      if (done && !replay) { body.walkthrough_done = true; body.onboarded = true; }
      PREFS = await api("/preferences", { method: "PUT", body });
    };
    const draw = () => {
      const s = steps[n], last = n === steps.length - 1;
      main.innerHTML = `<section class="su" aria-labelledby="su-h"><div class="su-top"><div class="su-prog" role="progressbar" aria-valuemin="1" aria-valuemax="${steps.length}" aria-valuenow="${n + 1}" aria-label="Setup progress"><i style="width:${((n + 1) / steps.length) * 100}%"></i></div><p class="at-eyebrow">Step ${n + 1} of ${steps.length}</p></div>
        <h1 class="at-display" id="su-h" tabindex="-1">${s.t}</h1><p class="at-lead">${s.p}</p><div class="su-body">${body(s.id)}</div><p class="err" id="su-err" role="alert"></p>
        <div class="su-actions">${n ? `<button class="at-btn" type="button" id="su-back">Back</button>` : `<span></span>`}<span class="su-r">${s.id !== "name" ? `<button class="at-link" type="button" id="su-skip">Skip</button>` : ""}<button class="at-btn primary lg" type="button" id="su-next">${last ? "Finish setup" : "Continue"}</button></span></div></section>`;
      $("#su-h").focus({ preventScroll: true });
      $$(".su-card").forEach(b => b.onclick = () => {
        const g = b.dataset.grp, v = b.dataset.val;
        if (g === "fit") { A.fit = A.fit === v ? "" : v; $$(".su-card").forEach(x => { const on = x.dataset.val === A.fit; x.classList.toggle("on", on); x.setAttribute("aria-pressed", on); }); return; }
        const arr = A[g], i = arr.indexOf(v); i < 0 ? arr.push(v) : arr.splice(i, 1);
        const on = i < 0; b.classList.toggle("on", on); b.setAttribute("aria-pressed", on);
      });
      const nm = $("#su-name"); if (nm) { nm.addEventListener("keydown", e => { if (e.key === "Enter") $("#su-next").click(); }); nm.focus(); }
      $("#su-back") && ($("#su-back").onclick = () => { collect(); n--; draw(); });
      $("#su-skip") && ($("#su-skip").onclick = () => { n++; draw(); });
      $("#su-next").onclick = guard(async () => {
        collect();
        if (s.id === "name" && !A.name) { $("#su-err").textContent = "Please enter a name, or any name you like to be called."; return; }
        if (!last) { n++; draw(); return; }
        $("#su-next").disabled = true; await save(true); finish();
      });
    };
    const collect = () => { const nm = $("#su-name"); if (nm) A.name = nm.value.trim(); const c = $("#su-city"); if (c) { A.city = c.value.trim(); A.weather = $("#su-wx").checked; } };
    const finish = () => {
      main.innerHTML = `<section class="su done"><p class="at-eyebrow">All set</p><h1 class="at-display">Welcome, <em>${esc(A.name)}.</em></h1><p class="at-lead">${replay ? "Your preferences are updated." : "Your profile is ready. Add a few pieces and OFTLY will start styling what you own."}</p>
        <div class="at-empty-actions" style="justify-content:flex-start"><a class="at-btn primary lg" href="#/add">Add my first piece</a><a class="at-btn" href="${replay ? "#/settings" : "#/"}">${replay ? "Back to settings" : "Go to Home"}</a></div></section>`;
      toast("Profile saved");
    };
    draw();
  }
  pages.start = pageSetup;

  /* ---------- Profile: identity, counts, favourites, recently worn, account and help ---------- */
  async function pageProfileStudio() {
    document.body.dataset.page = "profile";
    const [sum, outs, favs, hist] = await Promise.all([api("/summary"), api("/outfits"), api("/items?favorite=true&page_size=8"), api("/history?days=60")]);
    const P = PREFS, name = P.preferred_name || (SESSION && SESSION.display_name) || "You", L = a => (a && a.length ? a.map(x => cap(String(x).replace("-", " "))).join(", ") : "");
    const taste = [["Styles", L(P.preferred_styles)], ["Occasions", L(P.preferred_occasions)], ["Colours", L(P.favorite_colors)], ["Fit", cap(P.fit || "")], ["Home city", P.city || ""]];
    const stat = (n, l, h) => `<a class="pf-stat" href="${h}"><b>${n}</b><span>${l}</span></a>`;
    const link = (h, t, s) => `<li><a href="${h}"><span><b>${esc(t)}</b>${s ? `<small>${esc(s)}</small>` : ""}</span><i aria-hidden="true">›</i></a></li>`;
    main.innerHTML = `<div class="pf"><header class="pf-head"><div class="hm-me big" aria-hidden="true"><span>${esc(initial(name))}</span></div><div><p class="at-eyebrow">Your profile</p><h1 class="at-display">${esc(name)}</h1>${SESSION && SESSION.email ? `<p class="at-lead" style="margin-top:.3rem">${esc(SESSION.email)}</p>` : ""}</div><a class="at-btn" href="#/start?replay=1">Edit style profile</a></header>
      <div class="pf-stats">${stat(sum.total, sum.total === 1 ? "piece" : "pieces", "#/wardrobe")}${stat(outs.length, outs.length === 1 ? "saved look" : "saved looks", "#/outfits")}${stat(favs.total, favs.total === 1 ? "favourite" : "favourites", "#/wardrobe?favorite=true")}${stat(hist.entries.length, "worn recently", "#/diary")}</div>
      <section class="hm-sec"><div class="at-sec"><h2>Your <em>taste</em></h2><a class="at-link" href="#/start?replay=1">Edit</a></div><dl class="pf-taste">${taste.map(([k, v]) => `<div><dt>${k}</dt><dd>${v ? esc(v) : `<a href="#/start?replay=1">Add</a>`}</dd></div>`).join("")}</dl></section>
      ${favs.items.length ? `<section class="hm-sec"><div class="at-sec"><h2>Favourite <em>pieces</em></h2><a class="at-link" href="#/wardrobe?favorite=true">See all</a></div><div class="hm-rail rail-x">${favs.items.map(it => atCard(it)).join("")}</div></section>` : ""}
      ${hist.entries.length ? `<section class="hm-sec"><div class="at-sec"><h2>Recently <em>worn</em></h2><a class="at-link" href="#/diary">Diary</a></div><div class="hm-saved rail-x">${hist.entries.slice(0, 8).map(e => `<a class="st-alt" href="#/outfit/${e.outfit_id}">${miniStrip(e.outfit)}<b>${esc(e.outfit.name || "Outfit " + e.outfit_id)}</b><small>${esc(e.date)}</small></a>`).join("")}</div></section>` : ""}
      <div class="pf-menus"><section><h2 class="pf-h">Your style</h2><ul class="pf-menu">${link("#/outfits", "Saved outfits", "Looks you kept")}${link("#/diary", "Outfit diary", "What you wore, day by day")}${link("#/collections", "Collections", "Saved from Discover")}${link("#/faceoff", "Face-Off", "Compare two looks")}${link("#/refresh", "Closet refresh", "Underused pieces and gaps")}${link("#/memory", "What OFTLY has learned", "See and clear your taste history")}${link("#/learn", "Style guides", "Short, practical reading")}</ul></section>
        <section><h2 class="pf-h">Account and help</h2><ul class="pf-menu">${link("#/settings", "Settings", "Account, accessibility, your data")}${link("#/settings", "Privacy and data", "Export or delete what OFTLY holds, in Settings")}${link("#/help", "Help and support")}${link("#/privacy", "Privacy policy")}${link("#/terms", "Terms")}</ul>
          <button class="at-btn" type="button" id="pf-out">Sign out</button></section></div></div>`;
    $("#pf-out").onclick = guard(async () => { await api("/auth/logout", { method: "POST" }); SESSION = null; PREFS = {}; window.OFTLY_OPEN && OFTLY_OPEN.clear(); document.body.dataset.auth = "out"; location.hash = "#/login?msg=signedout"; });
  }
  pages.profile = pageProfileStudio;

  /* ---------- Item detail ---------- */
  async function pageItemStudio(id) {
    document.body.dataset.page = "item";
    const [it, st] = await Promise.all([api(`/items/${id}`), api(`/items/${id}/styling`).catch(() => ({ intro: "", ways: [], tips: [], partners: [], care: "" }))]);
    const cpw = it.price && it.wear_count ? (it.price / it.wear_count).toFixed(2) : null;
    const tags = [...(it.occasions || []).map(cap), ...(it.style ? [cap(it.style)] : []), ...(it.seasons || []).map(cap)].filter((v, k, a) => v && a.indexOf(v) === k).slice(0, 8);
    const fact = (k, v) => v ? `<div><dt>${k}</dt><dd>${esc(v)}</dd></div>` : "";
    main.innerHTML = `<div class="hm"><a class="at-link od-back" href="#/wardrobe">← Wardrobe</a>
      <article class="st it"><div class="it-ph">${img(it)}</div><div class="st-panel">
        <p class="at-eyebrow">${esc(it.category_label || "")}${it.brand ? " · " + esc(it.brand) : ""}${it.is_demo ? " · Sample item" : ""}</p><h1 class="st-title">${esc(it.name)}</h1>
        ${tags.length ? `<ul class="it-tags" aria-label="Tags">${tags.map(t => `<li>${esc(t)}</li>`).join("")}</ul>` : ""}
        <div class="pf-stats it-stats"><div class="pf-stat"><b>${it.wear_count || 0}</b><span>${it.wear_count === 1 ? "wear" : "wears"}</span></div><div class="pf-stat"><b>${it.last_worn ? esc(it.last_worn.slice(5)) : "–"}</b><span>last worn</span></div>${cpw ? `<div class="pf-stat"><b>${cpw}</b><span>per wear</span></div>` : ""}</div>
        <dl class="pf-taste it-facts">${fact("Colour", it.primary_color && cap(it.primary_color))}${fact("Fabric", it.material)}${fact("Pattern", it.pattern && it.pattern !== "solid" ? cap(it.pattern) : "")}${fact("Formality", FORMAL[it.formality || 0])}${fact("Price", it.price != null ? String(it.price) : "")}${fact("Status", it.status && cap(it.status))}</dl>
        ${it.notes ? `<p class="st-story" style="white-space:pre-wrap">${esc(it.notes)}</p>` : ""}${st.care ? `<p class="ad-hint"><b>Care.</b> ${esc(st.care)}</p>` : ""}
        <div class="st-actions"><a class="at-btn primary" href="#/ask?q=${encodeURIComponent("Style my " + it.name)}">Style this piece</a><button class="at-btn heart" type="button" id="it-fav" aria-pressed="${!!it.favorite}">${HEARTI}<span>${it.favorite ? "Favourite" : "Add to favourites"}</span></button><button class="at-btn" type="button" id="it-edit">Edit details</button></div>
        <div class="st-sub"><button class="at-link danger" type="button" id="it-del">Delete this piece</button></div></div></article>
      ${st.ways.length || st.intro ? `<section class="hm-sec"><div class="at-sec"><h2>How to <em>style it</em></h2></div>${st.intro ? `<p class="at-lead" style="margin-top:0">${esc(st.intro)}</p>` : ""}${st.ways.length ? `<div class="hm-saved rail-x" style="margin-top:1.2rem">${st.ways.map(o => `<div class="st-alt" style="cursor:default">${miniStrip(o)}<b>${esc(o.style.title)}</b><small>${esc(o.items.map(x => x.name).join(", "))}</small></div>`).join("")}</div>` : ""}</section>` : ""}
      ${st.partners.length ? `<section class="hm-sec"><div class="at-sec"><h2>Pairs <em>well with</em></h2></div><div class="hm-rail rail-x">${st.partners.map(p => atCard({ id: p.id, name: p.name, image_url: p.image_url, category: p.slot, category_label: cap(p.slot) }, { extra: p.reason ? "" : "" })).join("")}</div></section>` : ""}
      ${st.tips.length ? `<section class="hm-sec"><div class="at-sec"><h2>Good <em>to know</em></h2></div><ul class="st-why" style="padding-left:1.1rem;line-height:1.7">${st.tips.map(t => `<li>${esc(t)}</li>`).join("")}</ul><p class="ad-hint">General guidance for this kind of piece, not drawn from your wardrobe.</p></section>` : ""}</div>`;
    $("#it-fav").onclick = guard(async () => { await api(`/items/${id}`, { method: "PATCH", body: { favorite: !it.favorite } }); toast(it.favorite ? "Removed from favourites" : "Added to favourites"); route(); });
    $("#it-del").onclick = () => {
      const d = sheet(`<h2>Delete “${esc(it.name)}”?</h2><p class="at-lead" style="font-size:.95rem">Saved outfits that use it will lose this piece. This can’t be undone.</p><div class="wd-menu"><button class="at-btn danger" type="button" id="it-yes">Yes, delete</button><button class="at-btn" type="button" data-close>Keep it</button></div>`);
      d.querySelector("[data-close]").onclick = closeSheet;
      d.querySelector("#it-yes").onclick = guard(async () => { await api(`/items/${id}`, { method: "DELETE" }); closeSheet(); toast("Piece deleted"); location.hash = "#/wardrobe"; });
    };
    $("#it-edit").onclick = () => {
      const d = sheet(`<h2>Edit details</h2><form class="ad-fields" id="it-form" novalidate>
        <label>Name<input name="name" required maxlength="120" value="${esc(it.name)}"></label><div class="ad-cat">${OFTLY_CATS.picker(it.category)}</div>
        <label>Main colour<input name="primary_color" list="it-colors" value="${esc(it.primary_color || "")}"></label><datalist id="it-colors">${COLORS.map(c => `<option value="${c}">`).join("")}</datalist>
        <fieldset class="ad-occ"><legend>Occasions</legend>${checks("occasions", OCC, it.occasions || [])}</fieldset>
        <div class="ad-grid"><label>Brand<input name="brand" maxlength="80" value="${esc(it.brand || "")}"></label><label>Fabric<input name="material" maxlength="60" value="${esc(it.material || "")}"></label>
          <label>Price<input name="price" type="number" min="0" step="0.01" value="${it.price ?? ""}"></label><label>Style<select name="style">${opts(STYLES, it.style || "", "Not set")}</select></label>
          <label>Status<select name="status">${opts(["available", "laundry", "retired"], it.status || "available")}</select></label>
          <label class="ad-wide">Notes<textarea name="notes" maxlength="2000">${esc(it.notes || "")}</textarea></label></div>
        <p class="err" id="it-err" role="alert"></p><div class="ad-actions"><button class="at-btn primary" type="submit">Save changes</button><button class="at-btn" type="button" data-close>Cancel</button></div></form>`);
      d.querySelector("[data-close]").onclick = closeSheet; OFTLY_CATS.mountPicker(d.querySelector("[data-cp]"));
      d.querySelector("#it-form").onsubmit = guard(async e => {
        e.preventDefault(); const f = e.target, v = n => f.elements[n].value.trim(); const err = $("#it-err"); err.textContent = "";
        if (!v("name")) { err.textContent = "A piece needs a name."; return; }
        try { await api(`/items/${id}`, { method: "PATCH", body: { name: v("name"), category: f.elements.category.value || it.category, primary_color: v("primary_color"), brand: v("brand"), material: v("material"), price: v("price") === "" ? null : +v("price"), style: v("style"), status: v("status"), notes: v("notes"), occasions: checked(f, "occasions") } }); closeSheet(); toast("Saved"); route(); }
        catch (ex) { err.textContent = ex.message; }
      });
    };
  }
  pages.item = pageItemStudio;
})();
