/* OFTLY 2.0 screens: Discover, looks, collections, Profile, style guides and the editorial item page. Loaded after app.js (shares its helpers).
   Every piece of user or server text goes through esc(). */
const sheet = html => { const d = $("#dlg"); d.className = "sheet"; d.innerHTML = html; d.showModal(); d.onclose = () => { d.className = ""; }; return d; };
const closeSheet = () => { const d = $("#dlg"); if (d.open) d.close(); };
const HEART = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round" aria-hidden="true"><path d="M12 20s-7-4.4-7-10a4 4 0 0 1 7-2.4A4 4 0 0 1 19 10c0 5.6-7 10-7 10z"/></svg>';
const lum = h => { const n = parseInt(h.slice(1), 16), c = [n >> 16, (n >> 8) & 255, n & 255].map(v => { v /= 255; return v <= .03928 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4; }); return .2126 * c[0] + .7152 * c[1] + .0722 * c[2]; };
const lookVis = (l, k = 0) => {
  const sw = l.palette.map(c => FX.hex(c)), ph = (window.OFTLY_PHOTOS || {})[l.id], name = `Colour palette: ${l.palette.join(", ")}`;
  if (ph && ph.src) return `<div class="lookvis has-photo" role="img" aria-label="${esc(ph.alt || l.title)}"><img class="photo-fill" src="${esc(ph.src)}"${ph.srcset ? ` srcset="${esc(ph.srcset)}" sizes="(min-width:1100px) 25vw,(min-width:700px) 33vw,50vw"` : ""}${ph.w ? ` width="${ph.w}" height="${ph.h}"` : ""} alt="" loading="lazy" decoding="async"><span class="swatchbar" aria-hidden="true">${sw.map(h => `<i style="background:${h}"></i>`).join("")}</span>${ph.credit ? `<span class="photo-credit">${esc(ph.credit)}</span>` : ""}</div>`;
  return `<div class="lookvis v${(k + (k >> 3)) % 4}" style="--n:${l.palette.length}" role="img" aria-label="${esc(name)}">${l.palette.map((c, j) => `<i style="background:${sw[j]}"><b>${esc(c)}</b></i>`).join("")}</div>`;
};
const AR = ["3/4", "1/1", "4/5", "2/3", "4/5", "5/6"];
const lookCard = (l, k) => `<article class="mcard lookcard" data-look="${esc(l.id)}"><a href="#/look/${esc(l.id)}" aria-label="${esc(l.title)}"><div class="ph" style="--ar:${AR[k % AR.length]}"><span class="tile-no" aria-hidden="true">${String(k + 1).padStart(2, "0")}</span>${lookVis(l, k)}</div>
  <div class="meta"><b>${esc(l.title)}</b><span>${esc(l.group)}${l.occasion && l.occasion.toLowerCase() !== l.group.toLowerCase() ? ", " + esc(cap(l.occasion)) : ""}</span></div></a>
  <button class="heart" data-save="${esc(l.id)}" aria-pressed="${l.saved_in && l.saved_in.length ? "true" : "false"}" aria-label="${l.saved_in && l.saved_in.length ? "Saved. Change collections for" : "Save"} ${esc(l.title)}">${HEART}</button></article>`;

/* save-to-collection sheet */
async function saveSheet(lookId, onDone) {
  const [cols, all] = await Promise.all([api("/collections"), api("/inspiration")]);
  const look = all.looks.find(l => l.id === lookId); if (!look) return;
  const draw = () => {
    const d = sheet(`<h2>Save to a collection</h2><p class="muted">${esc(look.title)}</p>
      <div class="chips" role="group" aria-label="Collections">${cols.map(c => `<label class="chip"><input type="checkbox" data-col="${c.id}" ${look.saved_in.includes(c.id) ? "checked" : ""}>${esc(c.name)}</label>`).join("") || '<span class="muted">No collections yet. Create one below.</span>'}</div>
      <form class="row" id="newcol"><label class="sr" for="cn" style="flex:1"><span class="cap">New collection</span><input id="cn" maxlength="60" placeholder="e.g. College Fits" style="width:100%"></label><button class="btn" type="submit">Create</button></form>
      <p class="muted" id="cerr" role="status"></p><div class="row"><button class="btn primary" data-close>Done</button></div>`);
    d.querySelector("[data-close]").onclick = () => { closeSheet(); onDone && onDone(); };
    d.querySelectorAll("[data-col]").forEach(b => b.onchange = guard(async () => {
      const id = +b.dataset.col; await api(`/collections/${id}/looks/${encodeURIComponent(lookId)}`, { method: b.checked ? "PUT" : "DELETE" });
      look.saved_in = b.checked ? [...look.saved_in, id] : look.saved_in.filter(x => x !== id); }));
    d.querySelector("#newcol").onsubmit = async e => { e.preventDefault(); const n = d.querySelector("#cn").value.trim(); if (!n) return;
      try { const c = await api("/collections", { method: "POST", body: { name: n } }); cols.push(c); await api(`/collections/${c.id}/looks/${encodeURIComponent(lookId)}`, { method: "PUT" }); look.saved_in.push(c.id); draw(); }
      catch (err) { d.querySelector("#cerr").textContent = err.message; } };
  };
  draw();
}
const DEFAULT_COLLECTIONS = ["Everyday Style", "College Fits", "Future Purchases", "Minimal Wardrobe", "Special Occasions"];
async function ensureCollections() {
  const have = await api("/collections");
  if (have.length) return;
  for (const n of DEFAULT_COLLECTIONS) { try { await api("/collections", { method: "POST", body: { name: n } }); } catch { /* a concurrent tab created it: fine */ } }
}

