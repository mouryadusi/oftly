/* Outfit Extractor page (#/extract): upload outfit photos -> server segments each one -> every item is saved to My Closet.
   Nothing here invents items: the list shown is exactly what the server's response says was saved, duplicated or failed. */
(function () {
  "use strict";
  const OK = ["image/jpeg", "image/png"], MAX = 6, MAXB = 8 * 1024 * 1024;
  const ORDER = [["top", "TOPS"], ["pants", "PANTS"], ["shoes", "SHOES"], ["accessories", "ACCESSORIES"], ["other", "OTHER CLOTHING"]];
  let files = [], urls = [];

  function drop() { urls.forEach(u => URL.revokeObjectURL(u)); urls = []; }
  const plural = (n, w) => `${n} ${w}${n === 1 ? "" : "s"}`;

  window.pageExtract = async function () {
    document.body.dataset.page = "extract";
    let st = { available: false, reason: "Checking…" };
    try { st = await api("/extract/status"); } catch (e) { st = { available: false, reason: e.message }; }
    const draw = (note) => {
      drop();
      main.innerHTML = `<header class="lk-bar"><a class="sm-circ" href="#/wardrobe" aria-label="Back to My Closet">‹</a><div class="lk-title"><h1>Extract from an outfit photo</h1></div></header>
        <p class="story">Upload photos of yourself wearing a full outfit. OFTLY finds each item, cuts it out on a transparent background and adds it to My Closet.</p>
        ${st.available ? "" : `<p class="err" role="alert" id="exnote">${esc(st.reason || "Outfit extraction is not available on this server.")}</p>`}
        ${note ? `<p class="muted" role="status">${esc(note)}</p>` : ""}
        <section class="mod" aria-labelledby="exh"><h2 id="exh">Your photos</h2>
          <div class="ex-pick"><label class="btn" for="exf">Choose photos</label><input id="exf" class="ex-file" type="file" accept="image/jpeg,image/png" multiple>
            <label class="btn" for="exc">Take a photo</label><input id="exc" class="ex-file" type="file" accept="image/jpeg,image/png" capture="environment"></div>
          <p class="muted">JPG, JPEG or PNG, up to ${MAX} photos, 8 MB each.</p><div class="ex-prev" id="exp" aria-live="polite"></div>
          <button class="btn primary" id="exgo" type="button" ${files.length && st.available ? "" : "disabled"}>Extract My Outfit</button>
          <p class="muted" id="exmsg" role="status" aria-live="polite"></p></section>
        <p class="muted">Each item is a transparent cut-out of what was photographed: nothing is redrawn, and parts hidden in the photo stay hidden. Your original photo is kept privately and is never shown as a product image.</p>`;
      showPrev(); $("#exf").onchange = e => add(e.target.files); $("#exc").onchange = e => add(e.target.files); $("#exgo").onclick = run;
    };
    const showPrev = () => {
      drop(); const box = $("#exp"); if (!box) return;
      box.innerHTML = files.map((f, i) => { const u = URL.createObjectURL(f); urls.push(u); return `<figure class="ex-th"><img src="${u}" alt="Photo ${i + 1} to extract"><button type="button" class="ex-x" data-rm="${i}" aria-label="Remove photo ${i + 1}">×</button></figure>`; }).join("");
      box.querySelectorAll("[data-rm]").forEach(b => b.onclick = () => { files.splice(+b.dataset.rm, 1); showPrev(); $("#exgo").disabled = !files.length || !st.available; });
      const go = $("#exgo"); if (go) go.disabled = !files.length || !st.available;
    };
    const add = list => {
      const bad = [];
      [...list].forEach(f => { if (!OK.includes(f.type)) bad.push(`${f.name}: only JPG, JPEG or PNG`); else if (f.size > MAXB) bad.push(`${f.name}: larger than 8 MB`); else if (files.length >= MAX) bad.push(`${f.name}: at most ${MAX} photos`); else files.push(f); });
      showPrev(); $("#exmsg").textContent = bad.join(", ");
    };
    async function run() {
      const msg = $("#exmsg"), go = $("#exgo"); go.disabled = true;
      const out = [], keep = []; const queue = files.slice();
      for (let i = 0; i < queue.length; i++) {
        msg.textContent = `Photo ${i + 1} of ${queue.length}: analysing outfit, identifying items, cutting them out and saving…`;
        const fd = new FormData(); fd.append("files", queue[i], queue[i].name);
        try { const r = await api("/extract", { method: "POST", body: fd }); out.push(r.photos[0]); }
        catch (e) { out.push({ filename: queue[i].name, status: "failed", message: e.message, stages: [], items: [] }); keep.push(queue[i]); }
      }
      files = keep; results(out);
    }
    function results(photos) {
      drop(); const items = photos.flatMap(p => p.items), saved = items.filter(i => i.status === "saved"), dups = items.filter(i => i.status === "duplicate"), bad = items.filter(i => i.status === "failed");
      const failedPhotos = photos.filter(p => !p.items.length);
      const head = saved.length ? `<h2 class="ex-ok">Your outfit has been added to your closet.</h2><p>${plural(saved.length, "item")} identified and saved${dups.length ? `, ${plural(dups.length, "item")} already in your closet` : ""}${bad.length || failedPhotos.length ? `, ${bad.length + failedPhotos.length} could not be processed` : ""}.</p>`
        : dups.length ? `<h2>Nothing new was added</h2><p>These items were already in your closet.</p>` : `<h2>Nothing was added to your closet</h2><p>No items could be saved from ${photos.length === 1 ? "this photo" : "these photos"}.</p>`;
      const shown = items.filter(i => i.status !== "failed");
      const sec = ORDER.map(([k, label]) => { const g = shown.filter(i => i.group === k); return g.length ? `<section class="mod" aria-label="${label}"><h3 class="ex-h">${label}</h3><div class="gal3">${g.map(i => `<a class="exc" href="#/item/${i.id}"><span class="gcard">${img(i)}</span><span class="gname">${esc(i.name)}${i.status === "duplicate" ? "<small>Already in closet</small>" : ""}</span></a>`).join("")}</div></section>` : ""; }).join("");
      const fails = [...bad.map(i => `${i.name || "An item"}: ${i.reason}`), ...failedPhotos.map(p => `${p.filename || "Photo"}: ${p.message}`)];
      const steps = photos.filter(p => p.stages && p.stages.length).map((p, n) => `<details><summary>Processing steps${photos.length > 1 ? ` for ${esc(p.filename || "photo " + (n + 1))}` : ""}</summary><ul>${p.stages.map(s => `<li>${s.ok ? "✓" : "✗"} ${esc(s.stage)}${s.note ? ` <small>(${esc(s.note)})</small>` : ""}</li>`).join("")}</ul></details>`).join("");
      const reads = photos.filter(p => p.outfit).map(p => { const o = p.outfit; return `<section class="mod ex-read" aria-label="The read"><h3 class="ex-h">THE READ</h3>
        <p class="ex-readl">${esc(o.formality.label)} · ${esc(o.layering)}${o.score != null ? ` · balance ${esc(o.score)}/100` : ""}</p>
        ${o.occasion ? `<p>Reads as suited to ${esc(o.occasion.label)}.</p>` : ""}${o.weather ? `<p>Likely suits ${esc(o.weather.label)}. <span class="muted">${esc(o.weather.basis)}</span></p>` : ""}
        ${o.palette && o.palette.story ? `<p>${esc(o.palette.story)}</p>` : ""}
        ${(o.mismatches || []).map(m => `<p>${esc(m.detail)}</p>`).join("")}
        ${(o.notes || []).map(n => `<p class="muted">${esc(n)}</p>`).join("")}<p class="muted">${esc(o.basis)}</p></section>`; }).join("");
      const notes = saved.filter(i => i.uncertain && i.uncertain.length).map(i => `<li><b>${esc(i.name)}</b>: ${esc(i.uncertain.join(" "))}</li>`).join("");
      main.innerHTML = `<header class="lk-bar"><a class="sm-circ" href="#/wardrobe" aria-label="Back to My Closet">‹</a><div class="lk-title"><h1>Extraction results</h1></div></header><div id="exres" role="status">${head}</div>${reads}${sec}
        ${fails.length ? `<section class="mod err" role="alert"><h3>Not saved</h3><ul>${fails.map(f => `<li>${esc(f)}</li>`).join("")}</ul></section>` : ""}
        ${notes ? `<section class="mod"><h3>Worth checking</h3><ul>${notes}</ul></section>` : ""}${steps}
        <div class="stack"><a class="btn primary" href="#/wardrobe">Open My Closet</a><button class="btn" id="exagain" type="button">${files.length ? "Try the failed photos again" : "Extract another outfit"}</button></div>`;
      $("#exagain").onclick = () => draw("");
    }
    draw("");
  };
  if (typeof pages !== "undefined") pages.extract = window.pageExtract;
})();
