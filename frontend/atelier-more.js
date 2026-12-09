/* Atelier: remaining screens (Settings, Discover, Collections, Learn, Face-Off, Refresh, Memory).
   Same data and handlers as before: only the presentation changed. Loaded after atelier-pages.js. */
(function () {
  "use strict";
  const resetGen = () => { GEN = { list: [], seen: [], occ: "", dest: "", day: 0, msg: "", weather: null }; };
  const head = (eyebrow, title, lead, back) => `${back ? `<a class="at-back" href="${back[0]}">← ${back[1]}</a>` : ""}<header class="mo-head"><p class="at-eyebrow">${eyebrow}</p><h1 class="at-display">${title}</h1>${lead ? `<p class="at-lead">${lead}</p>` : ""}</header>`;
  const goto = root => root.querySelectorAll("[data-goto]").forEach(b => b.onclick = () => { const t = document.getElementById(b.dataset.goto); if (t) t.scrollIntoView({ behavior: FX.motionOff() ? "auto" : "smooth", block: "start" }); });

  /* ---------- Settings ---------- */
  async function pageSettingsStudio() {
    document.body.dataset.page = "settings"; PREFS = await api("/preferences");
    const sel = (name, list, cur) => `<select name="${name}">${list.map(([v, l]) => `<option value="${v}" ${cur === v ? "selected" : ""}>${l}</option>`).join("")}</select>`;
    const secs = [["se-account", "Account"], ["se-access", "Accessibility"], ["se-about", "About you"], ["se-style", "Style"], ["se-data", "Your data"]];
    main.innerHTML = `<div class="se">${head("Settings", "Make it <em>yours</em>", "Your account, how OFTLY looks and reads, and what it knows about you.", ["#/profile", "Profile"])}
    <div class="se-grid"><div class="se-index" role="navigation" aria-label="Settings sections">${secs.map(([id, l]) => `<button type="button" data-goto="${id}">${l}</button>`).join("")}</div>
    <div class="se-body">
      <section class="se-card" id="se-account"><h2>Account</h2>${accountSection().replace(/<h2[^>]*>.*?<\/h2>/, "")}</section>
      <section class="se-card" id="se-access"><h2>Accessibility</h2><p class="at-lead">Presets for vision, colour vision, reading, movement and comfort, plus fine-tuning. Reopen it any time (Alt + A).</p><button class="at-btn" type="button" id="open-a11y2">Open accessibility settings</button></section>
      <form class="f se-form" id="pf">
      <section class="se-card" id="se-about"><h2>About you</h2><div class="se-fields">
        <label>Preferred name<input name="preferred_name" maxlength="80" autocomplete="given-name" value="${esc(PREFS.preferred_name)}"></label>
        <label>Gender <small>(optional)</small>${sel("gender", [["", "Skip"], ...OFTLY_CATS.GENDERS], OFTLY_CATS.normGender(PREFS.gender))}</label>
        <label>Preferred fit${sel("fit", [["", "No preference"], ["relaxed", "Relaxed"], ["regular", "Regular"], ["fitted", "Fitted"]], PREFS.fit)}</label>
        <label>Body type <small>(optional, shown only on your profile)</small><input name="body_type" maxlength="40" value="${esc(PREFS.body_type || "")}"></label>
        <label>Clothing size <small>(optional, e.g. M / 6)</small><input name="clothing_size" maxlength="20" value="${esc(PREFS.clothing_size || "")}"></label>
        <label>Shoe size <small>(optional, e.g. EU 38)</small><input name="shoe_size" maxlength="20" value="${esc(PREFS.shoe_size || "")}"></label>
        <label>City <small>(for weather)</small><input name="city" maxlength="80" autocomplete="address-level2" value="${esc(PREFS.city)}"></label>
        <label class="se-wide se-check"><input type="checkbox" name="use_weather" ${PREFS.use_weather ? "checked" : ""}> Use weather for suggestions. Sends only my city name to Open-Meteo (off by default).</label></div></section>
      <section class="se-card" id="se-style"><h2>Style</h2>
        <div class="se-group"><b>Preferred silhouettes</b>${checks("silhouettes", ["Fitted", "Flowing", "Relaxed", "Structured", "Oversized"], PREFS.silhouettes || [])}</div>
        <div class="se-group"><b>Preferred styles</b>${checks("preferred_styles", STYLES, PREFS.preferred_styles)}</div>
        <div class="se-group"><b>Preferred occasions</b>${checks("preferred_occasions", OCC, PREFS.preferred_occasions)}</div>
        <div class="se-fields"><label>Favourite colours <small>(comma separated)</small><input name="favorite_colors" list="colors" value="${esc(PREFS.favorite_colors.join(", "))}"></label>
        <label>Colours I avoid <small>(comma separated)</small><input name="disliked_colors" list="colors" value="${esc(PREFS.disliked_colors.join(", "))}"></label>
        <label>Default occasion<select name="default_occasion">${opts(OCC, PREFS.default_occasion, "Any")}</select></label></div><datalist id="colors">${COLORS.map(c => `<option value="${c}">`).join("")}</datalist>
        <div class="se-group"><b>Clothing categories</b><p class="at-lead">${CATS.filter(c => !c.parent).length - (PREFS.hidden_categories || []).length} of ${CATS.filter(c => !c.parent).length} shown. Hide what you don't wear and bring it back any time.</p><button type="button" class="at-btn sm" id="editcats">Edit categories</button></div>
        <div class="se-save"><button class="at-btn primary lg">Save preferences</button></div></section></form>
      <section class="se-card" id="se-data"><h2>Your data</h2><p class="at-lead">Export what OFTLY holds, or remove it. Deleting cannot be undone.</p>
        <div class="se-actions"><a class="at-btn" href="/api/export" download>Export data (JSON)</a><a class="at-btn" href="/api/export/backup" download>Backup (database + photos)</a>${CFG.demo_enabled ? '<button class="at-btn" id="rdemo">Remove sample items</button><button class="at-btn" data-act="demo">Load sample items (testing only)</button>' : ""}<button class="at-btn danger" id="wipe">Delete all my data</button></div>
        <p class="se-note">Your wardrobe. Reimagined. Style more, buy less. Outfit suggestions come from a transparent rule-based engine (colour harmony, formality, occasion, season, your preferences and wear history). Colour detection from photos is only a suggestion that you confirm.</p></section>
    </div></div></div>`;
    goto(main);
    const f = $("#pf"); $("#editcats").onclick = () => OFTLY_CATS.editSheet(() => pageSettingsStudio());
    f.onsubmit = guard(async e => { e.preventDefault(); const v = n => f.elements[n].value, list = n => v(n).split(",").map(s => s.trim().toLowerCase()).filter(Boolean);
      PREFS = await api("/preferences", { method: "PUT", body: { preferred_styles: checked(f, "preferred_styles"), preferred_occasions: checked(f, "preferred_occasions"), favorite_colors: list("favorite_colors"), default_occasion: v("default_occasion"),
        preferred_name: v("preferred_name").trim(), gender: v("gender"), body_type: v("body_type").trim(), clothing_size: v("clothing_size").trim(), shoe_size: v("shoe_size").trim(), silhouettes: checked(f, "silhouettes"), fit: v("fit"), city: v("city").trim(), use_weather: f.elements.use_weather.checked, disliked_colors: list("disliked_colors") } });
      resetGen(); toast("Preferences saved"); });
    $("#open-a11y2").onclick = () => OFTLYA11y.open(); wireAccount();
    if ($("#rdemo")) $("#rdemo").onclick = guard(async () => { if (confirm("Remove all demo items?")) { const r = await api("/demo", { method: "DELETE" }); GEN.list = []; toast(`Removed ${r.removed} demo items`); } });
    $("#wipe").onclick = guard(async () => { if (prompt("This permanently deletes every item, outfit and photo. Type DELETE to confirm.") === "DELETE") { await api("/data?confirm=true", { method: "DELETE" }); resetGen(); PREFS = await api("/preferences"); toast("All data deleted"); location.hash = "#/"; } });
  }
  pages.settings = pageSettingsStudio;

  /* ---------- Discover ---------- */
  async function pageDiscoverStudio(_, q) {
    document.body.dataset.page = "discover";
    const g = q.group || "", term = (q.q || "").trim();
    const [r, all] = await Promise.all([term ? api("/inspiration/search?q=" + encodeURIComponent(term)) : api("/inspiration" + (g ? "?group=" + encodeURIComponent(g) : "")), api("/inspiration")]);
    const groups = all.groups; if (term) rememberSearch(term);
    main.innerHTML = `<div class="mo">${head("Discover", "Ideas worth <em>wearing</em>", "Looks to borrow from. Open one to see how much of it your own wardrobe can already make.")}
      <form class="mo-search" id="sform" role="search"><label class="at-search"><span class="sr">Search looks</span><svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true"><circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/></svg><input id="sq" type="search" list="sugs" maxlength="120" value="${esc(term)}" placeholder="Try “old money aesthetic”"></label><button class="at-btn primary" type="submit">Search</button></form>
      <datalist id="sugs">${[...SEARCHES(), ...IDEAS].map(x => `<option value="${esc(x)}">`).join("")}</datalist>
      <div class="at-chips" role="group" aria-label="Categories"><a class="at-chip ${g || term ? "" : "on"}" href="#/discover">All</a>${groups.map(x => `<a class="at-chip ${g === x ? "on" : ""}" href="#/discover?group=${encodeURIComponent(x)}">${esc(x)}</a>`).join("")}</div>
      ${term ? `<p class="at-lead" role="status">${r.looks.length} look${r.looks.length === 1 ? "" : "s"} for “${esc(term)}”. Search matches the words in looks (occasion, colours, pieces). It does not read pictures.</p>` : ""}
      ${r.looks.length ? `<div class="mo-looks" id="feed">${r.looks.map(lookCard).join("")}</div>` : `<div class="mo-empty"><h2>No looks match that yet</h2><p>Try ${IDEAS.slice(0, 3).map(x => `<a href="#/discover?q=${encodeURIComponent(x)}">${esc(x)}</a>`).join(", ")}, or <a href="#/ask?q=${encodeURIComponent(term)}">ask the stylist</a> to build something from your wardrobe.</p></div>`}
      <p class="mo-more"><a class="at-link" href="#/collections">Your collections</a><a class="at-link" href="#/learn">Style guides</a></p></div>`;
    $("#sform").onsubmit = e => { e.preventDefault(); const v = $("#sq").value.trim(); location.hash = v ? `#/discover?q=${encodeURIComponent(v)}` : "#/discover"; };
    $("#feed")?.addEventListener("click", e => { const b = e.target.closest("[data-save]"); if (!b) return; e.preventDefault(); guard(async () => { await ensureCollections(); await saveSheet(b.dataset.save, () => route()); })(); });
  }
  pages.discover = pageDiscoverStudio;

  /* ---------- Collections ---------- */
  async function pageCollectionsStudio() {
    document.body.dataset.page = "collections";
    await ensureCollections(); const [cols, all] = await Promise.all([api("/collections"), api("/inspiration")]);
    const byId = Object.fromEntries(all.looks.map(l => [l.id, l]));
    main.innerHTML = `<div class="mo">${head("Collections", "Looks you <em>saved</em>", "Everything you kept from Discover, in the groups you chose.", ["#/profile", "Profile"])}
      <div class="mo-cols">${cols.map((c, k) => { const l = c.cover && byId[c.cover];
        return `<a class="mo-col" href="#/collection/${c.id}"><span class="mo-col-ph">${l ? lookVis(l, k) : `<span class="mo-col-empty">${esc(c.name.slice(0, 1))}</span>`}</span><b>${esc(c.name)}</b><small>${c.looks} look${c.looks === 1 ? "" : "s"}</small></a>`; }).join("")}</div></div>`;
  }
  pages.collections = pageCollectionsStudio;

  /* ---------- Style guides ---------- */
  function pageLearnStudio(id) {
    document.body.dataset.page = "learn";
    const g = id && GUIDES.find(x => x.id === id);
    if (id && !g) { main.innerHTML = '<div class="mo-empty"><h2>Guide not found</h2><a class="at-btn" href="#/learn">All guides</a></div>'; return; }
    main.innerHTML = g ? `<article class="mo mo-article">${head("Style guide", esc(g.title), esc(g.lede), ["#/learn", "Style guides"])}${g.sections.map(([h, t]) => `<h2>${esc(h)}</h2><p>${esc(t)}</p>`).join("")}</article>`
      : `<div class="mo">${head("Style guides", "Short, practical <em>reading</em>", "General guidance, not drawn from your wardrobe.", ["#/profile", "Profile"])}<div class="mo-guides">${GUIDES.map((x, k) => `<a class="mo-guide" href="#/learn/${x.id}"><span>${String(k + 1).padStart(2, "0")}</span><h2>${esc(x.title)}</h2><p>${esc(x.blurb)}</p></a>`).join("")}</div></div>`;
  }
  pages.learn = pageLearnStudio;

  /* ---------- Face-Off ---------- */
  async function pageFaceoffStudio() {
    document.body.dataset.page = "faceoff";
    const draw = async () => {
      const r = await api("/faceoff/pair?seed=" + Math.floor(Math.random() * 1e9));
      if (!r.ok) { $("#fo").innerHTML = `<div class="mo-empty"><h2>Not enough variety yet</h2><p>${esc(r.message)}</p><a class="at-btn primary" href="#/add">Add an item</a></div>`; return; }
      const side = (k, o) => `<section class="fo-side" aria-label="Look ${k.toUpperCase()}"><span class="at-eyebrow">Look ${k.toUpperCase()}</span><div class="fo-grid">${o.items.slice(0, 4).map(x => `<a class="at-card-ph" href="#/item/${x.id}">${img(x)}</a>`).join("")}</div><b>${esc(o.style.title)}</b><small>${o.items.map(x => esc(x.name)).join(", ")}</small><button class="at-btn primary" data-pick="${k}">I prefer this</button></section>`;
      $("#fo").innerHTML = `<div class="fo-vs">${side("a", r.a)}<span class="fo-or" aria-hidden="true">or</span>${side("b", r.b)}</div><p class="fo-ai"><b>${r.ai_pick === "tie" ? "Too close to call." : "The engine suggests Look " + r.ai_pick.toUpperCase() + "."}</b> ${esc(r.reason)}</p><div class="fo-skip"><button class="at-btn" data-pick="skip">Skip this pair</button></div><p class="se-note">A recommendation from the scoring engine. Your choice is what is saved.</p>`;
      $("#fo").onclick = guard(async e => { const b = e.target.closest("[data-pick]"); if (!b) return;
        await api("/faceoffs", { method: "POST", body: { a: r.a.item_ids, b: r.b.item_ids, ai_pick: r.ai_pick, choice: b.dataset.pick } });
        toast(b.dataset.pick === "skip" ? "Skipped" : "Saved. OFTLY will favour that look."); await draw(); });
    };
    main.innerHTML = `<div class="mo">${head("Face-Off", "Which look do you <em>prefer</em>?", "Two different outfits from your own wardrobe. Your pick teaches Style Me what you like.", ["#/profile", "Profile"])}<div id="fo"><div class="skeleton" style="min-height:260px"></div></div><section class="mo-sec"><h2>Your past picks</h2><div id="folist"></div></section></div>`;
    await draw();
    const past = await api("/faceoffs");
    $("#folist").innerHTML = past.length ? `<ul class="pf-menu">${past.map(p => `<li><span class="mo-row">${p.choice === "skip" ? "Skipped" : "You chose Look " + p.choice.toUpperCase()}, OFTLY suggested ${p.ai_pick === "tie" ? "neither" : "Look " + p.ai_pick.toUpperCase()} <small>${esc(String(p.created_at).slice(0, 10))}</small></span></li>`).join("")}</ul>` : '<p class="at-lead">No picks yet.</p>';
  }
  pages.faceoff = pageFaceoffStudio;

  /* ---------- Closet refresh: real data only ---------- */
  async function pageRefreshStudio() {
    document.body.dataset.page = "refresh";
    const [ins, ed, items] = await Promise.all([api("/insights"), api("/editorial"), api("/items?sort=least_worn&page_size=60")]);
    const old = i => i.status === "available" && (!i.last_worn || (Date.now() - new Date(i.last_worn)) / 864e5 > 90);
    const resting = items.items.filter(old).slice(0, 8), n90 = ins.dormant_90d ?? resting.length;
    const once = items.items.find(i => i.status === "available" && i.wear_count === 1);
    main.innerHTML = `<div class="mo">${head("Closet refresh", "More potential in what you <em>own</em>", "Based on your actual wear history and pieces. Nothing here is estimated.", ["#/profile", "Profile"])}
      <section class="mo-sec"><h2>Underused <em>pieces</em></h2>${resting.length ? `<p class="at-lead"><b>${n90} item${n90 === 1 ? "" : "s"}</b> not worn in the last 90 days (${ins.never_worn} never worn).</p><div class="hm-rail rail-x">${resting.map(i => atCard(i)).join("")}</div>` : '<p class="at-lead">Nothing is resting. Everything available has been worn in the last 90 days.</p>'}</section>
      <section class="mo-sec"><h2>Style <em>differently</em></h2>${once ? `<p class="at-lead">You’ve only worn your ${esc(once.name)} once. <a class="at-link" href="#/ask?q=${encodeURIComponent("Style my " + once.name)}">See new looks with it</a></p>` : ""}${ed.one_piece_ways ? `<p class="at-lead">Your ${esc(ed.one_piece_ways.item.name)} works in ${ed.one_piece_ways.ways.length} different outfits. <a class="at-link" href="#/item/${ed.one_piece_ways.item.id}">See them</a></p>` : ""}${!once && !ed.one_piece_ways ? '<p class="at-lead">Wear a few more pieces and ideas will appear here.</p>' : ""}</section>
      <section class="mo-sec"><h2>Missing <em>pieces</em></h2>${ins.unlock ? `<p class="at-lead"><b>1 ${esc(ins.unlock.label.replace(/^an? /, ""))} could add ${ins.unlock.gain} new outfit combination${ins.unlock.gain === 1 ? "" : "s"}.</b> Counted from ${esc(ins.unlock.basis)}. It counts combinations, not how good each one is.</p>` : '<p class="at-lead">No single piece would clearly unlock more outfits right now.</p>'}
      ${(ins.duplicates || []).length ? `<h3 class="mo-h3">Possible duplicates</h3><ul class="pf-menu">${ins.duplicates.map(d => `<li><span class="mo-row">${d.item_ids.map((id, k) => `<a href="#/item/${id}">${esc(d.names[k])}</a>`).join(" and ")} <small>${esc(d.reason)}</small></span></li>`).join("")}</ul>` : ""}</section></div>`;
  }
  pages.refresh = pageRefreshStudio;

})();