const SEARCHES = () => { try { return JSON.parse(localStorage.getItem("oftly.searches") || "[]"); } catch { return []; } };
const rememberSearch = q => { try { localStorage.setItem("oftly.searches", JSON.stringify([q, ...SEARCHES().filter(x => x !== q)].slice(0, 6))); } catch { /* storage blocked: fine */ } };
const IDEAS = ["Minimalist summer outfits", "Old money aesthetic", "Casual airport outfits", "Black dress styling", "Elegant office outfits", "Wedding guest inspiration", "Neutral capsule wardrobe", "Date night outfits"];
async function pageDiscover(_, q) {
  document.body.dataset.page = "discover";
  const g = q.group || "", term = (q.q || "").trim();
  const r = term ? await api("/inspiration/search?q=" + encodeURIComponent(term)) : await api("/inspiration" + (g ? "?group=" + encodeURIComponent(g) : ""));
  const groups = (await api("/inspiration")).groups;
  if (term) rememberSearch(term);
  main.innerHTML = `<div class="mag-hero"><h1>Ideas worth <em>wearing</em></h1><p>Looks to borrow from. Open one to see how much of it your own wardrobe can already make.</p></div>
  <form class="row" id="sform" role="search" style="flex-wrap:nowrap"><label class="sr" style="flex:1"><span class="cap">Search looks</span><input id="sq" type="search" list="sugs" maxlength="120" value="${esc(term)}" placeholder="Try “old money aesthetic”" style="width:100%"></label><button class="btn" type="submit">Search</button></form>
  <datalist id="sugs">${[...SEARCHES(), ...IDEAS].map(x => `<option value="${esc(x)}">`).join("")}</datalist>
  <div class="stickybar"><div class="hchips" role="group" aria-label="Categories"><a class="chip ${g || term ? "" : "on"}" href="#/discover">All</a>${groups.map(x => `<a class="chip ${g === x ? "on" : ""}" href="#/discover?group=${encodeURIComponent(x)}">${esc(x)}</a>`).join("")}</div></div>
  ${term ? `<p class="muted" role="status">${r.looks.length} look${r.looks.length === 1 ? "" : "s"} for “${esc(term)}”. Search matches the words in looks (occasion, colours, pieces); it does not read pictures.</p>` : ""}
  ${r.looks.length ? `<div class="masonry" id="feed">${r.looks.map(lookCard).join("")}</div>` : `<div class="empty"><h3>No looks match that yet</h3><p>Try ${IDEAS.slice(0, 3).map(x => `<a class="link" href="#/discover?q=${encodeURIComponent(x)}">${esc(x)}</a>`).join(", ")}, or <a class="link" href="#/ask?q=${encodeURIComponent(term)}">ask the stylist</a> to build something from your wardrobe.</p></div>`}
  <p class="muted" style="margin-top:1.5rem"><a class="link" href="#/collections">Your collections</a>, <a class="link" href="#/learn">Style guides</a></p>`;
  $("#sform").onsubmit = e => { e.preventDefault(); const v = $("#sq").value.trim(); location.hash = v ? `#/discover?q=${encodeURIComponent(v)}` : "#/discover"; };
  $("#feed")?.addEventListener("click", e => { const b = e.target.closest("[data-save]"); if (!b) return; e.preventDefault();
    guard(async () => { await ensureCollections(); await saveSheet(b.dataset.save, () => route()); })(); });
}

