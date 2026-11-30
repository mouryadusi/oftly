/* Smart Outfit Logger (#/log): one photo of what you are wearing -> garments identified -> matched to your closet or added -> recorded as worn.
   Everything shown is what the server returned. Nothing is guessed in the browser, and nothing is recorded until the server says so. */
(function () {
  "use strict";
  const OK = ["image/jpeg", "image/png"], MAXB = 8 * 1024 * 1024;
  let file = null, url = null, current = null, preset = "";
  const todayIso = () => { const d = new Date(); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`; };
  const backIso = n => { const d = new Date(); d.setDate(d.getDate() - n); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`; };
  const fmtWhen = (iso, date) => { try { const t = new Date(iso); return `${new Date(date + "T00:00:00").toLocaleDateString(undefined, { weekday: "long", day: "numeric", month: "long" })}, logged at ${t.toLocaleTimeString(undefined, { hour: "2-digit", minute: "2-digit" })}`; } catch { return date; } };
  const bar = (t, back = "#/looks") => `<header class="lk-bar"><a class="sm-circ" href="${back}" aria-label="Back">‹</a><div class="lk-title"><h1>${t}</h1></div></header>`;
  const dropUrl = () => { if (url) URL.revokeObjectURL(url); url = null; };
  async function closetItems() { const out = []; for (let p = 1; p <= 5; p++) { const r = await api(`/items?page=${p}&page_size=100`); out.push(...(r.items || [])); if (p >= (r.pages || 1)) break; } return out; }
  const invalidate = () => { try { GEN.list = []; GEN.seen = []; } catch {} };

  window.pageLog = async function (_, q) {
    document.body.dataset.page = "log";
    if (q && q.id) { try { current = await api(`/log-outfit/${+q.id}`); } catch (e) { return fail(e.message); } return show(current); }
    preset = q && /^\d{4}-\d{2}-\d{2}$/.test(q.date || "") && q.date <= todayIso() && q.date >= backIso(60) ? q.date : "";
    let st = { available: false, reason: "Checking…" };
    try { st = await api("/extract/status"); } catch (e) { st = { available: false, reason: e.message }; }
    capture(st, "");
  };

  function fail(msg) { main.innerHTML = `${bar("Log today’s outfit")}<p class="err" role="alert">${esc(msg)}</p><a class="btn" href="#/log">Try again</a>`; }

  function capture(st, note) {
    dropUrl();
    main.innerHTML = `${bar("Log today’s outfit")}
      <p class="story">Take a photo of what you are wearing. OFTLY finds each garment, matches it to your closet, adds anything new, and records the outfit as worn.</p>
      ${st.available ? "" : `<p class="err" role="alert" id="lgnote">${esc(st.reason || "Outfit recognition is not available on this server.")}</p><p class="muted">Nothing can be logged from a photo until a recognition model is configured. You can still record a saved outfit as worn from the Planner.</p>`}
      ${note ? `<p class="err" role="alert">${esc(note)}</p>` : ""}
      <section class="mod" aria-labelledby="lgh"><h2 id="lgh">Your photo</h2>
        <div class="ex-pick"><label class="btn" for="lgf">Upload a photo</label><input id="lgf" class="ex-file" type="file" accept="image/jpeg,image/png">
          <label class="btn" for="lgc">Take a photo</label><input id="lgc" class="ex-file" type="file" accept="image/jpeg,image/png" capture="environment"></div>
        <p class="muted">JPG, JPEG or PNG, up to 8 MB. Show the whole outfit, in good light, with nothing covering it.</p>
        <div class="lg-prev" id="lgp"></div>
        <label class="lg-date">Worn on<input type="date" id="lgd" value="${preset || todayIso()}" min="${backIso(60)}" max="${todayIso()}"></label>
        <button class="btn primary" id="lggo" type="button" disabled>Log this outfit</button>
        <p class="muted" id="lgmsg" role="status" aria-live="polite"></p></section>
      <p class="muted">Your original photo stays private to your account. Garments are cut out of it and saved individually; the whole photo is never saved as a garment.</p>`;
    const prev = () => { dropUrl(); const box = $("#lgp"); if (file) { url = URL.createObjectURL(file); box.innerHTML = `<img src="${url}" alt="Photo of your outfit, ready to log">`; } else box.innerHTML = ""; $("#lggo").disabled = !file || !st.available; };
    const pick = e => { const f = e.target.files[0]; if (!f) return; const m = $("#lgmsg"); m.textContent = "";
      if (!OK.includes(f.type)) { m.textContent = "Only JPG, JPEG or PNG photos are supported."; return; } if (f.size > MAXB) { m.textContent = "That photo is larger than 8 MB."; return; } file = f; prev(); };
    $("#lgf").onchange = pick; $("#lgc").onchange = pick; prev();
    $("#lggo").onclick = async () => {
      const go = $("#lggo"), msg = $("#lgmsg"); go.disabled = true;
      msg.textContent = "Analysing outfit, identifying garments, matching your closet…";
      const fd = new FormData(); fd.append("file", file, file.name); fd.append("worn_date", $("#lgd").value || todayIso());
      try { current = await api("/log-outfit", { method: "POST", body: fd }); invalidate(); file = null; history.replaceState(null, "", `#/log?id=${current.id}`); show(current); }
      catch (e) { go.disabled = false; msg.textContent = ""; capture(st, e.message); }
    };
  }

  const stateLabel = e => ({ matched: "Matched to your closet", new: "New garment, added to your closet", review: "Needs your confirmation", unusable: "Not used" }[e.state] || e.state);
  const pct = c => (c == null ? "" : `${Math.round(c * 100)}% sure`);
  const itemImg = (src, alt) => src ? `<img src="${esc(src)}" alt="${esc(alt)}" loading="lazy">` : `<span class="lg-noimg" aria-hidden="true"></span>`;

  function show(v) { dropUrl(); v.status === "pending" ? review(v) : v.status === "logged" ? done(v) : fail("This log was removed."); }

  function done(v) {
    const o = v.outfit, newIds = new Set(v.new_item_ids || []);
    const rows = v.entries.filter(e => e.state === "matched" || e.state === "new" || e.state === "review").map(e => `<li class="lg-row"><span class="lg-badge ${e.state}">${e.state === "new" ? "New" : e.state === "matched" ? "Matched" : "Checked"}</span> <b>${esc(e.name)}</b> <small>${esc(e.colour || "")}${e.confidence != null ? ", " + pct(e.confidence) : ""}</small>${e.match ? ` <small>= ${esc(e.match.name)}</small>` : ""}</li>`).join("");
    const unused = v.entries.filter(e => e.state === "unusable");
    main.innerHTML = `${bar("Outfit recorded", "#/planner")}
      <div role="status"><h2 class="ex-ok">${v.duplicate ? "This photo was already logged." : "Recorded as worn."}</h2><p>${esc(fmtWhen(v.logged_at, v.date))}</p>
      ${v.duplicate ? `<p class="muted">Nothing was added twice.</p>` : ""}</div>
      ${v.photo_url ? `<img class="lg-photo" src="${esc(v.photo_url)}" alt="Your logged outfit photo">` : ""}
      <section class="mod" aria-label="Garments"><h3 class="ex-h">GARMENTS</h3><div class="gal3">${o.items.map(i => `<a class="exc" href="#/item/${i.id}"><span class="gcard">${itemImg(i.image_url, i.name)}</span><span class="gname">${esc(i.name)}<small>${newIds.has(i.id) ? "New in your closet" : "Already in your closet"}</small></span></a>`).join("")}</div></section>
      <section class="mod"><h3 class="ex-h">WHAT OFTLY FOUND</h3><ul class="lg-list">${rows}</ul></section>
      ${v.notices && v.notices.length ? `<section class="mod" role="status"><h3 class="ex-h">NOTES</h3><ul>${v.notices.map(n => `<li>${esc(n)}</li>`).join("")}</ul></section>` : ""}
      ${unused.length ? `<section class="mod"><h3 class="ex-h">SEEN BUT NOT USED</h3><ul>${unused.map(e => `<li>${esc(e.name)}: ${esc(e.reason)}</li>`).join("")}</ul></section>` : ""}
      <div class="stack"><a class="btn primary" href="#/planner">See my week</a><a class="btn" href="#/outfit/${o.id}">Open this outfit</a>
        <button class="btn" id="lgfix" type="button" aria-expanded="false" aria-controls="lgfixp">Something wrong? Correct garments</button>
        <button class="btn" id="lgundo" type="button">Undo this log</button><a class="btn" href="#/log">Log another</a></div>
      <section class="mod" id="lgfixp" hidden></section><p class="muted" id="lgmsg" role="status" aria-live="polite"></p>`;
    $("#lgundo").onclick = async () => { if (!confirm("Remove this log? Garments added only by this log are removed with it.")) return;
      try { await api(`/log-outfit/${v.id}`, { method: "DELETE" }); invalidate(); toast("Log removed"); location.hash = "#/planner"; } catch (e) { $("#lgmsg").textContent = e.message; } };
    $("#lgfix").onclick = () => fix(v);
  }

  async function fix(v) {
    const p = $("#lgfixp"), btn = $("#lgfix"); if (!p.hidden) { p.hidden = true; btn.setAttribute("aria-expanded", "false"); return; }
    let all = []; try { all = await closetItems(); } catch (e) { $("#lgmsg").textContent = e.message; return; }
    const cur = new Set(v.outfit.item_ids), others = all.filter(i => !cur.has(i.id) && i.status === "available");
    p.innerHTML = `<h3 class="ex-h">CORRECT THIS OUTFIT</h3><p class="muted">Untick anything that was wrong, add the right piece from your closet, then save.</p>
      <ul class="lg-list">${v.outfit.items.map(i => `<li><label><input type="checkbox" class="lgk" value="${i.id}" checked> ${esc(i.name)}</label></li>`).join("")}</ul>
      ${others.length ? `<label class="lg-date">Add from your closet<select id="lgadd" multiple size="${Math.min(6, others.length)}">${others.map(i => `<option value="${i.id}">${esc(i.name)}</option>`).join("")}</select></label>` : ""}
      <button class="btn primary" id="lgsave" type="button">Save correction</button>`;
    p.hidden = false; btn.setAttribute("aria-expanded", "true");
    $("#lgsave").onclick = async () => {
      const ids = [...p.querySelectorAll(".lgk:checked")].map(x => +x.value).concat([...(($("#lgadd") || { selectedOptions: [] }).selectedOptions)].map(o => +o.value));
      try { current = await api(`/log-outfit/${v.id}`, { method: "PATCH", body: { item_ids: ids } }); invalidate(); toast("Corrected"); done(current); } catch (e) { $("#lgmsg").textContent = e.message; }
    };
  }

  async function review(v) {
    let all = []; try { all = await closetItems(); } catch {}
    const avail = all.filter(i => i.status !== "retired");
    const card = e => {
      const k = esc(e.key), need = e.state === "review";
      const opts = need ? `<fieldset class="lg-opts"><legend>What is this ${esc(e.name.toLowerCase())}?</legend>
        ${e.candidates.map(c => `<label class="lg-opt"><input type="radio" name="d-${k}" value="match:${c.id}"> Same as <b>${esc(c.name)}</b> ${c.image_url ? `<img src="${esc(c.image_url)}" alt="" width="36" height="36">` : ""}</label>`).join("")}
        ${e.cut_url ? `<label class="lg-opt"><input type="radio" name="d-${k}" value="new"> A new garment: add it to my closet</label>` : ""}
        <label class="lg-opt"><input type="radio" name="d-${k}" value="skip"> Skip it, it is not part of the outfit</label></fieldset>` : "";
      return `<article class="lg-card ${e.state}" data-key="${k}"><div class="lg-img">${e.cut_url ? `<img src="${esc(e.cut_url)}" alt="Cut-out of the ${esc(e.name.toLowerCase())}">` : ""}</div>
        <div><h3>${esc(e.name)}</h3><p class="lg-st">${esc(stateLabel(e))}${e.confidence != null ? ", " + pct(e.confidence) : ""}</p>${e.match ? `<p>Matches <a href="#/item/${e.match.id}">${esc(e.match.name)}</a></p>` : ""}
        ${e.reason ? `<p class="muted">${esc(e.reason)}</p>` : ""}${opts}</div></article>`;
    };
    main.innerHTML = `${bar("Check your outfit")}
      <div role="status"><h2>${v.entries.length ? "A few things need your OK." : "No garments were recognised."}</h2>
      <p class="muted">${esc(v.message || "Nothing has been saved yet. OFTLY only records what it is sure of, or what you confirm.")}</p></div>
      ${v.photo_url ? `<img class="lg-photo" src="${esc(v.photo_url)}" alt="Your outfit photo">` : ""}
      <div class="lg-cards">${v.entries.map(card).join("")}</div>
      ${avail.length ? `<section class="mod"><h3 class="ex-h">ADD FROM YOUR CLOSET</h3><p class="muted">Missing a piece, such as shoes that are out of frame? Pick it from your closet.</p>
        <label class="lg-date">Pieces to add<select id="lgadd" multiple size="${Math.min(6, avail.length)}">${avail.map(i => `<option value="${i.id}">${esc(i.name)}</option>`).join("")}</select></label></section>` : ""}
      <label class="lg-partial"><input type="checkbox" id="lgpart"> Save even if the outfit looks incomplete (for example no shoes)</label>
      <div class="stack"><button class="btn primary" id="lgok" type="button">Confirm and record as worn</button><button class="btn" id="lgcancel" type="button">Discard this photo</button></div>
      <p class="err" id="lgmsg" role="alert" aria-live="assertive"></p>`;
    $("#lgcancel").onclick = async () => { try { await api(`/log-outfit/${v.id}`, { method: "DELETE" }); toast("Discarded"); location.hash = "#/log"; } catch (e) { $("#lgmsg").textContent = e.message; } };
    $("#lgok").onclick = async () => {
      const decisions = {}, msg = $("#lgmsg"); msg.textContent = "";
      for (const e of v.entries.filter(x => x.state === "review")) {
        const r = main.querySelector(`input[name="d-${e.key}"]:checked`);
        if (!r) { msg.textContent = `Choose what to do with the ${e.name.toLowerCase()}.`; main.querySelector(`input[name="d-${e.key}"]`).focus(); return; }
        const [a, id] = r.value.split(":"); decisions[e.key] = a === "match" ? { action: "match", item_id: +id } : { action: a };
      }
      const add = [...(($("#lgadd") || { selectedOptions: [] }).selectedOptions)].map(o => +o.value);
      $("#lgok").disabled = true;
      try { current = await api(`/log-outfit/${v.id}/confirm`, { method: "POST", body: { decisions, add_item_ids: add, allow_partial: $("#lgpart").checked } }); invalidate(); history.replaceState(null, "", `#/log?id=${v.id}`); done(current); }
      catch (e) { $("#lgok").disabled = false; msg.textContent = e.message; }
    };
  }

  /* ---------- weekly tracker (used by the Planner) ---------- */
  window.weekTrackerHTML = function (w) {
    const dayName = s => new Date(s + "T00:00:00").toLocaleDateString(undefined, { weekday: "short", day: "numeric", month: "short" });
    const t = w.totals, name = s => esc(s);
    return `<section class="wk" aria-labelledby="wkh"><div class="row between"><h2 id="wkh">Wear tracker</h2><a class="btn primary sm" href="#/log">Log today’s outfit</a></div>
      <p class="muted" role="status">${t.outfits} outfit${t.outfits === 1 ? "" : "s"} worn this week, ${t.days_logged} day${t.days_logged === 1 ? "" : "s"} recorded${t.days_missing ? `, ${t.days_missing} without a record` : ""}</p>
      <ol class="wk-days">${w.days.map(d => `<li class="wk-day ${d.missing ? "missing" : ""} ${d.future ? "future" : ""}"><b>${esc(dayName(d.date))}</b>
        ${d.entries.map(e => `<div class="wk-entry"><a href="#/outfit/${e.outfit_id}">${name(e.name)}</a>${e.wear_count > 1 ? ` <span class="badge warn">Worn ${e.wear_count}×</span>` : ""}
          <small>${e.worn_at ? new Date(e.worn_at).toLocaleTimeString(undefined, { hour: "2-digit", minute: "2-digit" }) : "time not recorded"}${e.from_photo ? ", from photo" : ""}</small>
          <div class="minis">${e.items.map(i => `<a href="#/item/${i.id}" title="${esc(i.name)}">${i.image_url ? `<img src="${esc(i.image_url)}" alt="${esc(i.name)}">` : `<span>${esc(i.name)}</span>`}</a>`).join("")}</div></div>`).join("")}
        ${d.missing ? `<span class="wk-none">No outfit recorded</span>` : ""}${d.future && !d.entries.length ? `<span class="wk-none muted">—</span>` : ""}</li>`).join("")}</ol>
      ${w.repeated_outfits.length ? `<h3>Repeated outfits (last 30 days)</h3><ul>${w.repeated_outfits.map(r => `<li><a href="#/outfit/${r.outfit_id}">${name(r.name)}</a>: worn ${r.times}× (${r.dates.map(x => esc(x)).join(", ")})</li>`).join("")}</ul>` : ""}
      ${w.garment_frequency.length ? `<h3>How often you wear each garment</h3><table class="wk-freq"><caption class="sr">Garment wear frequency</caption><thead><tr><th scope="col">Garment</th><th scope="col">This week</th><th scope="col">Last 30 days</th><th scope="col">Last worn</th></tr></thead><tbody>${w.garment_frequency.slice(0, 12).map(g => `<tr><th scope="row"><a href="#/item/${g.item_id}">${name(g.name)}</a></th><td>${g.this_week}</td><td>${g.last_30_days}</td><td>${esc(g.last_worn || "")}</td></tr>`).join("")}</tbody></table>` : ""}
    </section>`;
  };
  if (typeof pages !== "undefined") pages.log = window.pageLog;
})();
