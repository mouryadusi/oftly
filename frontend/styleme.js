/* Style Me home block (occasion search + six occasion cards) and the Looks result screen (#/looks?occasion=date).
   Everything shown comes from /api/looks, i.e. the person's own garments. Nothing is invented: pieces that are not owned are labelled "suggested". */
(function () {
  const OCC = [["date", "Date Night", "M8.5 3h7l-.6 6.5a2.9 2.9 0 0 1-5.8 0zM12 12.4V20M8 20h8"], ["work", "Work", "M4 8.5h16V19H4zM9 8.5V6h6v2.5M4 13.2h16"],
    ["brunch", "Brunch", "M5 9h11v5a4 4 0 0 1-4 4H9a4 4 0 0 1-4-4zM16 10h1.6a2 2 0 0 1 0 4H16M8 4v2.2M12 4v2.2"], ["wedding", "Wedding", "M8.5 21a4.5 4.5 0 1 1 0-9 4.5 4.5 0 0 1 0 9zM15.5 18a4.5 4.5 0 1 1 0-9M12 3l1.5 2L12 7 10.5 5z"],
    ["travel", "Travel", "M3 12.5l18-8-6.5 15.5-3-6.5z M12 13.5l3-4"], ["party", "Party", "M12 3l1.9 5.6L19.5 10l-5.6 1.9L12 17.5l-1.9-5.6L4.5 10l5.6-1.4zM18.5 16l.8 2.2 2.2.8-2.2.8-.8 2.2-.8-2.2-2.2-.8 2.2-.8z"]];
  const KEYS = { date: ["date", "dinner", "romantic", "anniversary"], work: ["work", "office", "meeting", "interview", "business"], brunch: ["brunch", "lunch", "coffee"], wedding: ["wedding", "engagement", "ceremony"],
    travel: ["travel", "trip", "flight", "holiday", "vacation"], party: ["party", "club", "night out", "birthday", "cocktail"], formal: ["formal", "gala", "black tie"], casual: ["casual", "weekend", "errands"], college: ["college", "class", "campus"] };
  const E = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const pad = n => String(n).padStart(2, "0");
  const title = o => (OCC.find(x => x[0] === o) || [0, o ? o.charAt(0).toUpperCase() + o.slice(1) : "Your look"])[1];
  const parse = text => {                                  /* a keyword read, not a language model */
    const t = (text || "").toLowerCase(); let occ = null, dir = 0;
    for (const [k, ws] of Object.entries(KEYS)) if (ws.some(w => t.includes(w))) { occ = k; break; }
    if (/more casual|dress down|relaxed/.test(t)) dir = -1; else if (/more elegant|dressier|dress up|elegant/.test(t)) dir = 1;
    return { occ: occ || t.trim().slice(0, 40), dir, known: !!occ };
  };

  window.styleMeBlock = () => `<section class="sm-ask" aria-labelledby="sm-h"><h2 id="sm-h" class="sm-head">What are you dressing for?</h2><p class="sm-sub">Let’s style something amazing from your closet.</p><a class="btn primary lg-cta" href="#/log">Log Today’s Outfit</a>
    <form class="sm-search" id="occf" role="search"><svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" aria-hidden="true"><circle cx="11" cy="11" r="6.5"/><path d="M16 16l4 4"/></svg>
      <label class="sr" for="occq">Occasion</label><input id="occq" maxlength="60" placeholder="e.g. Date night, Work, Wedding" autocomplete="off"><button class="sm-go" type="submit">Style me</button></form>
    <h3 class="sm-sec">Popular occasions</h3>
    <div class="sm-cards">${OCC.map(([k, label, d]) => `<a class="sm-card c-${k}" href="#/looks?occasion=${k}" aria-label="${E(label)}: see looks"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width=".9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${d}"/></svg><span>${E(label)}</span></a>`).join("")}</div></section>`;

  document.addEventListener("submit", e => {
    if (e.target.id !== "occf") return; e.preventDefault();
    const v = document.getElementById("occq").value.trim(); if (!v) { document.getElementById("occq").focus(); return; }
    const p = parse(v); location.hash = `#/looks?occasion=${encodeURIComponent(p.occ)}${p.dir ? "&direction=" + p.dir : ""}${p.known ? "" : "&custom=1"}`;
  });

  /* ---------- Looks ---------- */
  const LK = { occ: "", dir: 0, avoid: [], list: [], cur: 0, custom: false };
  const slotRank = i => ({ dress: 0, top: 1, bottom: 2, shoes: 3, bag: 4, accessory: 5 }[i.slot] ?? 6);
  const short = i => { const w = String(i.name || "").split(/\s+/); return w.slice(0, 3).join(" "); };
  function flatlay(o, cls = "") {                            /* hero 50-60% of the width, supporting pieces share the rest */
    const own = [...o.items].sort((a, b) => slotRank(a) - slotRank(b)), hero = own[0], rest = own.slice(1);
    const sug = (o.suggested_additions || []).map(a => ({ sug: a }));
    const sup = [...rest, ...sug];
    const tile = (i, hero) => i.sug ? `<div class="fl-t sug" role="img" aria-label="Suggested, not in your closet: ${E(i.sug.label)}"><span>${E(i.sug.label)}</span><small>Suggested, not owned</small></div>`
      : `<a class="fl-t ${hero ? "hero" : ""}" href="#/item/${i.id}" aria-label="${E(i.name)}">${i.image_url ? `<img src="${E(i.image_url)}" alt="" loading="lazy">` : `<div class="noimg" style="--tint:${E(window.FX && FX.hex ? FX.hex(i.primary_color) : "#ddd")}"><span>${E(short(i))}</span></div>`}</a>`;
    return `<div class="flatlay ${cls}" style="--n:${Math.max(1, sup.length)}">${tile(hero, true)}<div class="fl-side">${sup.map(i => tile(i, false)).join("")}</div></div>`;
  }
  const lookHTML = (o, k) => `<article class="lk" data-k="${k}" aria-roledescription="slide" aria-label="Look ${pad(k + 1)} of ${pad(LK.list.length)}">
    <h2 class="lk-name">${E((o.style && o.style.title) || "Look")}</h2>${flatlay(o)}
    ${o.verdict ? `<p class="lk-verdict ${E(o.verdict.key)}" role="note"><b>${E(o.verdict.title)}</b> <span>${E(o.verdict.detail)}</span></p>` : ""}
    <p class="lk-owned ${o.all_owned ? "ok" : "partial"}">${o.all_owned ? "All from your closet <b aria-hidden=\"true\">✓</b>" : "Built from your closet. Dashed pieces are suggestions, not items you own."}</p>
    <ul class="lk-thumbs">${o.items.map(i => `<li><a href="#/item/${i.id}">${i.image_url ? `<img src="${E(i.image_url)}" alt="">` : `<span class="noimg" style="--tint:${E(window.FX && FX.hex ? FX.hex(i.primary_color) : "#ddd")}"></span>`}<span>${E(short(i))}</span></a></li>`).join("")}</ul>
    <details class="lk-why"><summary>Why this works</summary><p>${E((o.style && (o.style.story || o.style.intention)) || o.reason || "")}</p>${((o.style && o.style.why_for_you) || []).length ? `<ul>${o.style.why_for_you.map(t => `<li>${E(t)}</li>`).join("")}</ul>` : ""}</details></article>`;

  async function load() {
    const p = new URLSearchParams({ occasion: LK.occ, count: 6, seed: Math.floor(Math.random() * 1e9) });
    if (LK.dir) p.set("direction", LK.dir); if (LK.avoid.length) p.set("avoid", LK.avoid.join(","));
    const r = await api("/looks?" + p); LK.list = r.looks; LK.msg = r.message; LK.mode = r.mode; LK.ideas = r.inspiration || []; LK.cur = 0; LK.diag = r.diagnosis; return r;
  }
  function cur() { return LK.list[LK.cur]; }
  function paint() {
    const el = document.getElementById("lk-body"); if (!el) return;
    if (!LK.list.length) {
      el.innerHTML = `<div class="empty"><h3>No looks yet</h3><p>${E(LK.msg || "Add a top, a bottom or a dress to start.")}</p><a class="btn primary" href="#/add">Add an item</a></div>` +
        (LK.ideas.length ? `<h3 class="sm-sec">Ideas to start with <small class="muted">(samples, not in your closet)</small></h3><div class="ideas">${LK.ideas.slice(0, 4).map(x => `<article class="idea"><h3>${E(x.title)}</h3><p>${E(x.about)}</p></article>`).join("")}</div>` : ""); return;
    }
    const n = LK.list.length, o = cur();
    el.innerHTML = `${LK.msg ? `<p class="muted" role="status">${E(LK.msg)}</p>` : ""}${LK.custom ? `<p class="muted" role="status">OFTLY has no special rule for “${E(LK.occ)}”, so these are styled from your wardrobe and preferences.</p>` : ""}
      <div class="lk-track" id="lk-track" role="group" aria-roledescription="carousel" aria-label="Looks" tabindex="0">${LK.list.map(lookHTML).join("")}</div>
      <div class="lk-nav"><button class="sm-circ" data-lk="prev" aria-label="Previous look">‹</button><span id="lk-count" aria-live="polite">Look ${pad(LK.cur + 1)} of ${pad(n)}</span><button class="sm-circ" data-lk="next" aria-label="Next look">›</button></div>
      <div class="lk-actions"><button class="btn sm-btn2" data-lk="change">Change</button><button class="btn primary sm-btn1" data-lk="wear">Wear This</button><button class="btn sm-btn2" data-lk="share">Share</button></div>
      <section class="lk-alt" aria-labelledby="alt-h"><h3 id="alt-h" class="sm-head2">Not feeling this?</h3><p class="muted">Here are some alternatives from your closet.</p>
        <div class="pills" role="group" aria-label="Alternative direction">${[["casual", "More Casual"], ["elegant", "More Elegant"], ["colors", "Different Colors"]].map(([k, l]) => `<button class="pill" data-lk="f-${k}" aria-pressed="${(k === "casual" && LK.dir < 0) || (k === "elegant" && LK.dir > 0) || (k === "colors" && LK.avoid.length > 0)}">${l}</button>`).join("")}</div>
        <div class="lk-alts">${LK.list.map((x, k) => k === LK.cur ? "" : `<button class="lk-mini" data-lk="goto" data-k="${k}" aria-label="Show look ${pad(k + 1)}: ${E((x.style && x.style.title) || "")}"><span class="cap">Look ${pad(k + 1)} of ${pad(n)}</span>${flatlay(x, "mini")}</button>`).join("")}</div></section>`;
    const tr = document.getElementById("lk-track");
    const go = (k, smooth) => { const s = tr.children[k]; if (s) tr.scrollTo({ left: s.offsetLeft - tr.offsetLeft, behavior: smooth && !(window.FX && FX.motionOff && FX.motionOff()) ? "smooth" : "auto" }); };
    paint.go = go; let t = 0;
    tr.addEventListener("scroll", () => { clearTimeout(t); t = setTimeout(() => { const k = Math.round(tr.scrollLeft / Math.max(1, tr.children[0].offsetWidth)); if (k !== LK.cur && LK.list[k]) { LK.cur = k; sync(); } }, 90); }, { passive: true });
    tr.addEventListener("keydown", e => { if (e.key === "ArrowRight") { e.preventDefault(); step(1); } else if (e.key === "ArrowLeft") { e.preventDefault(); step(-1); } });
    sync();
  }
  const step = d => { const k = Math.max(0, Math.min(LK.list.length - 1, LK.cur + d)); LK.cur = k; paint.go(k, true); sync(); };
  function sync() {
    const c = document.getElementById("lk-count"); if (c) c.textContent = `Look ${pad(LK.cur + 1)} of ${pad(LK.list.length)}`;
    const h = document.getElementById("lk-heart"); if (h) h.setAttribute("aria-pressed", String(!!(cur() && cur()._saved)));
    document.querySelectorAll(".lk-alts .lk-mini").forEach(b => b.hidden = +b.dataset.k === LK.cur);
  }
  const ownedPayload = o => ({ name: (o.style || {}).title || "", item_ids: o.item_ids, score: o.score, reason: o.reason });
  async function shareImage(o) {                          /* draws the flat-lay of the chosen look to a PNG: real item photos, nothing generated */
    const W = 1080, H = 1350, cv = document.createElement("canvas"); cv.width = W; cv.height = H; const g = cv.getContext("2d");
    g.fillStyle = "#F8F5F0"; g.fillRect(0, 0, W, H);
    const own = [...o.items].sort((a, b) => slotRank(a) - slotRank(b)), M = 60, top = 150, hw = Math.round((W - 3 * M) * .58), sw = W - 3 * M - hw, hh = H - top - 170;
    const load = src => new Promise(res => { if (!src) return res(null); const im = new Image(); im.onload = () => res(im); im.onerror = () => res(null); im.src = src; });
    const draw = async (i, x, y, w, h) => { g.fillStyle = "#EDE3DE"; g.fillRect(x, y, w, h); const im = await load(i.image_url);
      if (im) { const k = Math.min(w / im.width, h / im.height) * .92; g.drawImage(im, x + (w - im.width * k) / 2, y + (h - im.height * k) / 2, im.width * k, im.height * k); }
      else { g.fillStyle = "#75606A"; g.font = "32px Georgia, serif"; g.textAlign = "center"; g.fillText(short(i), x + w / 2, y + h / 2); } };
    g.fillStyle = "#3A2835"; g.font = "56px 'Playfair Display', Georgia, serif"; g.textAlign = "left"; g.fillText(((o.style || {}).title || "My look").slice(0, 32), M, 100);
    await draw(own[0], M, top, hw, hh); const rest = own.slice(1), rh = (hh - (rest.length - 1) * 24) / Math.max(1, rest.length);
    for (let k = 0; k < rest.length; k++) await draw(rest[k], 2 * M + hw, top + k * (rh + 24), sw, rh);
    g.fillStyle = "#75606A"; g.font = "30px system-ui, sans-serif"; g.fillText("Styled from my closet with OFTLY", M, H - 70);
    return new Promise(res => cv.toBlob(res, "image/png"));
  }
  const ACT = {
    prev: () => step(-1), next: () => step(1), goto: b => { LK.cur = +b.dataset.k; paint.go(LK.cur, true); sync(); window.scrollTo({ top: 0, behavior: "smooth" }); },
    async change() {
      const o = cur(); await api("/feedback", { method: "POST", body: { item_ids: o.item_ids, action: "reject" } });
      LK.list.splice(LK.cur, 1); if (LK.cur >= LK.list.length) LK.cur = Math.max(0, LK.list.length - 1);
      if (!LK.list.length) { await load(); } toast("Okay, here’s another"); paint();
    },
    async wear() { const o = cur(); const s = await api("/outfits", { method: "POST", body: ownedPayload(o) }); await api(`/outfits/${s.id}/wear`, { method: "POST", body: { date: (d => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`)(new Date()) } }); toast("Logged as worn today"); },
    async share() {
      const o = cur(), blob = await shareImage(o), file = new File([blob], "oftly-look.png", { type: "image/png" });
      if (navigator.canShare && navigator.canShare({ files: [file] })) { try { await navigator.share({ files: [file], title: (o.style || {}).title || "My look" }); return; } catch (e) { if (e && e.name === "AbortError") return; } }
      const a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = "oftly-look.png"; document.body.append(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(a.href), 4000); toast("Image saved");
    },
    async heart() { const o = cur(); if (o._saved) { o._saved = false; sync(); toast("Removed from favourites"); return; }
      await api("/outfits", { method: "POST", body: ownedPayload(o) }); await api("/feedback", { method: "POST", body: { item_ids: o.item_ids, action: "like" } }); o._saved = true; sync(); toast("Saved to Outfits"); },
    more() { sheet(`<h2>Options</h2><div class="stack"><button class="btn" data-lk="regen">Get six new looks</button><a class="btn" href="#/outfits">Saved outfits</a><a class="btn" href="#/ask?q=${encodeURIComponent("Create " + title(LK.occ).toLowerCase() + " outfit")}">Ask the stylist</a></div>`); },
    async regen() { document.getElementById("dlg").close(); await load(); paint(); },
    async "f-casual"() { LK.dir = LK.dir < 0 ? 0 : -1; LK.avoid = []; await load(); paint(); },
    async "f-elegant"() { LK.dir = LK.dir > 0 ? 0 : 1; LK.avoid = []; await load(); paint(); },
    async "f-colors"() { if (LK.avoid.length) LK.avoid = []; else { const o = cur(); LK.avoid = (o && o.palette) || []; } LK.dir = 0; await load(); paint(); if (LK.avoid.length) toast("Moving away from " + LK.avoid.join(", ")); },
  };
  document.addEventListener("click", e => { const b = e.target.closest("[data-lk]"); if (!b || !ACT[b.dataset.lk]) return; guard(ACT[b.dataset.lk])(b); });

  window.pageLooks = async function (_, q) {
    document.body.dataset.page = "looks";
    Object.assign(LK, { occ: (q.occasion || "").toLowerCase(), dir: +q.direction || 0, avoid: [], custom: q.custom === "1" });
    main.innerHTML = `<header class="lk-bar"><a class="sm-circ" href="#/" aria-label="Back to Style Me">‹</a><div class="lk-title"><h1>${E(LK.custom ? LK.occ.charAt(0).toUpperCase() + LK.occ.slice(1) : title(LK.occ))}</h1></div>
      <button class="sm-circ" id="lk-heart" data-lk="heart" aria-label="Save this look" aria-pressed="false"><svg viewBox="0 0 24 24" width="20" height="20" fill="currentColor" stroke="currentColor" stroke-width="1.5" aria-hidden="true"><path d="M12 20s-7.5-4.6-7.5-10A4.3 4.3 0 0 1 12 7.6 4.3 4.3 0 0 1 19.5 10c0 5.4-7.5 10-7.5 10z"/></svg></button>
      <button class="sm-circ" data-lk="more" aria-label="More options">⋯</button></header><div id="lk-body" aria-live="polite"><div class="skeleton" role="status" aria-label="Loading looks"></div></div>`;
    try { await load(); } catch (e) { document.getElementById("lk-body").innerHTML = `<div class="empty"><h3>Couldn’t build your looks</h3><p>${E(e.message)}</p><button class="btn primary" data-lk="regen2">Try again</button></div>`; return; }
    paint();
  };
  ACT.regen2 = async () => { await load(); paint(); };
  /* ---------- Complete the Look: counts from the wardrobe; NO product feed, so no brands, prices or ratings are shown ---------- */
  const SAVED = () => { try { return JSON.parse(localStorage.getItem("oftly.wishlist") || "[]"); } catch { return []; } };
  window.pageComplete = async function (_, q) {
    document.body.dataset.page = "complete";
    const ins = await api("/insights"), u = ins.unlock, slot = q.slot || (u && u.slot) || "shoes";
    const label = { shoes: "neutral shoes", top: "a neutral top", bottom: "neutral trousers", dress: "a versatile dress" }[slot] || "a versatile piece";
    const sites = ins.sites || [], cnt = k => sites.filter(x => x.slot === k).length;
    const cols = ["black", "white", "beige", "grey", "navy"]; let col = cols[0];
    const url = () => `https://www.google.com/search?tbm=shop&q=${encodeURIComponent(col + " " + label.replace(/^a /, ""))}`;
    main.innerHTML = `<header class="lk-bar"><a class="sm-circ" href="#/refresh" aria-label="Back to Refresh">‹</a><div class="lk-title"><h1>Complete the Look</h1></div></header>
      <p class="story">${u && u.slot === slot ? `${E(cap(label))} could add <b>${u.gain}</b> new outfit combination${u.gain === 1 ? "" : "s"} to what you own.` : `${E(cap(label))} is one way to widen what you can wear.`}</p>
      <section class="mod"><h2>Why this piece</h2><ul><li>You own ${cnt("dress")} dress${cnt("dress") === 1 ? "" : "es"}, ${cnt("top")} top${cnt("top") === 1 ? "" : "s"} and ${cnt("bottom")} bottom${cnt("bottom") === 1 ? "" : "s"}.</li>${u ? `<li>${E(u.basis)}.</li>` : ""}<li>A neutral colour is chosen because ${Math.round((ins.neutral_share || 0) * 100)}% of the coloured pieces you entered are neutrals.</li></ul>
        <p class="muted">OFTLY has no product catalogue, so it does not show brands, prices, ratings or stock, and it has no cart. It can open a shopping search for you.</p></section>
      <section class="mod"><h2>Choose a colour</h2><div class="pills" role="group" aria-label="Colour">${cols.map(c => `<button class="pill" data-col="${c}" aria-pressed="${c === col}">${cap(c)}</button>`).join("")}</div>
        <div class="stack"><a class="btn primary sm-btn1" id="vp" target="_blank" rel="noopener noreferrer" href="${url()}">Search for it (opens a shopping search)</a><button class="btn" id="sv" type="button">Save for later (this device)</button></div><p class="muted" id="svm" role="status"></p></section>`;
    main.querySelectorAll("[data-col]").forEach(b => b.onclick = () => { col = b.dataset.col; main.querySelectorAll("[data-col]").forEach(x => x.setAttribute("aria-pressed", String(x === b))); $("#vp").href = url(); });
    $("#sv").onclick = () => { const l = SAVED(); l.push({ what: col + " " + label, at: new Date().toISOString().slice(0, 10) }); try { localStorage.setItem("oftly.wishlist", JSON.stringify(l.slice(-20))); $("#svm").textContent = `Saved “${col} ${label}” on this device.`; } catch { $("#svm").textContent = "This browser blocked saving."; } };
  };
  if (typeof pages !== "undefined") { pages.looks = window.pageLooks; pages.complete = window.pageComplete; }
})();