async function pageLook(id) {
  document.body.dataset.page = "look";
  const [all, m] = await Promise.all([api("/inspiration"), api(`/inspiration/${encodeURIComponent(id)}/match`)]);
  const l = all.looks.find(x => x.id === id);
  if (!l) { main.innerHTML = '<div class="empty"><h2>Look not found</h2><a class="btn" href="#/discover">Back to Discover</a></div>'; return; }
  const by = Object.fromEntries(m.items.map(i => [i.id, i]));
  const wearable = m.complete;
  const similar = all.looks.filter(x => x.id !== l.id && (x.group === l.group || x.tags.some(t => l.tags.includes(t)))).slice(0, 4);
  main.innerHTML = `<p><a href="#/discover">← Discover</a></p>
  <div class="item-hero"><div class="ph lookcard" style="aspect-ratio:4/5">${lookVis(l)}</div>
  <div><h1>${esc(l.title)}</h1><p class="story">${esc(l.about)}</p>
    <p><span class="status ${wearable ? "ok" : ""}" id="lstatus">${esc(m.summary)}</span></p>
    <ul class="pieces-list" aria-label="Pieces in this look">${m.pieces.map(p => { const it = p.item_id ? by[p.item_id] : null;
      return it ? `<li><a class="ph" href="#/item/${it.id}">${img({ image_url: it.image_url, name: it.name, category_label: it.category })}</a><div><b>${esc(it.name)}</b><br><small>${p.match === "exact" ? "Exact match" : p.match === "close" ? "Close match" : "Stand-in"} for ${esc(p.want)}</small></div></li>`
        : `<li class="missing"><div class="ph"><span class="noimg">Missing</span></div><div><b>${esc(cap(p.want))}</b><br><small>${p.required ? "You do not own this yet." : "Optional. Not in your wardrobe."}</small></div></li>`; }).join("")}</ul>
    ${m.notes && m.notes.length ? `<ul class="muted">${m.notes.map(n => `<li>${esc(n)}</li>`).join("")}</ul>` : ""}
    <div class="row">${wearable ? '<button class="btn primary" id="wearlook">Save this as an outfit</button>' : ""}<button class="btn" data-save="${esc(l.id)}">Save to a collection</button><button class="btn ghost" id="sharelook">Share</button></div></div></div>
  ${similar.length ? `<section class="mod"><h2>Similar looks</h2><div class="masonry">${similar.map(lookCard).join("")}</div></section>` : ""}`;
  $("#sharelook").onclick = guard(async () => { const url = location.origin + "/#/look/" + l.id; if (navigator.share) { try { await navigator.share({ title: l.title + ", OFTLY", url }); } catch { /* cancelled */ } } else { await navigator.clipboard.writeText(url); toast("Link copied"); } });
  $("[data-save]").onclick = guard(async () => { await ensureCollections(); await saveSheet(l.id); });
  $("#wearlook")?.addEventListener("click", guard(async () => { const o = await api("/outfits", { method: "POST", body: { name: l.title, item_ids: m.item_ids } }); toast("Saved to your outfits"); location.hash = `#/outfit/${o.id}`; }));
}

async function pageCollections() {
  document.body.dataset.page = "collections";
  await ensureCollections(); const cols = await api("/collections");
  main.innerHTML = `<p><a href="#/profile">← Profile</a></p><h1>Collections</h1><p class="muted">Looks you saved from Discover.</p>
  <ul class="menu">${cols.map(c => `<li><a href="#/collection/${c.id}"><span><b>${esc(c.name)}</b>${c.cover ? `<small>Cover: ${esc(c.cover.replace(/-/g, " "))}</small>` : ""}<small>${c.looks} look${c.looks === 1 ? "" : "s"}</small></span></a></li>`).join("")}</ul>`;
}
async function pageCollection(id) {
  document.body.dataset.page = "collection";
  const [c, cols] = await Promise.all([api(`/collections/${+id}`), api("/collections")]);
  main.innerHTML = `<p><a href="#/collections">← Collections</a></p><div class="row between"><h1>${esc(c.name)}</h1><div class="row"><button class="btn sm" id="rencol">Rename</button><button class="btn sm danger" id="delcol">Delete</button></div></div>
  ${c.looks.length ? `<div class="masonry" id="clooks">${c.looks.map((l, k) => `<div>${lookCard({ ...l, saved_in: [c.id] }, k)}<div class="row" style="margin:-.4rem 0 .8rem"><button class="btn sm ghost" data-cover="${esc(l.id)}" aria-pressed="${c.cover === l.id}">${c.cover === l.id ? "Cover ✓" : "Make cover"}</button><button class="btn sm ghost" data-move="${esc(l.id)}">Move</button><button class="btn sm ghost" data-rm="${esc(l.id)}">Remove</button></div></div>`).join("")}</div>` : '<div class="empty"><h3>Empty for now</h3><p>Save a look from Discover and it will appear here.</p><a class="btn" href="#/discover">Open Discover</a></div>'}`;
  $("#delcol").onclick = guard(async () => { if (!confirm(`Delete the collection “${c.name}”? The looks themselves are not affected.`)) return; await api(`/collections/${c.id}`, { method: "DELETE" }); location.hash = "#/collections"; });
  $("#rencol").onclick = () => { const d = sheet(`<h2>Rename collection</h2><form id="rf"><label>Name<input id="rn" maxlength="60" value="${esc(c.name)}" style="width:100%"></label><p class="err" id="rerr" role="status"></p><div class="row"><button class="btn primary" type="submit">Save</button><button class="btn ghost" type="button" data-close>Cancel</button></div></form>`);
    d.querySelector("[data-close]").onclick = closeSheet;
    d.querySelector("#rf").onsubmit = async e => { e.preventDefault(); try { await api(`/collections/${c.id}`, { method: "PATCH", body: { name: d.querySelector("#rn").value } }); closeSheet(); route(); } catch (err) { d.querySelector("#rerr").textContent = err.message; } }; };
  $("#clooks")?.addEventListener("click", guard(async e => {
    const cv = e.target.closest("[data-cover]"), mv = e.target.closest("[data-move]"), rm = e.target.closest("[data-rm]");
    if (cv) { await api(`/collections/${c.id}`, { method: "PATCH", body: { cover: cv.dataset.cover } }); toast("Cover set"); route(); }
    if (rm) { await api(`/collections/${c.id}/looks/${encodeURIComponent(rm.dataset.rm)}`, { method: "DELETE" }); toast("Removed from collection"); route(); }
    if (mv) { const others = cols.filter(x => x.id !== c.id); if (!others.length) { toast("Create another collection first"); return; }
      const d = sheet(`<h2>Move to</h2><div class="chips" role="group">${others.map(o => `<button class="chip" data-to="${o.id}">${esc(o.name)}</button>`).join("")}</div><div class="row"><button class="btn ghost" data-close>Cancel</button></div>`);
      d.querySelector("[data-close]").onclick = closeSheet;
      d.querySelectorAll("[data-to]").forEach(b => b.onclick = guard(async () => { await api(`/collections/${c.id}/looks/${encodeURIComponent(mv.dataset.move)}/move`, { method: "POST", body: { to: +b.dataset.to } }); closeSheet(); toast("Moved"); route(); })); }
  }));
  $("#clooks")?.addEventListener("click", e => { const b = e.target.closest("[data-save]"); if (b) { e.preventDefault(); guard(() => saveSheet(b.dataset.save, () => route()))(); } });
}

