/* OFTLY 5.0 digital wardrobe: Clothes Stand (#/stand), Shoe Rack (#/rack), Accessories (#/accessories), the hanger view (#/hanger/ID) and the
   Home shelf on Today. Loaded after app.js and v2.js (uses their api, esc, img, sheet, itemForm, bindForm, guard, toast helpers).
   Which section an item belongs to is decided by the server from its category (item.section), never guessed here, so shoes cannot appear on the stand.
   Every piece of user or server text goes through esc(). */
(function () {
  const ROUTES = { clothes: "#/stand", shoes: "#/rack", accessories: "#/accessories" };
  const TITLES = { clothes: "Clothes stand", shoes: "Shoe rack", accessories: "Accessories" };
  /* [group id, label, category ids]. A category the person created themselves lands in the last group of its section, so nothing is ever hidden. */
  const GROUPS = {
    clothes: [["shirts", "Shirts", ["shirts"]], ["tshirts", "T-shirts", ["tshirts"]], ["tops", "Tops & blouses", ["tops_blouses"]], ["jackets", "Jackets", ["jackets"]], ["coats", "Coats", ["coats"]],
      ["dresses", "Dresses", ["dresses"]], ["trousers", "Trousers & jeans", ["pants", "jeans_shorts"]], ["skirts", "Skirts", ["skirts"]], ["traditional", "Traditional clothing", ["traditional"]], ["otherc", "Other clothing", ["other_clothing"]]],
    shoes: [["sneakers", "Sneakers", ["sneakers"]], ["formal", "Formal shoes", ["formal_shoes"]], ["boots", "Boots", ["boots"]], ["sandals", "Sandals", ["sandals"]], ["heels", "Heels", ["heels"]], ["flats", "Flats", ["flats"]], ["others", "Other footwear", ["other_shoes", "shoes"]]],
    accessories: [["bags", "Bags", ["bags"]], ["belts", "Belts", ["belts"]], ["watches", "Watches", ["watches"]], ["sunglasses", "Sunglasses", ["sunglasses"]], ["jewellery", "Jewellery", ["jewelry"]], ["othera", "Other accessories", ["accessories"]]],
  };
  const EMPTY = {
    clothes: ["Your clothes stand is empty", "Add a shirt, trousers or a jacket and it hangs here straight away."],
    shoes: ["Your shoe rack is empty", "Add a pair of shoes and it goes on the rack, separate from your clothes."],
    accessories: ["No accessories yet", "Bags, belts, watches, sunglasses and jewellery are kept here, apart from your clothes."],
  };
  const HANGER = '<svg class="hk" viewBox="0 0 64 30" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false"><path d="M32 2.5a4 4 0 0 1 4 4c0 2.6-4 3.2-4 6.2"/><path d="M32 12.7 4 26.5h56z"/></svg>';
  const E = s => esc(s);
  /* price per wear: only when a price is recorded and the garment has been worn at least once; the currency is not stored, so no symbol is shown */
  const perWear = it => (it.price > 0 && it.wear_count > 0) ? (it.price / it.wear_count).toFixed(2) : "";
  window.OFTLYW = { perWear };
  const styleable = it => it.status === "available" && ["top", "outer", "bottom", "dress", "shoes", "bag", "accessory"].includes(it.slot);
  const groupFor = (sec, item) => { const g = GROUPS[sec]; return (g.find(x => x[2].includes(item.category)) || g[g.length - 1])[0]; };

  async function allItems(params) {
    const out = []; let page = 1, pages = 1;
    do { const r = await api("/items?" + new URLSearchParams({ ...params, page, page_size: 100 })); out.push(...r.items); pages = r.pages; page++; } while (page <= pages && page <= 20);
    return out;
  }

  const photo = (it, cls = "") => it.image_url ? `<img class="${cls}" loading="lazy" decoding="async" src="${E(it.image_url)}" alt="${E(it.name)}">` : `<div class="noimg ${cls}" role="img" aria-label="${E(it.name)}, no photo">${window.OFTLY_CATS ? OFTLY_CATS.icon(it.category) : ""}</div>`;
  const meta = it => `<span class="hn">${E(it.name)}</span><span class="hm">${E([it.primary_color, it.category_label].filter(Boolean).join(", "))}${it.status && it.status !== "available" ? `, ${E(it.status)}` : ""}</span>`;
  const hanger = it => `<li><a class="hanger" href="#/hanger/${it.id}" aria-label="${E(it.name)}, ${E(it.category_label || "")}${it.primary_color ? ", " + E(it.primary_color) : ""}${it.favorite ? ", favourite" : ""}">${HANGER}<span class="garment">${photo(it)}${it.favorite ? '<span class="fav" aria-hidden="true">♥</span>' : ""}</span>${meta(it)}</a></li>`;
  const shoe = it => `<li><a class="shoe" href="#/hanger/${it.id}" aria-label="${E(it.name)}, ${E(it.category_label || "")}${it.primary_color ? ", " + E(it.primary_color) : ""}"><span class="garment">${photo(it)}</span>${meta(it)}</a></li>`;
  const accessory = shoe;

  function tabs(cur) {
    return `<div class="wtabs" role="navigation" aria-label="Wardrobe sections">${Object.keys(ROUTES).map(k => `<a href="${ROUTES[k]}" ${k === cur ? 'aria-current="page"' : ""}>${TITLES[k]}</a>`).join("")}<a href="#/wardrobe">List view</a></div>`;
  }

  async function pageSection(sec, _, q) {
    document.body.dataset.page = "wardrobe";
    const f = { q: "", color: "", sort: "recent", status: "", ...q };
    const fac = await api("/facets");
    main.innerHTML = `<header class="row between whead"><h1>${TITLES[sec]}</h1><a class="btn primary" href="#/add">Add an item</a></header>${tabs(sec)}${sec === "clothes" && window.OFTLY3D && OFTLY3D.supported() ? `<div class="row"><button class="btn ghost wview" id="wview" type="button" aria-pressed="false">3D rail</button></div>` : ""}
    <p id="wadded" class="added" role="status" aria-live="polite" hidden></p>
    <div class="jump" id="wjump" role="navigation" aria-label="Jump to a group" hidden></div>
    <form class="wfilters" id="wf" role="search" aria-label="Filter and sort"><label class="sr" for="wq">Search</label><input id="wq" type="search" name="q" maxlength="80" placeholder="Search by name or brand" value="${E(f.q)}">
      <label>Colour<select name="color"><option value="">Any</option>${(fac.colors || []).map(c => `<option value="${E(c)}" ${f.color === c ? "selected" : ""}>${E(c)}</option>`).join("")}</select></label>
      <label>Status<select name="status"><option value="">Any</option>${["available", "laundry", "retired"].map(s => `<option value="${s}" ${f.status === s ? "selected" : ""}>${cap(s)}</option>`).join("")}</select></label>
      <label>Sort<select name="sort">${[["recent", "Recently added"], ["name", "Name"], ["most_worn", "Most worn"], ["least_worn", "Least worn"]].map(([v, l]) => `<option value="${v}" ${f.sort === v ? "selected" : ""}>${l}</option>`).join("")}</select></label>
      <button class="btn ghost" type="button" id="wclear" hidden>Clear filters</button></form>
    <div id="wbody" aria-live="polite"><div class="skeleton" role="status" aria-label="Loading"></div></div>`;
    let rail = null;
    const draw = async () => {
      if (rail) { rail.destroy(); rail = null; }
      const params = { section: sec, sort: f.sort }; ["q", "color", "status"].forEach(k => f[k] && (params[k] = f[k]));
      const items = await allItems(params);
      const filtered = !!(f.q || f.color || f.status); $("#wclear").hidden = !filtered && f.sort === "recent";
      if (!items.length) {
        const [t, p] = filtered ? ["Nothing matches", "Try a different colour or clear the filters."] : EMPTY[sec];
        $("#wbody").innerHTML = `<div class="empty"><h2>${t}</h2><p>${p}</p>${filtered ? '<button class="btn" id="wc2" type="button">Clear filters</button>' : '<a class="btn primary" href="#/add">Add your first item</a>'}</div>`;
        $("#wjump").hidden = true; const c2 = $("#wc2"); if (c2) c2.onclick = () => $("#wclear").click(); return;
      }
      if (f.view === "3d" && sec === "clothes" && window.OFTLY3D && OFTLY3D.supported()) {
        $("#wjump").hidden = true;
        const start = q.added ? Math.max(0, items.findIndex(i => i.id === +q.added)) : 0;
        rail = OFTLY3D.mount($("#wbody"), items, { start, addedId: q.added ? +q.added : 0 }); return;
      }
      const by = {}; items.forEach(i => (by[groupFor(sec, i)] ||= []).push(i));
      const groups = GROUPS[sec].filter(g => by[g[0]]);
      $("#wjump").hidden = groups.length < 2;
      $("#wjump").innerHTML = groups.map(g => `<a class="chip" href="#" data-g="${g[0]}">${E(g[1])} <span class="muted">${by[g[0]].length}</span></a>`).join("");
      const row = sec === "clothes" ? hanger : sec === "shoes" ? shoe : accessory;
      $("#wbody").innerHTML = groups.map(g => `<section class="wsec ${sec}" id="g-${g[0]}" aria-labelledby="h-${g[0]}"><h2 id="h-${g[0]}">${E(g[1])} <small>${by[g[0]].length}</small></h2>
        <div class="${sec === "clothes" ? "hrail" : sec === "shoes" ? "hshelf" : "htray"}" tabindex="0" role="region" aria-label="${E(g[1])}"><ul class="items">${by[g[0]].map(row).join("")}</ul></div></section>`).join("");
      $("#wjump").onclick = e => { const a = e.target.closest("[data-g]"); if (!a) return; e.preventDefault(); const t = $("#g-" + a.dataset.g); t.scrollIntoView({ behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth", block: "start" }); t.querySelector("h2").tabIndex = -1; t.querySelector("h2").focus({ preventScroll: true }); };
    };
    if (q.added) {                                   /* a genuine confirmation: only shown when the server returns that garment in this section */
      try { const it = await api(`/items/${+q.added}`); const where = it.section === sec ? `Added “${it.name}” to your ${TITLES[sec].toLowerCase()}.` : `Added “${it.name}”. It is on your ${TITLES[it.section]?.toLowerCase()}.`; const p = $("#wadded"); p.textContent = where; p.hidden = false; } catch (e) { /* not found: say nothing */ }
    }
    let t; $("#wf").oninput = e => { const d = e.target; f[d.name] = d.value; clearTimeout(t); t = setTimeout(guard(draw), d.name === "q" ? 250 : 0); };
    $("#wf").onsubmit = e => e.preventDefault();
    $("#wclear").onclick = () => { f.q = f.color = f.status = ""; f.sort = "recent"; $("#wf").reset(); $("#wq").value = ""; [...$("#wf").elements].forEach(x => { if (x.name === "sort") x.value = "recent"; else if (x.name) x.value = ""; }); guard(draw)(); };
    const vb = $("#wview");
    if (vb) {
      try { if (localStorage.getItem("oftly.view") === "3d" || q.view === "3d") f.view = "3d"; } catch (e) { if (q.view === "3d") f.view = "3d"; }
      const sync = () => { vb.setAttribute("aria-pressed", f.view === "3d" ? "true" : "false"); vb.textContent = f.view === "3d" ? "Grouped list" : "3D rail"; };
      sync(); vb.onclick = () => { f.view = f.view === "3d" ? "" : "3d"; try { localStorage.setItem("oftly.view", f.view); } catch (e) { /* not kept */ } sync(); guard(draw)(); };
    }
    await draw();
  }

  async function pageHanger(id) {
    document.body.dataset.page = "item";
    const [it, use] = await Promise.all([api(`/items/${id}`), api(`/items/${id}/usage`)]);
    const back = ROUTES[it.section] || "#/wardrobe", fact = (k, v) => v ? `<dt>${k}</dt><dd>${E(v)}</dd>` : "";
    const added = it.created_at ? new Date(it.created_at.replace(" ", "T") + "Z").toLocaleDateString(undefined, { day: "numeric", month: "long", year: "numeric" }) : "";
    const sw = it.primary_color ? `<span class="swatch" style="background:${FX.hex(it.primary_color)}" aria-hidden="true"></span>` : "";
    main.innerHTML = `<p><a class="back" href="${back}">Back to ${TITLES[it.section] ? TITLES[it.section].toLowerCase() : "wardrobe"}</a></p>
    <article class="hv"><div class="hv-photo">${HANGER}<div class="garment big">${photo(it)}</div></div>
      <div class="hv-info"><p class="cap">${E(it.category_label || "")}</p><h1>${E(it.name)}</h1>
        <p class="hv-color">${sw}${E(it.primary_color || "Colour not set")}</p>
        <dl class="facts">${fact("Section", TITLES[it.section])}${fact("Cost per wear", it.price > 0 && it.wear_count > 0 ? (it.price / it.wear_count).toFixed(2) + " (" + it.price + " over " + it.wear_count + (it.wear_count === 1 ? " wear" : " wears") + ")" : "")}${fact("Brand", it.brand)}${fact("Pattern", it.pattern && it.pattern !== "solid" ? cap(it.pattern) : it.pattern ? "Solid" : "")}${fact("Fabric", it.material)}${fact("Style", it.style && cap(it.style))}${fact("Formality", FORMAL[it.formality || 0])}${fact("Occasions", (it.occasions || []).map(cap).join(", "))}${fact("Seasons", (it.seasons || []).map(cap).join(", "))}${fact("Status", cap(it.status))}${fact("Price", it.price != null ? String(it.price) : "")}${fact("Price per wear", perWear(it))}${fact("Date added", added)}</dl>
        ${it.notes ? `<p class="muted">${E(it.notes)}</p>` : ""}
        <div class="row hv-actions"><button class="btn primary" id="hedit" type="button">Edit</button>${styleable(it) ? `<button class="btn" id="hstyle" type="button">Style around this</button>` : `<span class="muted hv-note">Style Me does not combine this kind of piece yet.</span>`}<button class="btn" id="hfav" type="button" aria-pressed="${!!it.favorite}">${it.favorite ? "Favourited" : "Favourite"}</button>${it.section === "clothes" || it.section === "accessories" || it.section === "shoes" ? `<a class="btn" href="#/ask?q=${encodeURIComponent("Style my " + it.name)}">Style this</a>` : ""}<button class="btn danger" id="hdel" type="button">Delete</button></div></div></article>
    <section class="hv-sec" aria-labelledby="hw"><h2 id="hw">Wear history</h2>${use.wears.length ? `<p class="muted">Worn ${it.wear_count} ${it.wear_count === 1 ? "time" : "times"}${it.last_worn ? ", most recently " + E(it.last_worn) : ""}.</p><ul class="plain">${use.wears.slice(0, 12).map(w => `<li><a href="#/diary?m=${E(w.date.slice(0, 7))}">${E(new Date(w.date + "T12:00:00").toLocaleDateString(undefined, { weekday: "short", day: "numeric", month: "long", year: "numeric" }))}</a></li>`).join("")}</ul>` : '<p class="muted">Not worn yet. Record it from an outfit in your diary.</p>'}</section>
    <section class="hv-sec" aria-labelledby="ho"><h2 id="ho">In your saved outfits</h2>${use.outfits.length ? `<ul class="plain">${use.outfits.map(o => `<li><a href="#/outfit/${o.id}">${E(o.name)}</a>${o.favorite ? " (favourite)" : ""}</li>`).join("")}</ul>` : '<p class="muted">Not in a saved outfit yet.</p>'}</section>`;
    $("#hfav").onclick = guard(async () => { await api(`/items/${id}`, { method: "PATCH", body: { favorite: !it.favorite } }); toast(it.favorite ? "Removed from favourites" : "Marked as a favourite"); route(); });
    if ($("#hstyle")) $("#hstyle").onclick = () => { GEN.anchor = it.id; GEN.anchorName = it.name; GEN.seen = []; GEN.list = []; location.hash = "#/"; };
    $("#hedit").onclick = () => { sheet(`<h2>Edit ${E(it.name)}</h2>${itemForm(it)}`); bindForm(it, () => { closeSheet(); route(); }); };
    $("#hdel").onclick = () => {
      const gone = use.outfits.filter(o => o.pieces <= 2);          /* the server removes outfits left with fewer than two pieces (and their diary entries); say so before it happens */
      const d = sheet(`<h2>Delete “${E(it.name)}”?</h2><p class="muted">It is removed from your wardrobe and from every saved outfit that uses it. ${gone.length ? `${gone.length === 1 ? "One saved outfit" : gone.length + " saved outfits"} would be left with fewer than two pieces, so ${gone.length === 1 ? "it is" : "they are"} deleted too, along with ${gone.length === 1 ? "its" : "their"} diary entries (${E(gone.map(o => o.name).join(", "))}). ` : ""}This can’t be undone.</p><div class="row"><button class="btn danger" id="hyes" type="button">Delete</button><button class="btn ghost" id="hno" type="button">Keep it</button></div>`);
      d.querySelector("#hno").onclick = closeSheet;
      d.querySelector("#hyes").onclick = guard(async () => { await api(`/items/${id}`, { method: "DELETE" }); closeSheet(); toast("Deleted"); location.hash = back; });
    };
  }

  /* The Home shelf: real counts and photos only, nothing invented. It sits under the greeting on Today. */
  async function homeShelf() {
    const hero = main.querySelector(".mag-hero"); if (!hero) return;
    const month = n => { const d = new Date(); d.setDate(1); d.setMonth(d.getMonth() + n); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}`; };   // local calendar month, not UTC
    const soft = (p, d) => api(p).catch(() => d);
    const [c, s, a, d0, d1, outs] = await Promise.all(["clothes", "shoes", "accessories"].map(k => soft(`/items?section=${k}&page_size=3&sort=recent`, { items: [], total: 0 })).concat([soft(`/diary?month=${month(0)}`, { days: [], today: "" }), soft(`/diary?month=${month(1)}`, { days: [], today: "" }), soft("/outfits", [])]));
    const today = d0.today || (() => { const n = new Date(); return `${n.getFullYear()}-${String(n.getMonth() + 1).padStart(2, "0")}-${String(n.getDate()).padStart(2, "0")}`; })(), entries = [...d0.days, ...d1.days].flatMap(day => day.entries.map(e => ({ ...e, date: day.date })));
    const worn = entries.filter(e => e.worn && e.date <= today).sort((x, y) => y.date.localeCompare(x.date)).slice(0, 4);
    const planned = entries.filter(e => !e.worn && e.date >= today).sort((x, y) => x.date.localeCompare(y.date)).slice(0, 4);
    const favs = (outs || []).filter(o => o.favorite).slice(0, 4);
    const tile = (k, r) => `<a class="shelf-tile" href="${ROUTES[k]}"><span class="thumbs" aria-hidden="true">${r.items.map(i => `<span class="th">${photo(i)}</span>`).join("") || '<span class="th none"></span>'}</span><span class="st-t">${TITLES[k]}</span><span class="st-n">${r.total} ${r.total === 1 ? "item" : "items"}</span></a>`;
    const when = x => new Date(x + "T12:00:00").toLocaleDateString(undefined, { weekday: "short", day: "numeric", month: "short" });
    const list = (title, rows, fn, none) => `<div class="hs-col"><h3>${title}</h3>${rows.length ? `<ul class="plain">${rows.map(fn).join("")}</ul>` : `<p class="muted">${none}</p>`}</div>`;
    const html = `<section class="home-shelf" aria-labelledby="hs-h"><div class="sect-head"><h2 id="hs-h">Your wardrobe</h2><a class="btn primary sm" href="#/add">Add an item</a></div>
      <div class="shelf-tiles">${tile("clothes", c)}${tile("shoes", s)}${tile("accessories", a)}</div>
      <div class="hs-cols">${list("Recently worn", worn, e => `<li><a href="#/diary?m=${E(e.date.slice(0, 7))}">${E(e.name)}</a> <span class="muted">${E(when(e.date))}</span></li>`, "Nothing recorded yet.")}
        ${list("Planned", planned, e => `<li><a href="#/diary?m=${E(e.date.slice(0, 7))}">${E(e.name)}</a> <span class="muted">${E(when(e.date))}</span></li>`, "No outfits planned.")}
        ${list("Favourite outfits", favs, o => `<li><a href="#/outfit/${o.id}">${E(o.name || "Outfit " + o.id)}</a></li>`, "No favourites yet.")}</div>
      <div class="row hs-links"><a class="btn" href="#/diary">Outfit diary</a><a class="btn" href="#/memory">Style memory</a><a class="btn" href="#/stand">Open wardrobe</a></div></section>`;
    if (main.contains(hero)) { main.querySelector(".home-shelf")?.remove(); hero.insertAdjacentHTML("afterend", html); }
  }

  if (typeof pages !== "undefined") {
    pages.stand = (a, q) => pageSection("clothes", a, q || {});
    pages.rack = (a, q) => pageSection("shoes", a, q || {});
    pages.accessories = (a, q) => pageSection("accessories", a, q || {});
    pages.hanger = pageHanger;
    const baseToday = pages.today;
    pages.today = async (...a) => { await baseToday(...a); if (location.hash === "" || location.hash === "#/" || location.hash === "#") { try { await homeShelf(); } catch (e) { console.warn("OFTLY: home shelf failed", e.message); } } };
  }
  window.OFTLY_WARDROBE = { ROUTES, GROUPS, groupFor };
})();
