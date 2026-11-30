/* Outfit diary (#/diary): a month of what you wore. Everything shown comes from the calendar and outfit records; a day can be recorded with a
   photo, with one of your saved outfits, and corrected or removed. Removing a diary entry never deletes garments or saved outfits. */
(function () {
  "use strict";
  let month = null, data = null, sel = null;
  const iso = d => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
  const ym = d => iso(d).slice(0, 7);
  const long = s => new Date(s + "T00:00:00").toLocaleDateString(undefined, { weekday: "long", day: "numeric", month: "long", year: "numeric" });
  const thumb = e => { const i = e.items.find(x => x.image_url); return i ? `<img src="${esc(i.image_url)}" alt="" loading="lazy">` : `<span class="dy-dot"></span>`; };

  window.pageDiary = async function (_, q) {
    document.body.dataset.page = "diary";
    if (q && /^\d{4}-\d{2}$/.test(q.m || "")) month = q.m; else if (!month) month = ym(new Date());
    sel = q && /^\d{4}-\d{2}-\d{2}$/.test(q.d || "") ? q.d : sel;
    try { data = await api(`/diary?month=${month}`); } catch (e) { main.innerHTML = `<p class="err" role="alert">${esc(e.message)}</p>`; return; }
    if (!sel || sel.slice(0, 7) !== month) sel = data.today.slice(0, 7) === month ? data.today : `${month}-01`;
    draw();
  };

  function shift(n) { const [y, m] = month.split("-").map(Number), d = new Date(y, m - 1 + n, 1); location.hash = `#/diary?m=${ym(d)}`; }

  function draw() {
    const [y, m] = month.split("-").map(Number), title = new Date(y, m - 1, 1).toLocaleDateString(undefined, { month: "long", year: "numeric" });
    const t = data.totals, lead = data.weekday_of_first;
    const cells = Array.from({ length: lead }, () => `<li class="dy-pad" aria-hidden="true"></li>`).concat(data.days.map(d => {
      const worn = d.entries.filter(e => e.worn), n = d.date.slice(8).replace(/^0/, ""), future = d.date > data.today;
      return `<li><button type="button" class="dy-day ${d.date === sel ? "sel" : ""} ${d.date === data.today ? "today" : ""} ${worn.length ? "has" : ""}" data-date="${d.date}" aria-pressed="${d.date === sel}"
        aria-label="${esc(long(d.date))}: ${worn.length ? worn.length + " outfit" + (worn.length > 1 ? "s" : "") + " worn" : d.entries.length ? "outfit planned" : future ? "nothing planned" : "no outfit recorded"}"><span class="dy-n">${n}</span>${worn.length ? `<span class="dy-img">${thumb(worn[0])}</span>` : ""}</button></li>`;
    })).join("");
    main.innerHTML = `<p><a href="#/profile">← Profile</a></p>
      <div class="mag-hero"><h1>What you <em>wore</em></h1>
      <p class="muted" role="status">${t.outfits_worn} outfit${t.outfits_worn === 1 ? "" : "s"} recorded this month, ${t.days_worn} day${t.days_worn === 1 ? "" : "s"}${t.days_missing ? `, ${t.days_missing} without a record` : ""}</p></div>
      <div class="dy-nav"><button class="btn" id="dyprev" type="button" aria-label="Previous month">‹</button><h2 id="dyt" aria-live="polite">${esc(title)}</h2><button class="btn" id="dynext" type="button" aria-label="Next month">›</button></div>
      <ol class="dy-head" aria-hidden="true">${["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"].map(x => `<li>${x}</li>`).join("")}</ol>
      <ol class="dy-grid" aria-labelledby="dyt">${cells}</ol>
      <section class="mod" id="dyday" aria-live="polite" tabindex="-1"></section>`;
    $("#dyprev").onclick = () => shift(-1); $("#dynext").onclick = () => shift(1);
    main.querySelectorAll(".dy-day").forEach(b => b.onclick = () => { sel = b.dataset.date; draw(); $("#dyday").focus({ preventScroll: false }); });
    day();
  }

  async function day() {
    const d = data.days.find(x => x.date === sel), box = $("#dyday"), future = sel > data.today;
    const entries = d ? d.entries : [];
    box.innerHTML = `<h3>${esc(long(sel))}</h3>
      ${entries.length ? entries.map(e => `<article class="dy-entry"><div class="row between"><a href="#/outfit/${e.outfit_id}"><b>${esc(e.name)}</b></a>
        <span class="badge">${e.worn ? "Worn" : "Planned"}</span></div>
        <small>${e.worn_at ? new Date(e.worn_at).toLocaleTimeString(undefined, { hour: "2-digit", minute: "2-digit" }) + ", " : ""}${e.from_photo ? "from a photo" : e.worn ? "recorded by you" : "planned"}</small>
        <div class="minis">${e.items.map(i => `<a href="#/item/${i.id}" title="${esc(i.name)}">${i.image_url ? `<img src="${esc(i.image_url)}" alt="${esc(i.name)}">` : `<span>${esc(i.name)}</span>`}</a>`).join("")}</div>
        <div class="stack">${e.log_id ? `<a class="btn sm" href="#/log?id=${e.log_id}">Open photo log</a>` : ""}${!e.worn && !future ? `<button class="btn sm dy-wore" type="button" data-id="${e.calendar_id}">Mark as worn</button>` : ""}
        <button class="btn sm danger dy-del" type="button" data-id="${e.calendar_id}" data-log="${e.log_id || ""}">${e.log_id ? "Undo this log" : "Remove from diary"}</button></div></article>`).join("") : `<p class="muted">${future ? "Nothing planned for this day." : "No outfit recorded for this day."}</p>`}
      <div class="stack">${future ? "" : `<a class="btn primary" href="#/log?date=${sel}">Add a photo of what I wore</a>`}
        <button class="btn" id="dypick" type="button" aria-expanded="false" aria-controls="dypicker">${future ? "Plan a saved outfit" : "Choose a saved outfit"}</button></div>
      <div id="dypicker" hidden></div><p class="muted" id="dymsg" role="status" aria-live="polite"></p>`;
    box.querySelectorAll(".dy-del").forEach(b => b.onclick = async () => {
      if (!confirm(b.dataset.log ? "Undo this log? Garments added only by this log are removed with it." : "Remove this entry from your diary? Your garments and saved outfit stay.")) return;
      try { b.dataset.log ? await api(`/log-outfit/${b.dataset.log}`, { method: "DELETE" }) : await api(`/calendar/${b.dataset.id}`, { method: "DELETE" }); try { GEN.list = []; } catch {} toast("Removed"); await reload(); } catch (e) { $("#dymsg").textContent = e.message; } });
    box.querySelectorAll(".dy-wore").forEach(b => b.onclick = async () => { try { await api(`/calendar/${b.dataset.id}`, { method: "PATCH", body: { worn: true } }); await reload(); } catch (e) { $("#dymsg").textContent = e.message; } });
    $("#dypick").onclick = async () => {
      const pk = $("#dypicker"); if (!pk.hidden) { pk.hidden = true; $("#dypick").setAttribute("aria-expanded", "false"); return; }
      let outs = []; try { const r = await api("/outfits"); outs = Array.isArray(r) ? r : (r.outfits || []); } catch (e) { $("#dymsg").textContent = e.message; return; }
      pk.innerHTML = outs.length ? `<ul class="dy-pick">${outs.map(o => `<li><button type="button" class="btn dy-use" data-id="${o.id}">${esc(o.name || "Outfit " + o.id)}${o.complete === false ? " (incomplete)" : ""}</button></li>`).join("")}</ul>` : `<p class="muted">You have no saved outfits yet. Save one from Style Me, or add a photo instead.</p>`;
      pk.hidden = false; $("#dypick").setAttribute("aria-expanded", "true");
      pk.querySelectorAll(".dy-use").forEach(b => b.onclick = async () => {
        try { if (future) await api("/calendar", { method: "POST", body: { date: sel, outfit_id: +b.dataset.id } }); else await api(`/outfits/${b.dataset.id}/wear`, { method: "POST", body: { date: sel } }); toast(future ? "Planned" : "Recorded"); await reload(); }
        catch (e) { $("#dymsg").textContent = e.message; } });
    };
  }
  async function reload() { data = await api(`/diary?month=${month}`); draw(); }
  if (typeof pages !== "undefined") pages.diary = window.pageDiary;
})();