async function pageProfile() {
  document.body.dataset.page = "profile";
  const [sum, outs] = await Promise.all([api("/summary"), api("/outfits")]);
  const row = (h, t, s) => `<li><a href="${h}"><span><b>${esc(t)}</b>${s ? `<small>${esc(s)}</small>` : ""}</span></a></li>`;
  const name = PREFS.preferred_name || SESSION.display_name || "You";
  const P = PREFS, L = a => (a && a.length ? a.map(cap).join(", ") : "");
  const sp = [["Body type", P.body_type], ["Style preference", L(P.preferred_styles)], ["Favourite colours", L(P.favorite_colors)], ["Preferred silhouettes", L(P.silhouettes)], ["Clothing size", P.clothing_size], ["Shoe size", P.shoe_size]];
  const loved = outs.filter(o => o.items && o.items.length);
  main.innerHTML = `<div class="mag-hero prof-hero"><div class="avatar" aria-hidden="true">${esc(name[0].toUpperCase())}</div><h1>${esc(name)}</h1><p>${sum.total} piece${sum.total === 1 ? "" : "s"} in your wardrobe. <a href="#/settings" id="editprof">Edit Profile</a></p></div>
  <section class="mod" aria-labelledby="msp"><h2 id="msp">My Style Profile</h2><dl class="facts">${sp.map(([k, v]) => `<dt>${k}</dt><dd>${v ? esc(v) : '<a href="#/settings">Add</a>'}</dd>`).join("")}</dl><p class="muted">Only what you have saved. Sizes and body type are kept for you and are not used to score outfits.</p></section>
  <section class="mod" aria-labelledby="mlv"><h2 id="mlv">Looks you loved <span id="lovedn">${loved.length}</span></h2>${loved.length ? `<div class="loved-row">${loved.map(o => `<a class="loved" href="#/outfit/${o.id}" aria-label="${esc(o.name || "Saved look")}"><div class="minigrid">${o.items.slice(0, 4).map(x => `<div class="ph">${img(x)}</div>`).join("")}</div></a>`).join("")}</div>` : '<p class="muted">Nothing saved yet. Hearts and saved looks appear here.</p>'}</section>
  <ul class="menu" aria-label="Your style">${row("#/diary", "Outfit diary", "What you wore, day by day")}${row("#/outfits", "Saved outfits", "Looks you kept")}${row("#/collections", "Collections", "Saved from Discover")}${row("#/faceoff", "Face-Off", "Compare two looks")}${row("#/refresh", "Closet Refresh", "Underused pieces and ideas")}${row("#/memory", "Style memory", "What OFTLY has learned")}${row("#/learn", "Style guides", "Fabrics, fits, colour and care")}</ul>
  <ul class="menu" aria-label="Account and help">${row("#/settings", "Settings", "Preferences, accessibility, your data")}${row("#/help", "Help & support")}${row("#/community", "Community")}${row("#/app", "Get the app")}${row("#/privacy", "Privacy")}${row("#/terms", "Terms")}</ul>`;
}

function pageLearn(id) {
  document.body.dataset.page = "learn";
  const g = id && GUIDES.find(x => x.id === id);
  if (id && !g) { main.innerHTML = '<div class="empty"><h2>Guide not found</h2><a class="btn" href="#/learn">All guides</a></div>'; return; }
  main.innerHTML = g ? `<p><a href="#/learn">← Style guides</a></p><article class="article"><h1>${esc(g.title)}</h1><p class="lede">${esc(g.lede)}</p>${g.sections.map(([h, t]) => `<h2>${esc(h)}</h2><p>${esc(t)}</p>`).join("")}</article>`
    : `<p><a href="#/profile">← Profile</a></p><h1>Style guides</h1><p class="muted">Short, practical reading. General guidance, not drawn from your wardrobe.</p><div class="guide-grid">${GUIDES.map(x => `<a class="guide-card" href="#/learn/${x.id}"><h2>${esc(x.title)}</h2><p class="muted" style="margin:0">${esc(x.blurb)}</p></a>`).join("")}</div>`;
}

/* ---------- editorial item page ---------- */
async function pageItem(id) {
  document.body.dataset.page = "item";
  const [it, st] = await Promise.all([api(`/items/${id}`), api(`/items/${id}/styling`)]);
  const cpw = it.price && it.wear_count ? (it.price / it.wear_count).toFixed(2) : null;
  const fact = (k, v) => v ? `<dt>${k}</dt><dd>${esc(v)}</dd>` : "";
  const tags = [...(it.occasions || []).map(cap), ...(it.style ? [cap(it.style)] : []), ...(it.seasons || []).map(cap)].filter((v, k, a) => v && a.indexOf(v) === k).slice(0, 6);
  main.innerHTML = `<header class="lk-bar item-bar"><a class="sm-circ" href="#/wardrobe" aria-label="Back to closet">‹</a><span></span><span></span><button class="sm-circ" id="imore" type="button" aria-label="More options">⋯</button></header>
  <div class="item-hero"><div class="ph">${img(it)}</div><div><span class="cap">${esc(it.category_label)}${it.is_demo ? ", Demo item" : ""}</span><div class="row between"><h1>${esc(it.name)}</h1><button class="btn sm heart" id="fav" aria-pressed="${!!it.favorite}" aria-label="${it.favorite ? "Remove from favourites" : "Mark as favourite"}">${HEART}</button></div>
    ${it.brand ? `<p class="brand-line">${esc(String(it.brand).toUpperCase())}</p>` : ""}${tags.length ? `<ul class="tagrow" aria-label="Tags">${tags.map(t => `<li>${esc(t)}</li>`).join("")}</ul>` : ""}
    <details class="meta-more"><summary>Details</summary><dl class="facts"><dt>Worn</dt><dd>${it.wear_count || 0} ${it.wear_count === 1 ? "time" : "times"}</dd><dt>Last worn</dt><dd>${it.last_worn ? esc(it.last_worn) : "Not worn yet"}</dd><dt>Colour</dt><dd>${esc(it.primary_color || "Not set")}</dd><dt>Material</dt><dd>${esc(it.material || "Not set")}</dd></dl></details>
    <div class="item-actions"><a class="btn primary sm-btn1" href="#/ask?q=${encodeURIComponent("Style my " + it.name)}">Style This Item</a><button class="btn" id="fav2" type="button" aria-pressed="${!!it.favorite}">${it.favorite ? "♥ Favourited" : "♡ Favourite"}</button><button class="btn" id="edit2" type="button">Edit Details</button></div>
    <dl class="facts">${fact("Brand", it.brand)}${fact("Colour", it.primary_color)}${fact("Fabric", it.material)}${fact("Style", it.style && cap(it.style))}${fact("Formality", FORMAL[it.formality || 0])}${fact("Occasions", (it.occasions || []).map(cap).join(", "))}${fact("Price", it.price != null ? String(it.price) : "")}${fact("Cost per wear", cpw)}${fact("Added", it.created_at && String(it.created_at).slice(0, 10))}${fact("Worn", `${it.wear_count} time${it.wear_count === 1 ? "" : "s"}${it.last_worn ? ", last on " + it.last_worn : ""}`)}</dl>
    ${st.care ? `<p class="muted"><b>Care.</b> ${esc(st.care)}</p>` : ""}</div></div>
  <section class="advice" aria-labelledby="hts"><h2 id="hts">How to style this</h2><p class="story">${esc(st.intro)}</p>
    ${st.ways.length ? `<div class="ways">${st.ways.map(o => `<div class="way"><div class="minigrid">${o.items.slice(0, 4).map(x => `<div class="ph">${img(x)}</div>`).join("")}</div><b>${esc(o.style.title)}</b><small class="muted">${o.items.map(x => esc(x.name)).join(", ")}</small></div>`).join("")}</div>` : ""}
    ${st.tips.length ? `<h3 style="margin-top:1.2rem">General tips</h3><ul>${st.tips.map(t => `<li>${esc(t)}</li>`).join("")}</ul><small class="muted">General guidance for this kind of piece, not drawn from your wardrobe.</small>` : ""}</section>
  <section class="advice" aria-labelledby="yso"><h2 id="yso">Your style opportunities</h2>${st.partners.length ? st.partners.map(p => `<div class="partner"><a class="ph" href="#/item/${p.id}">${img({ image_url: p.image_url, name: p.name, category_label: cap(p.slot) })}</a><div><b><a href="#/item/${p.id}">${esc(p.name)}</a></b><p class="muted">${esc(p.reason)}</p></div></div>`).join("") : '<p class="muted">No other available pieces pair with this yet. Add more to your wardrobe to see opportunities.</p>'}</section>
  <details class="more" id="edit"><summary>Edit details</summary>${itemForm(it)}</details>`;
  bindForm(it, () => route());
  const flip = guard(async () => { await api(`/items/${id}`, { method: "PATCH", body: { favorite: !it.favorite } }); route(); });
  $("#fav").onclick = flip; $("#fav2").onclick = flip;
  $("#edit2").onclick = () => { const d = $("#edit"); d.open = true; d.scrollIntoView({ behavior: "smooth", block: "start" }); d.querySelector("input,select,textarea")?.focus({ preventScroll: true }); };
  $("#imore").onclick = () => sheet(`<h2>${esc(it.name)}</h2><div class="stack"><button class="btn" id="m-edit">Edit details</button><a class="btn" href="#/wardrobe?category=${esc(it.category)}">More from this category</a></div>`).querySelector("#m-edit").onclick = () => { closeSheet(); $("#edit2").click(); };
}

/* ---------- pull to refresh on Today (touch only; keyboard users have the Shuffle button) ---------- */
(function () {
  let y0 = null;
  addEventListener("touchstart", e => { y0 = document.body.dataset.page === "today" && scrollY === 0 && e.touches.length === 1 ? e.touches[0].clientY : null; }, { passive: true });
  addEventListener("touchend", e => { if (y0 != null && e.changedTouches[0].clientY - y0 > 110 && !$("dialog[open]")) { toast("Finding a fresh look…"); guard(generate)(); } y0 = null; }, { passive: true });
})();

Object.assign(pages, { ask: pageAsk, faceoff: pageFaceoff, refresh: pageRefresh, memory: pageMemory, discover: pageDiscover, look: pageLook, collections: pageCollections, collection: pageCollection, profile: pageProfile, learn: pageLearn, item: pageItem });

/* ---------- ask the stylist (rule-based) ---------- */
async function pageAsk(_, q) {
  document.body.dataset.page = "ask";
  const text = (q.q || "").trim();
  main.innerHTML = `<p><a href="#/">← Today</a></p><div class="mag-hero"><h1>Ask for a <em>look</em></h1><p>Say the occasion, a direction (more casual, more elegant) or one of your own items. This stylist is rule-based, not a language model: it reads those cues and builds the outfit from clothes you own.</p></div>
  <form class="row" id="askf" style="flex-wrap:nowrap"><label class="sr" style="flex:1"><span class="cap">Your request</span><input id="askq" maxlength="300" value="${esc(text)}" placeholder="Style my white shirt for work" style="width:100%"></label><button class="btn primary" type="submit">Style it</button></form>
  <div class="hchips" style="margin:.7rem 0">${["Create an elegant dinner-date outfit", "Create a weekend outfit using clothes I already own", "Suggest a more casual version"].map(x => `<a class="chip" href="#/ask?q=${encodeURIComponent(x)}">${esc(x)}</a>`).join("")}</div><div id="askres"></div>`;
  $("#askf").onsubmit = e => { e.preventDefault(); location.hash = `#/ask?q=${encodeURIComponent($("#askq").value.trim())}`; };
  if (!text) return;
  const r = await api("/stylist", { method: "POST", body: { text } });
  GEN.list = r.outfits; GEN.msg = r.message; GEN.diag = null; GEN.weather = null; GEN.place = "your request";
  $("#askres").innerHTML = `<p class="muted" role="status"><b>Understood:</b> ${r.understood.length ? esc(r.understood.join(", ")) : "nothing specific"}. ${(r.not_understood || []).map(esc).join(" ")}</p><div id="gen"></div>`;
  renderGen();
}

/* ---------- Face-Off ---------- */
async function pageFaceoff() {
  document.body.dataset.page = "faceoff";
  const draw = async () => {
    const r = await api("/faceoff/pair?seed=" + Math.floor(Math.random() * 1e9));
    if (!r.ok) { $("#fo").innerHTML = `<div class="empty"><h3>Not enough variety yet</h3><p>${esc(r.message)}</p><a class="btn" href="#/add">Add an item</a></div>`; return; }
    const side = (k, o) => `<section class="way" aria-label="Look ${k.toUpperCase()}"><span class="cap">Look ${k.toUpperCase()}</span><div class="minigrid">${o.items.slice(0, 4).map(x => `<a class="ph" href="#/item/${x.id}">${img(x)}</a>`).join("")}</div><b>${esc(o.style.title)}</b><small class="muted">${o.items.map(x => esc(x.name)).join(", ")}</small><button class="btn primary" data-pick="${k}">I prefer ${k.toUpperCase()}</button></section>`;
    $("#fo").innerHTML = `<div class="ways vs-wrap">${side("a", r.a)}<span class="vs" aria-hidden="true">VS</span>${side("b", r.b)}</div><p class="story" style="margin-top:1rem"><b>${r.ai_pick === "tie" ? "Too close to call." : "AI suggests: Look " + r.ai_pick.toUpperCase() + "."}</b> ${esc(r.reason)}</p><small class="muted">A recommendation from the scoring engine. Your choice is what is saved.</small><div class="row"><button class="btn ghost" data-pick="skip">Skip</button></div>`;
    $("#fo").onclick = guard(async e => { const b = e.target.closest("[data-pick]"); if (!b) return;
      await api("/faceoffs", { method: "POST", body: { a: r.a.item_ids, b: r.b.item_ids, ai_pick: r.ai_pick, choice: b.dataset.pick } });
      toast(b.dataset.pick === "skip" ? "Skipped" : "Saved. OFTLY will favour that look."); await draw(); });
  };
  main.innerHTML = `<p><a href="#/profile">← Profile</a></p><div class="mag-hero"><h1>Which look do you <em>prefer</em>?</h1><p>Two different outfits from your own wardrobe. Your pick teaches Style Me what you like.</p></div><div id="fo"><div class="sk" style="min-height:260px"></div></div><section class="mod"><h2>Your past picks</h2><div id="folist"></div></section>`;
  await draw();
  const past = await api("/faceoffs");
  $("#folist").innerHTML = past.length ? `<ul class="menu">${past.map(p => `<li><span style="display:block;padding:.8rem 1.1rem">${p.choice === "skip" ? "Skipped" : "You chose Look " + p.choice.toUpperCase()}, OFTLY suggested ${p.ai_pick === "tie" ? "neither" : "Look " + p.ai_pick.toUpperCase()} <small class="muted">${esc(String(p.created_at).slice(0, 10))}</small></span></li>`).join("")}</ul>` : '<p class="muted">No picks yet.</p>';
}

/* ---------- Closet Refresh: real data only ---------- */
async function pageRefresh() {
  document.body.dataset.page = "refresh";
  const [ins, ed, items] = await Promise.all([api("/insights"), api("/editorial"), api("/items?sort=least_worn&page_size=60")]);
  const old = i => i.status === "available" && (!i.last_worn || (Date.now() - new Date(i.last_worn)) / 864e5 > 90);
  const resting = items.items.filter(old).slice(0, 8), n90 = ins.dormant_90d ?? resting.length;
  const once = items.items.find(i => i.status === "available" && i.wear_count === 1);
  main.innerHTML = `<p><a href="#/profile">← Profile</a></p><div class="mag-hero"><h1>Your wardrobe has more potential. <em>Let’s unlock it.</em></h1><p>Based on your actual wear history and pieces. Nothing here is estimated.</p></div>
  <section class="mod" aria-labelledby="r1"><h2 id="r1">Underused items</h2>${resting.length ? `<p class="muted"><b>${n90} item${n90 === 1 ? "" : "s"}</b> not worn in the last 90 days (${ins.never_worn} never worn).</p><div class="rail">${resting.map(i => `<a class="card" href="#/item/${i.id}"><div class="ph">${img(i)}</div><div class="meta"><b>${esc(i.name)}</b><span>${i.last_worn ? "Last worn " + esc(i.last_worn) : "Never worn"}</span></div></a>`).join("")}</div>` : '<p class="muted">Everything has had a recent outing.</p>'}</section>
  <section class="mod" aria-labelledby="r2"><h2 id="r2">Style Differently</h2>${once ? `<p class="muted">You’ve only worn your ${esc(once.name)} once. <a href="#/ask?q=${encodeURIComponent("Style my " + once.name)}">See new looks with it</a>.</p>` : ""}${ed.one_piece_ways ? `<p class="muted">Your ${esc(ed.one_piece_ways.item.name)} works in ${ed.one_piece_ways.ways.length} different outfits.</p><div class="ways">${ed.one_piece_ways.ways.map(w => `<div class="way"><div class="minigrid">${w.items.slice(0, 4).map(x => `<div class="ph">${img(x)}</div>`).join("")}</div><b>${esc(w.style.title)}</b></div>`).join("")}</div>` : '<p class="muted">Add a few more pieces and OFTLY will show new ways to wear your favourites.</p>'}</section>
  <section class="mod" aria-labelledby="r3"><h2 id="r3">Missing Pieces</h2>${ins.unlock ? `<p class="unlock"><b>1 ${esc(ins.unlock.label.replace(/^an? /, ""))} could add ${ins.unlock.gain} new outfit combination${ins.unlock.gain === 1 ? "" : "s"}.</b><br><small class="muted">Counted from ${esc(ins.unlock.basis)}. It counts combinations, not how good each one is.</small></p><div class="row"><a class="btn primary" href="#/complete?slot=${ins.unlock.slot}">Complete the look</a></div>` : ""}${(ins.gaps || []).length ? `<ul class="gaps">${ins.gaps.map(g => `<li data-sev="${esc(g.severity)}">${esc(g.message)}</li>`).join("")}</ul>` : '<p class="muted">No gaps found in your core pieces.</p>'}<p class="muted">OFTLY does not list products or prices it cannot verify. When you find something you like, paste its product link on the Add page and OFTLY will read the details.</p><div class="row"><a class="btn" href="#/add">Add from a product link</a></div>
  ${(ins.duplicates || []).length ? `<h3 style="margin-top:1.2rem">Possible duplicates</h3><ul class="gaps">${ins.duplicates.map(d => `<li>${d.item_ids.map((id, k) => `<a href="#/item/${id}">${esc(d.names[k])}</a>`).join(" and ")} <small class="muted">· ${esc(d.reason)}</small></li>`).join("")}</ul>` : ""}</section>`;
}

/* ---------- Style memory ---------- */
async function pageMemory() {
  document.body.dataset.page = "memory";
  const m = await api("/style-memory"), pf = m.preferences || {};
  const list = a => a.length ? `<ul>${a.map(x => `<li><a href="#/item/${x.id}">${esc(x.name)}</a></li>`).join("")}</ul>` : '<p class="muted">Nothing yet.</p>';
  const n = m.signals || {};
  main.innerHTML = `<p><a href="#/profile">← Profile</a></p><div class="mag-hero"><h1>What OFTLY has <em>learned</em></h1><p>Built only from your own saves, likes, wears and “not for me” choices on this account. Fades over time. You can clear it.</p></div>
  <section class="mod"><h2>Pieces you keep choosing</h2>${list(m.liked)}</section><section class="mod"><h2>Pieces you tend to skip</h2>${list(m.avoided)}</section>
  <section class="mod" aria-labelledby="cph"><h2 id="cph">Colours you pair</h2>
    <p class="muted">Learned only from what you wear, like and skip. A pairing needs at least ${m.colour_min_observations} observations before it changes any suggestion, and it never overrides your stated preferences.</p>
    <label class="lg-partial"><input type="checkbox" id="cplearn" ${m.colour_learning ? "checked" : ""}> Let OFTLY learn my colour pairings</label>
    ${(m.colour_pairs || []).length ? `<ul class="cp-list">${m.colour_pairs.slice(0, 12).map(p => `<li class="cp-row"><span><b>${esc(p.a)}</b> with <b>${esc(p.b)}</b>: ${esc(p.lean)}<small>, ${p.observations} observation${p.observations === 1 ? "" : "s"}${p.enough_evidence ? "" : " (not enough yet to change suggestions)"}${p.forgotten ? ", forgotten" : ""}</small></span>
      <button class="btn sm cpforget" type="button" data-pair="${esc(p.pair)}" aria-pressed="${p.forgotten}">${p.forgotten ? "Use again" : "Forget this pairing"}</button></li>`).join("")}</ul>` : '<p class="muted">Nothing yet. Wear or like a few outfits and your pairings will appear here.</p>'}</section>
  <section class="mod"><h2>Signals recorded</h2><p>${["like", "save", "wear", "reject"].map(k => `${n[k] || 0} ${k}${(n[k] || 0) === 1 ? "" : "s"}`).join(", ")}</p></section>
  <section class="mod"><h2>Your stated preferences</h2><p class="muted">${[pf.preferred_styles && pf.preferred_styles.length ? "Styles: " + pf.preferred_styles.join(", ") : "", pf.favorite_colors && pf.favorite_colors.length ? "Favourite colours: " + pf.favorite_colors.join(", ") : "", pf.disliked_colors && pf.disliked_colors.length ? "Avoiding: " + pf.disliked_colors.join(", ") : "", pf.fit ? "Fit: " + pf.fit : ""].filter(Boolean).map(esc).join(", ") || "None set yet."}</p><a class="btn" href="#/settings">Edit preferences</a></section>
  <div class="row"><button class="btn danger" id="forget">Clear what OFTLY has learned</button></div>`;
  $("#cplearn").onchange = guard(async e => { await api("/preferences", { method: "PUT", body: { learn_colour_pairs: e.target.checked } }); GEN = { list: [], seen: [], occ: "", dest: "", day: 0, msg: "", weather: null }; toast(e.target.checked ? "Learning on" : "Learning off"); route(); });
  main.querySelectorAll(".cpforget").forEach(b => b.onclick = guard(async () => {
    const ign = new Set(pf.ignored_colour_pairs || []), k = b.dataset.pair; ign.has(k) ? ign.delete(k) : ign.add(k);
    await api("/preferences", { method: "PUT", body: { ignored_colour_pairs: [...ign] } }); GEN = { list: [], seen: [], occ: "", dest: "", day: 0, msg: "", weather: null }; route(); }));
  $("#forget").onclick = guard(async () => { if (!confirm("Clear learned likes and skips? Your items, outfits and preferences stay.")) return; await api("/style-memory", { method: "DELETE" }); GEN = { list: [], seen: [], occ: "", dest: "", day: 0, msg: "", weather: null }; toast("Cleared"); route(); });
}
