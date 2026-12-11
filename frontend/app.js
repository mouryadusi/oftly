/* OFTLY frontend: dependency-free single-page app (hash routing). All user text goes through esc(). */
const OCC = ["casual", "college", "work", "party", "date", "formal", "travel", "wedding"];
const SEASONS = ["spring", "summer", "autumn", "winter"];
const STYLES = ["casual", "smart-casual", "formal", "sporty", "streetwear", "classic", "minimalist", "ethnic", "bohemian"];
const PATTERNS = ["solid", "striped", "checked", "floral", "printed", "textured", "other"];
const COLORS = ["black","white","grey","beige","cream","brown","tan","khaki","navy","blue","light blue","denim","green","olive","teal","red","burgundy","pink","orange","yellow","mustard","purple","silver","gold"];
const FORMAL = ["", "Very casual", "Casual", "Smart casual", "Dressy", "Formal"];
const $ = (s, r = document) => r.querySelector(s);
const main = $("#main");
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const cap = s => s ? s[0].toUpperCase() + s.slice(1) : "";
let CATS = [], PREFS = {};
let GEN = { list: [], seen: [], occ: "", dest: "", day: 0, msg: "", weather: null };

async function api(path, opts = {}) {
  const isForm = opts.body instanceof FormData, method = (opts.method || "GET").toUpperCase();
  const headers = { ...(opts.body && !isForm ? { "Content-Type": "application/json" } : {}), ...(method !== "GET" ? { "X-CSRF-Token": csrfToken() } : {}) };
  /* Creating an item or outfit carries an Idempotency-Key, so a retry after a dropped connection can never create a second copy. */
  const safeToRetry = method === "GET" || (method === "POST" && /^\/(items|outfits)$/.test(path.split("?")[0]));
  if (method === "POST" && safeToRetry && !isForm) headers["Idempotency-Key"] = (crypto.randomUUID ? crypto.randomUUID() : String(Date.now()) + Math.random().toString(36).slice(2)).replace(/[^A-Za-z0-9_-]/g, "");
  let r;
  /* Bounded retries with exponential backoff and jitter: at most 3 attempts, only on network failure, 502/503/504, or 429 with a short Retry-After. */
  for (let attempt = 1; ; attempt++) {
    const ctl = new AbortController(), kill = setTimeout(() => ctl.abort(), isForm ? 60000 : 25000);   /* nothing loads forever */
    let wait = 0;
    try {
      r = await fetch("/api" + path, { ...opts, method, headers, signal: ctl.signal, body: opts.body && !isForm ? JSON.stringify(opts.body) : opts.body, credentials: "same-origin" });
      if (!(safeToRetry && attempt < 3 && [429, 502, 503, 504].includes(r.status))) break;
      const ra = parseInt(r.headers.get("Retry-After") || "0", 10); if (r.status === 429 && ra > 5) break;
      wait = Math.max(ra * 1000, 400 * 2 ** (attempt - 1));
    } catch (e) {
      if (e && e.name === "AbortError") throw new Error("That took too long. Please try again.");
      if (!safeToRetry || attempt >= 3) throw new Error("Can’t reach OFTLY. Check your connection and try again.");
      wait = 400 * 2 ** (attempt - 1);
    } finally { clearTimeout(kill); }
    await new Promise(res => setTimeout(res, wait + Math.random() * 200));
  }
  if (r.ok && method !== "GET" && /^\/(items|categories)/.test(path)) { GEN.list = []; GEN.seen = []; }     /* the wardrobe changed: suggestions must be rebuilt */
  if (!r.ok) {
    let m = r.statusText, code = "";
    try { const j = await r.json(); code = j.code || ""; m = Array.isArray(j.detail) ? j.detail.map(d => `${(d.loc || []).slice(-1)[0] || ""} ${d.msg}`).join("; ") : (j.detail || m); } catch {}
    if (r.status === 401 && !path.startsWith("/auth/") && SESSION) { SESSION = null; window.OFTLY_OPEN && OFTLY_OPEN.clear(); document.body.dataset.auth = "out"; location.hash = "#/login?msg=expired"; }
    if (r.status === 404 && (!m || m === "Not Found")) m = `The server has no “${path.split("?")[0]}” service (HTTP 404). Reload the page; if this continues the server is running an older version than this page.`;
    if (r.status === 429) m = m || "Too many requests. Please wait a moment.";
    const err = new Error(m); err.status = r.status; err.code = code; throw err;
  }
  return r.status === 204 ? null : r.json();
}
let toastT;
function toast(msg) { const t = $("#toast"); t.textContent = msg; t.classList.add("show"); clearTimeout(toastT); toastT = setTimeout(() => t.classList.remove("show"), window.OFTLYA11y ? OFTLYA11y.toastMs() : 3200); }
const guard = fn => async (...a) => { try { await fn(...a); } catch (e) { toast(e.message); } };
const catLabel = id => (CATS.find(c => c.id === id) || {}).label || id;
const img = (i, cls = "") => i.image_url ? `<img loading="lazy" src="${esc(i.image_url)}" alt="${esc(i.name)}">` : `<div class="noimg"${i.primary_color && window.FX && FX.hex ? ` style="--tint:${esc(FX.hex(i.primary_color))}"` : ""}><span>${esc(i.category_label || "No photo")}</span></div>`;
const card = i => `<a class="card" href="#/item/${i.id}"><div class="ph">${img(i)}${i.favorite ? '<span class="fav" aria-label="Favourite">♥</span>' : ""}${i.is_demo ? '<span class="demo">Demo</span>' : ""}${i.status !== "available" ? `<span class="stat">${esc(i.status)}</span>` : ""}</div><div class="meta"><b>${esc(i.name)}</b><span>${esc(i.category_label)}${i.primary_color ? `, <i class="dot" style="background:${FX.hex(i.primary_color)}"></i>${esc(i.primary_color)}` : ""}</span></div></a>`;
const opts = (list, sel, blank) => (blank !== undefined ? `<option value="">${esc(blank)}</option>` : "") + list.map(v => `<option value="${esc(v)}" ${v === sel ? "selected" : ""}>${esc(cap(v))}</option>`).join("");
const checks = (name, list, sel = []) => `<div class="chips">${list.map(v => `<label class="chip"><input type="checkbox" name="${name}" value="${esc(v)}" ${sel.includes(v) ? "checked" : ""}>${esc(cap(v))}</label>`).join("")}</div>`;
const checked = (root, name) => [...root.querySelectorAll(`input[name=${name}]:checked`)].map(i => i.value);
const iso = d => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;

/* ---------- router ---------- */
const pages = { today: pageToday, wardrobe: pageWardrobe, item: pageItem, add: pageAdd, outfits: pageOutfits, outfit: pageOutfit, planner: pagePlanner, age: () => window.pageAge(), settings: pageSettings, ...AUTH_PAGES,
  help: () => pageInfo("help"), privacy: () => pageInfo("privacy"), terms: () => pageInfo("terms"), community: () => pageInfo("community"), app: () => pageInfo("app") };
async function route() {
  const [path, qs] = (location.hash.slice(1) || "/").split("?");
  const [name = "today", arg] = path.split("/").filter(Boolean);
  if (!SESSION && !PUBLIC_PAGES.includes(name)) { location.hash = name === "today" ? "#/welcome" : "#/login"; return; }
  if (SESSION && SESSION.age_needed && !["age", "privacy", "terms", "help", "settings"].includes(name)) { location.hash = "#/age"; return; }      /* one-time age confirmation */
  if (SESSION && ["login", "register", "forgot"].includes(name)) { location.hash = "#/"; return; }
  const TAB = { stand: "wardrobe", rack: "wardrobe", accessories: "wardrobe", hanger: "wardrobe", item: "wardrobe", add: "wardrobe", outfits: "profile", outfit: "profile", planner: "planner", diary: "planner", log: "today", discover: "today", look: "today", settings: "profile", ask: "style", looks: "style", complete: "style", faceoff: "style", refresh: "wardrobe", extract: "wardrobe", memory: "profile", collections: "profile", collection: "profile", learn: "profile", help: "profile", privacy: "profile", terms: "profile", community: "profile", app: "profile" }[name] || name;
  document.querySelectorAll("[data-nav]").forEach(a => { const on = a.dataset.nav === TAB; a.classList.toggle("on", on); if (on) a.setAttribute("aria-current", "page"); else a.removeAttribute("aria-current"); });
  main.setAttribute("aria-busy", "true"); main.innerHTML = '<div class="skeleton" role="status" aria-label="Loading"></div>';
  try { await (pages[name] || pageToday)(arg, Object.fromEntries(new URLSearchParams(qs || ""))); }
  catch (e) { main.innerHTML = `<div class="empty"><h2>That didn’t load</h2><p>${esc(e.message)}</p><a class="btn" href="#/">Back to today</a></div>`; }
  main.removeAttribute("aria-busy"); window.scrollTo(0, 0); if (route.n++) main.focus({ preventScroll: true }); FX.after(main);
  document.title = (main.querySelector("h1")?.textContent || "OFTLY").replace(/\s+/g, " ").trim().slice(0, 60) + ", OFTLY";
}
route.n = 0;
addEventListener("hashchange", route);
main.addEventListener("click", e => { const b = e.target.closest("[data-act]"); if (b) guard(ACTIONS[b.dataset.act])(b.dataset, b); });

/* ---------- modal ---------- */
function modal(html) { const d = $("#dlg"); d.innerHTML = html; d.showModal(); return d; }

/* ---------- outfit component ---------- */
const noteOf = (o, id) => ((o.style && o.style.pieces.find(p => p.id === id)) || {}).note || "";
const reasoning = o => { const s = o.style; if (!s) return ""; const adj = s.adjustments || {};
  return `<details class="how"><summary>Why this works for you</summary>
  <p><b>Intention.</b> ${esc(s.intention)}</p><p><b>Colour.</b> ${esc(s.colour_story)}</p><p>${esc(s.focal_point.text)}</p>
  <p><b>For today.</b></p><ul>${s.practical.map(t => `<li>${esc(t)}</li>`).join("")}</ul>
  <p><b>For you.</b></p><ul>${s.why_for_you.map(t => `<li>${esc(t)}</li>`).join("")}</ul>
  <p><b>Score factors.</b> ${s.factors.map(f => `${esc(f.label)} ${f.value}`).join(", ")}${s.weakest ? `, weakest: ${esc(s.weakest.label)} ${s.weakest.value}` : ""}${adj.learned ? `, learned from your feedback ${adj.learned > 0 ? "+" : ""}${adj.learned}` : ""}${adj.avoided_colour ? `, avoided colour ${adj.avoided_colour}` : ""}</p>
  <p class="muted"><small>OFTLY has no data on ${esc(s.not_assessed.join(" or "))}, so it doesn't comment on them.</small></p></details>`; };
const outfitCard = (o, i, alt = false, opt = {}) => `<article class="outfit ${alt ? "alt" : ""}" data-i="${i}">
  ${o.style ? `<h3 class="o-title">${esc(o.style.title)}</h3>` : ""}
  <div class="o-items">${o.items.map(it => `<div class="o-item"><a href="#/item/${it.id}"><div class="ph">${img(it)}</div></a><div class="o-meta"><span>${esc(it.name)}</span><button class="link" data-act="swap" data-i="${i}" data-id="${it.id}" aria-label="Swap ${esc(it.name)}">Swap</button></div><small class="note">${esc(noteOf(o, it.id))}</small></div>`).join("")}</div>
  <div class="o-foot"><div>${o.score != null ? `<span class="score">${Math.round(o.score)}</span><small> / 100 match</small>` : ""}<p class="why">${esc(o.style ? o.style.intention : (o.reason || ""))}</p>${reasoning(o)}</div>
  <div class="row">${opt.saved ? "" : `<button class="btn sm" data-act="reject" data-i="${i}">Not for me</button><button class="btn sm" data-act="save" data-i="${i}">Save</button><button class="btn sm primary" data-act="wearnew" data-i="${i}">Wear today</button>`}</div></div></article>`;

function ctxOf(o) { return { item_ids: o.item_ids, occasion: GEN.occ, destination: GEN.dest, day: GEN.day }; }
async function swapFlow(o, replaceId, ctx, onPick) {
  const { alternatives } = await api("/outfits/alternatives", { method: "POST", body: { ...ctx, replace_id: replaceId } });
  const old = o.items.find(i => i.id === replaceId);
  const d = modal(`<h3>Swap ${esc(old.name)}</h3><p class="muted">Only your available ${esc(old.category_label.toLowerCase())} are shown, best match first. The rest of the outfit stays the same.</p>
    ${alternatives.length ? `<div class="alts">${alternatives.map(a => `<button data-pick="${a.item.id}"><div class="ph">${img(a.item)}</div><div class="meta"><b>${esc(a.item.name)}</b><span>${Math.round(a.score)} / 100</span></div></button>`).join("")}</div>` : '<div class="empty"><p>No other available items of this type. Add more to your wardrobe.</p></div>'}
    <div class="row" style="margin-top:1rem"><button class="btn" data-close>Cancel</button></div>`);
  d.querySelector("[data-close]").onclick = () => d.close();
  d.querySelectorAll("[data-pick]").forEach(b => b.onclick = guard(async () => {
    const a = alternatives.find(x => x.item.id === +b.dataset.pick); d.close(); await onPick(a.item_ids);
  }));
}
const evaluate = (ids, ctx) => api("/outfits/evaluate", { method: "POST", body: { item_ids: ids, occasion: ctx.occasion, destination: ctx.destination || "", day: ctx.day || 0 } });

const ACTIONS = {
  async swap({ i, id }) {
    if (document.body.dataset.page === "outfit") { const o = OUTFIT; return swapFlow(o, +id, {item_ids: o.item_ids}, async ids => { OUTFIT = await api(`/outfits/${o.id}`, { method: "PATCH", body: { item_ids: ids } }); renderOutfit(); toast("Swapped and saved"); }); }
    const o = GEN.list[+i];
    await swapFlow(o, +id, ctxOf(o), async ids => { GEN.list[+i] = await evaluate(ids, GEN); renderGen(); });
  },
  async save({ i }) { const s = await api("/outfits", { method: "POST", body: { name: (GEN.list[+i].style || {}).title || "", item_ids: GEN.list[+i].item_ids, score: GEN.list[+i].score, reason: GEN.list[+i].reason } });
    await api("/feedback", { method: "POST", body: { item_ids: GEN.list[+i].item_ids, action: "like" } }); toast("Saved to Outfits"); const h = document.querySelector('.stage [data-act=save]'); if (h) h.setAttribute("aria-pressed", "true"); return s; },
  async reject({ i }) {
    const o = GEN.list[+i]; await api("/feedback", { method: "POST", body: { item_ids: o.item_ids, action: "reject" } });
    GEN.list.splice(+i, 1); GEN.list.length ? renderGen() : await generate();
  },
  async wearnew({ i }) { const o = GEN.list[+i]; const s = await api("/outfits", { method: "POST", body: { name: (o.style || {}).title || "", item_ids: o.item_ids, score: o.score, reason: o.reason } }); await api(`/outfits/${s.id}/wear`, { method: "POST", body: { date: iso(new Date()) } }); toast("Logged as worn today"); },
  async more() { await generate(); },
  why({ i }) { const o = GEN.list[+i], s = o.style; sheet(`<h2>Why this works</h2><p class="story">${esc(s.story || s.intention)}</p>${(s.why_for_you || []).length ? `<ul>${s.why_for_you.map(t => `<li>${esc(t)}</li>`).join("")}</ul>` : ""}${(s.practical || []).length ? `<h3>For today</h3><ul>${s.practical.map(t => `<li>${esc(t)}</li>`).join("")}</ul>` : ""}<p class="muted"><small>OFTLY has no data on ${esc(s.not_assessed.join(" or "))}, so it doesn't comment on them.</small></p><div class="row"><button class="btn primary" data-close>Close</button></div>`).querySelector("[data-close]").onclick = closeSheet; },
  promote({ i }) { const k = +i; [GEN.list[0], GEN.list[k]] = [GEN.list[k], GEN.list[0]]; renderGen(); $("#gen").scrollIntoView({ behavior: FX.motionOff() ? "auto" : "smooth", block: "start" }); },
  async wxon() { PREFS = await api("/preferences", { method: "PUT", body: { use_weather: true } }); GEN.seen = []; toast("Weather on. Only place names are sent to Open-Meteo."); await generate(); },
  async demo() { toast("Creating your demo wardrobe. This takes about ten seconds…"); await api("/demo", { method: "POST" }); await api("/preferences", { method: "PUT", body: { onboarded: true } }); PREFS.onboarded = true; toast("Demo wardrobe loaded"); location.hash = "#/"; route(); },
};

/* ---------- Today ---------- */
const RECENT = () => { try { return JSON.parse(localStorage.getItem("oftly.dests") || "[]"); } catch { return []; } };
const remember = d => { if (!d) return; const l = [d, ...RECENT().filter(x => x.toLowerCase() !== d.toLowerCase())].slice(0, 6); try { localStorage.setItem("oftly.dests", JSON.stringify(l)); } catch { /* storage blocked: fine */ } };
async function generate(retry) {
  const el = $("#gen"); if (el) el.setAttribute("aria-busy", "true");
  const p = new URLSearchParams({ count: 4, seed: Math.floor(Math.random() * 1e9), occasion: GEN.occ, destination: GEN.dest, day: GEN.day });
  if (GEN.seen.length && !retry) p.set("exclude", GEN.seen.join(";"));
  if (GEN.anchor) p.set("anchor", GEN.anchor);
  if (GEN.colour) p.set("colour", GEN.colour);
  if (GEN.style) p.set("style", GEN.style);
  let r;
  try { r = await api("/outfits/generate?" + p); }
  catch (e) { GEN.list = []; GEN.error = e.message; renderGen(); if (el) el.removeAttribute("aria-busy"); return; }
  GEN.error = ""; GEN.mode = r.mode || "engine"; GEN.ideas = r.inspiration || [];
  if (!r.outfits.length && GEN.seen.length && !retry && GEN.mode === "inspiration") { GEN.seen = []; return generate(true); }
  GEN.list = r.outfits; GEN.msg = r.message; GEN.diag = r.diagnosis || null; GEN.weather = r.weather; GEN.place = r.destination; r.outfits.forEach(o => GEN.seen.push(o.signature));
  renderGen(); renderWx(); anchorBanner(); if (el) el.removeAttribute("aria-busy");
}
/* "Style around this piece": shown above the outfits while an anchor garment is chosen; one button returns to everything */
function anchorBanner() {
  const el = $("#gen"); if (!el || !GEN.anchor) return;
  const b = document.createElement("div"); b.className = "anchor-bar"; b.setAttribute("role", "status");
  b.innerHTML = `<span>Styled around <b>${esc(GEN.anchorName || "this piece")}</b></span><button class="btn sm ghost" type="button" id="anchorx">Show all outfits</button>`;
  el.prepend(b); $("#anchorx").onclick = () => { GEN.anchor = null; GEN.anchorName = ""; GEN.seen = []; generate(); };
}
const plain = o => `${o.style.title}\n${o.items.map(i => "- " + i.name).join("\n")}\n${o.style.intention}\nMatch score: ${Math.round(o.score)}/100 (OFTLY)`;
const slideHTML = (id, label, slides) => `<div class="carousel" role="region" aria-roledescription="carousel" aria-label="${esc(label)}"><div class="track" tabindex="0" id="${id}">${slides.map(x => `<div class="slide">${x}</div>`).join("")}</div>
  <div class="car-ui"><button class="arrow" data-dir="-1" aria-label="Previous" aria-controls="${id}">←</button><div class="prog" aria-hidden="true"><i></i></div><button class="arrow" data-dir="1" aria-label="Next" aria-controls="${id}">→</button></div></div>`;
function stage(o) {
  try { window.OFTLY_OPEN && OFTLY_OPEN.save(o.items.map(i => ({ c: FX.hex(i.primary_color || ""), l: i.category_label || catLabel(i.category) })), PREFS.preferred_name); } catch { /* the opening just falls back to its generic composition */ }
  const s = o.style, n = o.items.length, cols = [...new Set(o.items.map(i => i.primary_color).filter(Boolean))].slice(0, 5), w = GEN.weather;
  const occ = GEN.occ || (o.items[0] && o.items[0].occasions && o.items[0].occasions[0]) || "everyday", form = Math.round(o.items.reduce((a, i) => a + (i.formality || 3), 0) / n);
  const wx = w && w.available ? `${Math.round(w.temp_c)}°, ${({ winter: "cold", autumn: "cool", spring: "mild", summer: "hot" })[w.band]}. ${(s.practical || []).find(t => /warm|cool|rain|layer|breath|light|heat|cold|umbrella/i.test(t)) || "This look suits the day."}` : "";
  const sug = (o.suggested_additions || []).map(a => `<figure class="piece sug"><div class="ph sugph" role="img" aria-label="Suggested, not in your wardrobe: ${esc(a.label)}">${OFTLY_CATS.icon(a.slot === "shoes" ? "shoes" : a.slot === "bottom" ? "pants" : "shirts")}</div><figcaption><span><b>${esc(cap(a.label))}</b><small class="note"><em>Suggested, not in your wardrobe.</em> ${esc(a.reason)}</small></span><a class="btn sm ghost" href="#/add">Add one</a></figcaption></figure>`).join("");
  return `<div class="stage"><div class="collage n${n + (o.suggested_additions || []).length >= 4 ? 4 : 3}">${o.items.map(it => `<figure class="piece"><a class="ph" href="#/item/${it.id}">${img(it)}</a>
    <figcaption><span><b>${esc(it.name)}</b><small class="note">${esc(noteOf(o, it.id))}</small></span><button class="btn sm ghost" data-act="swap" data-i="0" data-id="${it.id}" aria-label="Replace ${esc(it.name)}">Replace</button></figcaption></figure>`).join("")}${sug}</div>
  <div class="look-panel" data-ref="${esc(o.signature)}"><h2 class="look-title">${esc(s.title)}</h2>
    <div class="look-meta"><span class="pill">${esc(cap(occ))}</span><span class="pill">${esc(FORMAL[form] || "Smart casual")}</span><span class="pill"><span class="swatches" aria-hidden="true">${cols.map(c => `<i style="background:${FX.hex(c)}"></i>`).join("")}</span> ${esc(cols.join(", ") || "Colours not set")}</span></div>
    ${o.complete === false ? `<p class="incomplete"><b>Built from what you own.</b> Missing: ${esc(o.missing.join(", "))}. The dashed pieces are ideas only.</p>` : ""}<p class="story">${esc(s.story || s.intention)}</p>${wx ? `<p class="wx-line">${esc(wx)}</p>` : ""}
    ${o.intelligence_note ? `<p class="why vey"><b>Second opinion</b> ${esc(o.intelligence_note)} <small class="muted">Adjusted by the optional intelligence service.</small></p>` : ""}
    <div class="look-actions"><button class="btn primary" data-act="wearnew" data-i="0">Wear this</button><button class="btn heart" data-act="save" data-i="0" aria-pressed="false" aria-label="Save this look">${HEART}<span>Save</span></button><button class="btn" data-act="more">Shuffle</button><button class="btn ghost" data-act="reject" data-i="0">Not for me</button></div>
    <button class="sheet-link" data-act="why" data-i="0">Why this works</button>
  </div></div>`;
}
const altSlide = (o, i) => `<article class="altcard"><div class="minigrid">${o.items.slice(0, 3).map(it => `<div class="ph">${img(it)}</div>`).join("")}</div>
  <div><h3>${esc(o.style.title)}</h3></div><p>${esc(o.style.colour_story)}</p>
  <div class="row between"><span></span><button class="btn sm primary" data-act="promote" data-i="${i}">Make it my look</button></div>
  <div class="row"><button class="btn sm ghost" data-act="save" data-i="${i}">Save</button><button class="btn sm ghost" data-act="reject" data-i="${i}">Not for me</button></div></article>`;
function renderGen() {
  const el = $("#gen"); if (!el) return;
  if (!GEN.list.length && GEN.error) { el.innerHTML = `<div class="empty"><h3>Couldn’t build your outfits</h3><p>${esc(GEN.error)}</p><div class="row" style="justify-content:center"><button class="btn primary" data-act="more">Try again</button><a class="btn" href="#/wardrobe">Open wardrobe</a></div></div>`; return; }
  if (!GEN.list.length && GEN.ideas && GEN.ideas.length) {
    el.innerHTML = `<div class="sect-head"><div><h2>Ideas to <em>start with</em></h2></div></div><p class="muted"><em>You already have great style. OFTLY helps you see it differently.</em> ${esc(GEN.msg || "Add a top, a bottom or a dress and OFTLY will style what you own.")} These are sample looks: nothing below is in your wardrobe.</p>
      <div class="ideas">${GEN.ideas.map((x, k) => `<article class="idea v${k % 3}"><h3>${esc(x.title)}</h3><p>${esc(x.about)}</p><p class="swatches-row" aria-label="Palette: ${esc(x.palette.join(", "))}">${x.palette.map(c => `<i style="background:${FX.hex(c)}" title="${esc(c)}"></i>`).join("")}</p><ul>${x.pieces.map(t => `<li>${esc(cap(t))} <small class="muted">suggested</small></li>`).join("")}</ul></article>`).join("")}</div>
      <div class="row" style="justify-content:center;margin-top:1rem"><a class="btn primary" href="#/add">Add a piece</a></div>`; FX.after(el); return;
  }
  if (!GEN.list.length) {
    const d = GEN.diag, blocked = d && d.code !== "ok", steps = blocked ? d.next_steps || [] : [];
    const head = !d ? "No outfit to suggest yet" : d.code === "none_available" ? "Everything is resting" : blocked ? "Nearly there: a few pieces are missing" : "You’ve seen every outfit for now";
    const mine = blocked ? `<p class="muted">Available now: ${Object.entries(d.counts).filter(([, n]) => n).map(([k, n]) => `${n} ${esc(k)}`).join(", ") || "nothing"}.</p>` : "";
    el.innerHTML = `<div class="empty"><h3>${head}</h3><p>${esc(GEN.msg || (d && d.message) || "OFTLY has no outfit to suggest right now.")}</p>${mine}${steps.length ? `<ul class="muted" style="text-align:left;display:inline-block">${steps.map(t => `<li>${esc(t)}</li>`).join("")}</ul>` : ""}<div class="row" style="justify-content:center"><a class="btn primary" href="#/add">Add an item</a><a class="btn" href="#/wardrobe">Open wardrobe</a></div></div>`; return; }
  el.innerHTML = `<div class="sect-head"><div><h2>Dressed for <em>${esc(GEN.place || "today")}</em></h2></div></div><div class="reveal">${stage(GEN.list[0])}</div>
  ${GEN.list.length > 1 ? `<div class="sect-head deco"><div><h2>More ways to <em>wear it</em></h2></div></div><div class="reveal deco">${slideHTML("alts", "Alternative outfits", GEN.list.slice(1).map((o, k) => altSlide(o, k + 1)))}</div>` : ""}
  ${GEN.msg ? `<p class="muted">${esc(GEN.msg)}</p>` : ""}`;
  FX.after(el);
}
function renderWx() {
  const el = $("#wxcard"); if (!el) return; const w = GEN.weather;
  const bar = (l, v, max, unit) => `<div class="gauge"><span class="cap">${l}</span><b>${v == null ? "n/a" : Math.round(v) + unit}</b><span class="gbar" aria-hidden="true"><i style="--v:${v == null ? 0 : Math.min(100, v / max * 100)}%"></i></span></div>`;
  if (!PREFS.use_weather) el.innerHTML = `<div class="wx-off"><h2>Plan around the forecast</h2><p>Turn weather on and OFTLY styles for the temperature, rain, humidity and wind at your destination. Only the place name is sent to Open-Meteo. Nothing is guessed while it’s off.</p><button class="btn primary" data-act="wxon">Turn on weather</button></div>`;
  else if (w && w.available) { const d = new Date(w.date + "T12:00"); el.innerHTML = `<div class="where"><span class="cap">${esc(w.city)}${w.country ? ", " + esc(w.country) : ""}, ${GEN.day ? d.toLocaleDateString(undefined, { weekday: "long" }) : "now"}</span><span class="tech">${esc(w.source)}</span></div>
    <div class="row between" style="align-items:flex-end"><span class="num temp"><span data-count="${w.temp_c}" data-dec="0">${Math.round(w.temp_c)}</span>°</span><span class="cap">${{ winter: "Cold", autumn: "Cool", spring: "Mild", summer: "Hot" }[w.band]}${w.temp_min != null ? `, ${Math.round(w.temp_min)}–${Math.round(w.temp_max)}°` : ""}</span></div>
    <div class="gauges">${bar("Rain", w.rain_chance, 100, "%")}${bar("Humidity", w.humidity, 100, "%")}${bar("Wind", w.wind_kph, 60, " km/h")}</div>`; }
  else el.innerHTML = `<div class="wx-off"><h2>No forecast right now</h2><p>${esc((w && w.reason) || (GEN.place ? "Weather is unavailable." : "Add a destination, or set a home city in Settings."))} Styling continues without it, and OFTLY won’t guess.</p></div>`;
  FX.after(el);
}
async function pageToday() {
  document.body.dataset.page = "today";
  const [sum, recent, saved] = await Promise.all([api("/summary"), api("/items?sort=recent&page_size=8"), api("/outfits")]);
  if (!PREFS.walkthrough_done) { location.hash = "#/start"; return; }
  const now = new Date();
  const hero = `<section class="mag-hero"><h1 class="display">${greeting(now, PREFS.preferred_name)}</h1><p class="tagline" aria-label="${esc(dayLine(now))}"><span aria-hidden="true">${words(dayLine(now))}</span></p></section>${styleMeBlock()}<h2 class="sm-sec" id="today-pick">Today’s pick</h2>`;
  if (!sum.total) {                       /* empty wardrobe: still show useful sample styling, clearly marked as not owned */
    main.innerHTML = hero + `<div class="empty slim"><h3>Your wardrobe is empty</h3><p>Add a few pieces and OFTLY starts styling what you own. Until then, here is some inspiration.</p><div class="row" style="justify-content:center"><a class="btn primary" href="#/add">Add your first item</a>${CFG.demo_enabled ? '<button class="btn" data-act="demo">Load sample items (testing only)</button>' : ""}</div></div><div id="gen" aria-live="polite"></div>`;
    GEN.list = []; await generate(); return;
  }
  if (!GEN.init) { GEN.occ = PREFS.default_occasion || ""; GEN.init = true; }
  /* insights and the editorial rails are extras: if one fails, Today still shows the outfits (the failure is logged, never hidden behind sample content) */
  const soft = (path, fallback) => api(path).catch(e => { console.warn("OFTLY: optional Today module failed:", path, e.message); return fallback; });
  const [ins, ed] = await Promise.all([soft("/insights", { total: sum.total, worn_30d: 0, dormant_60d: 0, never_worn: 0, cost_per_wear: [], colours: [], gaps: [], duplicates: [] }), soft("/editorial", { versatile: [], colours_to_try: [], one_piece_ways: null, week_edit: [] })]);
  const tot = Math.max(1, ins.total), pct = Math.round(ins.worn_30d / tot * 100);
  const miniOutfit = o => `<div class="card"><div class="ph">${img(o.items[0] || {})}</div><div class="meta"><b>${o.items.map(i => esc(i.name)).slice(0, 2).join(" + ")}</b><span>${o.items.length} pieces</span></div></div>`;
  main.innerHTML = `${hero}
  <form class="row askrow" id="askbox" role="search"><label class="sr" style="flex:1"><span class="cap">Ask for a look</span><input id="askbar" maxlength="300" placeholder="Ask for a look: “style my white shirt for work”" style="width:100%"></label><button class="btn" type="submit">Ask</button></form>
  <div class="row planrow"><button class="btn quiet" type="button" id="openplan">Plan for a place, day or occasion </button></div>
  <aside class="wx-strip" id="wxcard" aria-live="polite"><div class="sk" style="min-height:56px"></div></aside>
  <div id="gen" aria-live="polite"></div>
  ${ed.versatile.length ? `<section class="mod" aria-labelledby="m1"><h2 id="m1">Your most versatile pieces</h2><p class="muted">Each of these pairs well with several other things you own.</p><div class="rail">${ed.versatile.map(v => `<a class="card" href="#/item/${v.id}"><div class="ph">${img(v)}</div><div class="meta"><b>${esc(v.name)}</b><span>${esc(v.note)}</span></div></a>`).join("")}</div></section>` : ""}
  ${ed.colours_to_try.length ? `<section class="mod" aria-labelledby="m2"><h2 id="m2">Colours to try</h2><p class="muted">Ideas based on what you own. These are not items in your wardrobe.</p><div class="rail">${ed.colours_to_try.map(c => `<div class="swatch-card"><div class="big" style="background:${FX.hex(c.colour)}"></div><b>${esc(cap(c.colour))}</b><small class="muted">${esc(c.note)}</small></div>`).join("")}</div></section>` : ""}
  ${ed.one_piece_ways ? `<section class="mod" aria-labelledby="m3"><h2 id="m3">Three ways to wear your ${esc(ed.one_piece_ways.item.name)}</h2><div class="ways">${ed.one_piece_ways.ways.map(w => `<div class="way"><div class="minigrid">${w.items.slice(0, 4).map(x => `<div class="ph">${img(x)}</div>`).join("")}</div><b>${esc(w.style.title)}</b><small class="muted">${esc(w.style.colour_story)}</small></div>`).join("")}</div></section>` : ""}
  ${ed.week_edit.length > 1 ? `<section class="mod" aria-labelledby="m4"><h2 id="m4">This week’s edit</h2><p class="muted">Distinct outfits from your own wardrobe, ready to plan.</p><div class="rail">${ed.week_edit.map(miniOutfit).join("")}</div></section>` : ""}
  <section class="mod" aria-labelledby="m5"><div class="sect-head"><div><h2 id="m5">Your wardrobe, measured</h2></div><a class="btn sm" href="#/wardrobe">Open wardrobe</a></div>
  <div class="tiles">
    <div class="tile t4 keep"><span class="cap">Worn this month</span><div class="ring" style="--p:${pct}"><svg viewBox="0 0 104 104" aria-hidden="true"><circle class="bg" cx="52" cy="52" r="46"/><circle class="fg" cx="52" cy="52" r="46"/></svg><span class="num" aria-hidden="true">${pct}%</span></div><p class="muted" style="margin:0">${ins.worn_30d} of ${ins.total} pieces in the last 30 days</p></div>
    <div class="tile t4 keep"><span class="cap">Resting</span><span class="num">${ins.dormant_60d}</span><p class="muted" style="margin:0">pieces not worn in 60+ days. ${ins.never_worn} never worn.</p><a class="link" href="#/wardrobe?unworn_days=60">Show them</a></div>
    <div class="tile t4"><span class="cap">Best value per wear</span>${ins.cost_per_wear.length ? `<ul class="cpw">${ins.cost_per_wear.map(c => `<li><a href="#/item/${c.id}">${esc(c.name)}</a><b>${c.per_wear}</b></li>`).join("")}</ul>` : '<p class="muted">Add prices and wear history to see cost per wear.</p>'}</div>
    ${(ins.colours || []).length ? (() => { const cs = ins.colours, sum = cs.reduce((a, c) => a + c[1], 0) || 1; return `<div class="tile t12 palette-tile"><span class="cap">Your palette</span>
      <div class="palbar" role="img" aria-label="Colour share of your wardrobe: ${esc(cs.map(c => `${c[0]} ${c[1]}`).join(", "))}">${cs.map(c => `<i style="flex:${c[1]};background:${FX.hex(c[0])}"></i>`).join("")}</div>
      <ul class="pal-legend">${cs.map(c => `<li><span class="sw" style="background:${FX.hex(c[0])}" aria-hidden="true"></span>${esc(c[0])} <b>${c[1]}</b></li>`).join("")}</ul>
      ${ins.neutral_share != null ? `<p class="muted" style="margin:0">${Math.round(ins.neutral_share * 100)}% of your coloured pieces are neutrals, counted from the colours you entered.</p>` : ""}</div>`; })() : ""}
    ${(ins.gaps && ins.gaps.length) || (ins.duplicates && ins.duplicates.length) ? `<div class="tile t12"><span class="cap">Worth a look</span>${(ins.gaps || []).length ? `<ul class="gaps">${ins.gaps.map(g => `<li data-sev="${esc(g.severity)}">${esc(g.message)}</li>`).join("")}</ul>` : ""}${(ins.duplicates || []).length ? `<p class="muted" style="margin:.8rem 0 .2rem">Possible duplicates (you decide):</p><ul class="gaps">${ins.duplicates.map(d => `<li>${d.item_ids.map((id, k) => `<a href="#/item/${id}">${esc(d.names[k])}</a>`).join(" and ")} <small class="muted">· ${esc(d.reason)}</small></li>`).join("")}</ul>` : ""}</div>` : ""}
  </div></section>`;
  const days = Array.from({ length: 7 }, (_, k) => k === 0 ? "Today" : k === 1 ? "Tomorrow" : new Date(Date.now() + k * 864e5).toLocaleDateString(undefined, { weekday: "long" }));
  const apply = () => { GEN.seen = []; closeSheet(); return guard(generate)(); };
  $("#askbox").onsubmit = e => { e.preventDefault(); const v = $("#askbar").value.trim(); if (v) location.hash = `#/ask?q=${encodeURIComponent(v)}`; };
  $("#openplan").onclick = () => {
    const d = sheet(`<h2>Plan a look</h2><form id="plan" class="f"><label>Destination<input id="dest" list="dests" maxlength="80" autocomplete="off" placeholder="${esc(PREFS.city || "City or place")}" value="${esc(GEN.dest)}"></label>
      <label>When<select id="day">${days.map((x, k) => `<option value="${k}" ${GEN.day === k ? "selected" : ""}>${esc(x)}</option>`).join("")}</select></label><datalist id="dests">${RECENT().map(x => `<option value="${esc(x)}">`).join("")}</datalist>
      <div class="wide seg" role="group" aria-label="Occasion">${["", ...OCC].map(o => `<button type="button" data-occ="${o}" aria-pressed="${GEN.occ === o}">${o ? cap(o) : "Any occasion"}</button>`).join("")}</div>
      <div class="wide row"><button class="btn primary" type="submit">Style me</button>${PREFS.city ? `<button type="button" class="btn ghost" id="home">Use ${esc(PREFS.city)}</button>` : ""}<button type="button" class="btn ghost" data-close>Cancel</button></div></form>`);
    d.querySelector("[data-close]").onclick = closeSheet;
    d.querySelector("#plan").onsubmit = e => { e.preventDefault(); GEN.dest = $("#dest").value.trim(); GEN.day = +$("#day").value; remember(GEN.dest); apply(); };
    d.querySelector("#home")?.addEventListener("click", () => { GEN.dest = ""; GEN.day = +$("#day").value; apply(); });
    d.querySelector(".seg").onclick = e => { const b = e.target.closest("[data-occ]"); if (!b) return; GEN.occ = b.dataset.occ; d.querySelectorAll("[data-occ]").forEach(x => x.setAttribute("aria-pressed", x === b)); };
  };
  FX.after(main); renderWx(); if (GEN.list.length) renderGen(); else await generate();
}
const greeting = (d, name) => { const h = d.getHours(), p = h >= 5 && h < 12 ? "Good morning" : h >= 12 && h < 17 ? "Good afternoon" : "Good evening";
  return name ? `${p}, <em>${esc(name)}.</em>` : `${p.split(" ")[0]} <em>${p.split(" ")[1]}.</em>`; };
/* The hero line follows the time of day. Each is a short, original statement of OFTLY's idea: compose from what you already own. */
const DAY_LINES = { morning: "Already yours. Newly composed.", afternoon: "Edit your closet, not your budget.", evening: "Quiet confidence, composed from what you own.", night: "Tomorrow, already decided." };
const dayLine = d => { const h = d.getHours(); return DAY_LINES[h >= 5 && h < 12 ? "morning" : h >= 12 && h < 17 ? "afternoon" : h >= 17 && h < 22 ? "evening" : "night"]; };
const words = t => t.split(" ").map((w, i) => `<span class="w" style="--i:${i}"><span>${esc(w)}</span></span>`).join(" ");

/* ---------- Welcome ---------- */

/* ---------- Wardrobe ---------- */
const gcard = i => `<a class="gcard" href="#/item/${i.id}" aria-label="${esc(i.name)}${i.favorite ? ", favourite" : ""}${i.status !== "available" ? ", " + esc(i.status) : ""}">${img(i)}${i.favorite ? '<span class="gfav" aria-hidden="true">♥</span>' : ""}${i.status !== "available" ? `<span class="gstat">${esc(i.status)}</span>` : ""}</a>`;
const GROUPS = [["tops", "Tops", "shirts,tshirts,tops_blouses"], ["bottoms", "Bottoms", "pants,jeans_shorts,skirts"], ["dresses", "Dresses", "dresses"], ["outer", "Jackets & coats", "jackets,coats"], ["traditional", "Traditional & other", "traditional,other_clothing"], ["shoes", "Shoes", "shoes"], ["bags", "Bags", "bags"], ["accessories", "Accessories", "accessories"]];
const groupOf = cat => { if (!cat) return ""; const g = GROUPS.find(x => x[2] === cat || x[2].split(",").includes(OFTLY_CATS.topOf(cat)) || x[2].split(",").includes(cat)); return g ? g[0] : ""; };
const mcard = (i, k) => `<a class="mcard card" href="#/item/${i.id}"><div class="ph" style="--ar:${["4/5", "1/1", "3/4", "4/5", "5/6"][k % 5]}">${img(i)}${i.favorite ? `<span class="fav" aria-label="Favourite">♥</span>` : ""}${i.is_demo ? '<span class="demo">Demo</span>' : ""}${i.status !== "available" ? `<span class="stat">${esc(i.status)}</span>` : ""}</div><div class="meta"><b>${esc(i.name)}</b><span>${esc(i.category_label)}${i.primary_color ? `, ${esc(i.primary_color)}` : ""}</span></div></a>`;
async function pageWardrobe(_, q) {
  document.body.dataset.page = "wardrobe";
  const f = { q: "", category: "", color: "", brand: "", style: "", occasion: "", season: "", favorite: "", status: "", sort: "recent", unworn_days: "", palette: "", min_formality: "", page: 1, ...q };
  const FK = ["color", "brand", "style", "occasion", "favorite", "status", "unworn_days", "min_formality", "palette"];
  const fac = await api("/facets");
  const nOn = () => FK.filter(k => f[k] !== "").length + (f.sort !== "recent" ? 1 : 0);
  let draw = async () => {
    const p = new URLSearchParams(Object.entries(f).filter(([, v]) => v !== "" && v !== false));
    const r = await api("/items?" + p);
    $("#res").innerHTML = r.items.length ? `<div class="gal3">${r.items.map(gcard).join("")}</div><div class="pager"><button class="btn sm" id="pv" ${r.page <= 1 ? "disabled" : ""}>Previous</button><span class="muted">Page ${r.page} of ${r.pages}, ${r.total} items</span><button class="btn sm" id="nx" ${r.page >= r.pages ? "disabled" : ""}>Next</button></div>`
      : `<div class="empty"><svg class="art" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1" aria-hidden="true"><path d="M9 4l3 2 3-2 5 3-2 4-2-1v10H8V10l-2 1-2-4z"/></svg><h3>No items match</h3><p>Try removing a filter, or add something new.</p><a class="btn" href="#/add">Add an item</a></div>`;
    if (r.items.length) { $("#pv").onclick = () => { f.page--; draw(); scrollTo(0, 0); }; $("#nx").onclick = () => { f.page++; draw(); scrollTo(0, 0); }; }
    $("#fcount").textContent = nOn() ? `Filters (${nOn()})` : "Filters";
  };
  const grp = groupOf(f.category), gdef = GROUPS.find(x => x[0] === grp), subs = gdef ? gdef[2].split(",").length > 1 || grp === "accessories" : false;
  main.innerHTML = `<div class="row between closet-head"><h1>My Closet</h1><div class="row" style="gap:.5rem"><button class="sm-circ" id="wsearch" type="button" aria-label="Search your closet" aria-expanded="${f.q ? "true" : "false"}"><svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" aria-hidden="true"><circle cx="11" cy="11" r="6.5"/><path d="M16 16l4 4"/></svg></button><a class="sm-circ" href="#/add" aria-label="Add an item"><svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" aria-hidden="true"><path d="M12 5v14M5 12h14"/></svg></a></div></div>
  <div class="stickybar"><div class="row" style="flex-wrap:nowrap" id="wsrow" ${f.q ? "" : "hidden"}><label class="sr" style="flex:1"><span class="cap">Search</span><input name="q" id="wq" value="${esc(f.q)}" placeholder="Search name or brand" aria-label="Search your closet" style="width:100%"></label><button class="btn" id="fbtn" type="button"><span id="fcount">Filters</span></button></div>
  <div class="hchips" role="group" aria-label="Categories" style="margin-top:.6rem"><a class="chip ${f.category ? "" : "on"}" href="#/wardrobe">All</a>${GROUPS.map(([k, l, ids]) => `<a class="chip ${grp === k ? "on" : ""}" href="#/wardrobe?category=${ids}">${l}</a>`).join("")}</div>
  ${subs ? `<div class="hchips" role="group" aria-label="${esc(gdef[1])} types" style="margin-top:.4rem">${(grp === "accessories" ? ["accessories", ...CATS.filter(c => c.parent).map(c => c.id)] : gdef[2].split(",")).map(id => `<a class="chip catchip ${f.category === id ? "on" : ""}" href="#/wardrobe?category=${id}">${OFTLY_CATS.icon(id, "sm")}${id === "accessories" ? "All accessories" : esc(catLabel(id))}</a>`).join("")}</div>` : ""}</div><div id="res"></div>`;
  $("#wsearch").onclick = () => { const r = $("#wsrow"); r.hidden = !r.hidden; $("#wsearch").setAttribute("aria-expanded", String(!r.hidden)); if (!r.hidden) $("#wq").focus(); };
  $("#fbtn").onclick = () => {
    const sel = (n, l, list, blank = "Any") => `<label>${l}<select name="${n}">${opts(list, f[n], blank)}</select></label>`;
    const d = sheet(`<h2>Filters</h2><form class="f" id="flt">
      ${sel("color", "Colour", fac.colors)}<label>Brand<input name="brand" list="brands" value="${esc(f.brand)}"></label><datalist id="brands">${fac.brands.map(b => `<option value="${esc(b)}">`).join("")}</datalist>
      ${sel("occasion", "Occasion", OCC)}${sel("style", "Style", STYLES)}
      <label>Formality<select name="min_formality"><option value="">Any</option><option value="4" ${f.min_formality === "4" ? "selected" : ""}>Dressy or formal</option></select></label>
      <label>Show<select name="favorite"><option value="">Everything</option><option value="true" ${f.favorite === "true" ? "selected" : ""}>Favourites only</option></select></label>
      <label>Worn<select name="unworn_days"><option value="">Any</option><option value="30" ${f.unworn_days === "30" ? "selected" : ""}>Not worn in 30 days</option><option value="60" ${f.unworn_days === "60" ? "selected" : ""}>Not worn in 60 days</option></select></label>
      ${sel("status", "Status", ["available", "laundry", "retired"])}
      <label>Sort<select name="sort"><option value="recent">Recently added</option><option value="name" ${f.sort === "name" ? "selected" : ""}>Name</option><option value="most_worn" ${f.sort === "most_worn" ? "selected" : ""}>Most worn</option><option value="least_worn" ${f.sort === "least_worn" ? "selected" : ""}>Least worn</option></select></label>
      <div class="wide row"><button class="btn primary" type="submit">Show items</button><button class="btn ghost" type="button" id="fclear">Clear all</button></div></form>`);
    d.querySelector("#flt").onsubmit = e => { e.preventDefault(); [...d.querySelectorAll("#flt select,#flt input")].forEach(x => { if (x.name) f[x.name] = x.value; }); f.page = 1; closeSheet(); guard(draw)(); };
    d.querySelector("#fclear").onclick = () => { FK.forEach(k => f[k] = ""); f.sort = "recent"; f.page = 1; closeSheet(); guard(draw)(); };
  };
  let t; $("#wq").addEventListener("input", e => { f.q = e.target.value; f.page = 1; clearTimeout(t); t = setTimeout(guard(draw), 250); });
  await draw();
}

/* ---------- Item form (add + edit) ---------- */
function itemForm(it = {}) {
  return `<form class="f" id="form">
  <div class="wide photo"><div><div class="ph" id="prev">${it.image_url ? `<img src="${esc(it.image_url)}" alt="">` : '<div class="noimg">No photo yet</div>'}</div></div>
    <div><p class="muted" style="margin-top:0">Photo: JPEG, PNG, WebP or HEIC. Large photos are resized on your device first.</p><div class="row"><label class="btn sm">Upload photo<input type="file" id="file" accept="image/*" hidden></label><label class="btn sm">Take photo<input type="file" id="cam" accept="image/*" capture="environment" hidden></label></div>
    <p id="detect" class="muted" role="status" aria-live="polite"></p><p id="recog" class="muted" role="status" aria-live="polite"></p></div></div>
  ${it.id ? "" : `<div class="wide"><label>Import from a product link (optional)<span class="row"><input id="url" style="flex:1" placeholder="https://…"><button type="button" class="btn sm" id="imp">Fetch details</button></span></label><small id="impmsg" role="status" aria-live="polite">Some shops block automatic import. If it fails, fill in the details yourself. Details you have already typed are never overwritten.</small><div id="impres" class="impres" role="status" aria-live="polite"></div></div>`}
  <label>Item name *<input name="name" required maxlength="120" value="${esc(it.name)}"></label>
  <div class="wide">${OFTLY_CATS.picker(it.category)}</div>
  <details class="wide more" ${it.id ? "open" : ""}><summary>More details <small>(optional)</small></summary><div class="f inner">
  <label>Subcategory<input name="subcategory" value="${esc(it.subcategory)}" placeholder="e.g. Oxford, hoodie"></label>
  <label>Primary colour<input name="primary_color" list="colors" value="${esc(it.primary_color)}"></label><datalist id="colors">${COLORS.map(c => `<option value="${c}">`).join("")}</datalist>
  <label>Other colours (comma separated)<input name="secondary_colors" value="${esc((it.secondary_colors || []).join(", "))}"></label>
  <label>Pattern<select name="pattern">${opts(PATTERNS, it.pattern || "solid")}</select></label>
  <label>Brand<input name="brand" value="${esc(it.brand)}"></label><label>Fabric<input name="material" maxlength="60" placeholder="e.g. 100% cotton" value="${esc(it.material)}"></label><label>Price<input name="price" type="number" min="0" step="0.01" value="${it.price ?? ""}"></label>
  <label>Product URL<input name="product_url" type="url" value="${esc(it.product_url)}"></label>
  <label>Style<select name="style">${opts(STYLES, it.style, "Not set")}</select></label>
  <label>Formality <output id="fo">${FORMAL[it.formality || 3]}</output><input name="formality" type="range" min="1" max="5" value="${it.formality || 3}"></label>
  <label>Status<select name="status">${["available", "laundry", "retired"].map(s => `<option value="${s}" ${s === (it.status || "available") ? "selected" : ""}>${{ available: "Available", laundry: "In laundry", retired: "No longer owned" }[s]}</option>`).join("")}</select></label>
  <div class="wide"><label>Occasions</label>${checks("occasions", OCC, it.occasions)}</div><div class="wide"><label>Climate it suits <small>(used with destination weather: winter = cold, autumn = cool, spring = mild, summer = hot)</small></label>${checks("seasons", SEASONS, it.seasons)}</div>
  <label class="wide" style="flex-direction:row;align-items:center;gap:.5rem"><input type="checkbox" name="favorite" ${it.favorite ? "checked" : ""}> Favourite</label>
  <label class="wide">Description<textarea name="description" maxlength="2000">${esc(it.description)}</textarea></label>
  <label class="wide">Notes<textarea name="notes" maxlength="2000">${esc(it.notes)}</textarea></label></div></details>
  <div class="wide row"><button class="btn primary" type="submit">${it.id ? "Save changes" : "Add to wardrobe"}</button>${it.id ? '<button type="button" class="btn danger" id="del">Delete item</button>' : ""}<span id="ferr" class="err"></span></div></form>`;
}
function bindForm(it, onSaved) {
  const form = $("#form"); let image = it.image || null;
  form.elements.formality.oninput = () => $("#fo").textContent = FORMAL[form.elements.formality.value];
  const fromData = d => { image = d.image; $("#prev").innerHTML = `<img src="${esc(d.image_url)}" alt="">`; if (d.suggested_color) { $("#detect").innerHTML = `Detected colour (automatic suggestion): <b>${esc(d.suggested_color)}</b> <button type="button" class="link" id="usec">Use it</button>`; $("#usec").onclick = () => form.elements.primary_color.value = d.suggested_color; if (!form.elements.primary_color.value) form.elements.primary_color.value = d.suggested_color; } };
  const touched = new Set();                     /* fields the person has typed in or chosen: an import never overwrites these */
  const picker = OFTLY_CATS.mountPicker(form.querySelector("[data-cp]"));
  const note = d => {                          /* recognition is only ever a visible, reversible suggestion */
    const n = $("#recog"); const r = d.recognition;
    if (!r) { n.textContent = ""; return; }
    if (!r.available) { n.textContent = "Automatic recognition isn't set up on this server. Choose the category above."; return; }
    const sg = r.suggestion;
    if (!sg) { n.textContent = "Couldn't tell what this is. Please choose the category above."; return; }
    const label = (CATS.find(c => c.id === sg.category) || {}).label || sg.category, before = picker.get();
    const pa = (r.attributes || []).find(a => a.name === "pattern"), pat = pa && ({ graphic: "printed" }[pa.label] || pa.label), patBefore = form.elements.pattern.value;
    const setPat = !!pat && PATTERNS.includes(pat) && pat !== "solid" && !touched.has("pattern") && patBefore === "solid";
    n.innerHTML = `Looks like <b>${esc(label)}</b> (${Math.round(sg.confidence * 100)}% sure)${setPat ? `, pattern <b>${esc(pat)}</b> (${Math.round(pa.confidence * 100)}% sure)` : ""}. <button type="button" class="link" id="undo-rec">Undo</button>`;
    if (!touched.has("category") && !before) form.elements.category.value = sg.category;
    if (setPat) form.elements.pattern.value = pat;
    $("#undo-rec").onclick = () => { picker.set(before); form.elements.pattern.value = patBefore; n.textContent = "Suggestion removed."; };
  };
  const up = guard(async e => {
    const f = e.target.files[0]; if (!f) return; $("#detect").textContent = "Preparing photo…";
    try { const fd = new FormData(); fd.append("file", await OFTLY_CATS.preparePhoto(f)); const d = await api("/uploads", { method: "POST", body: fd }); $("#detect").textContent = ""; fromData(d); note(d); }
    catch (err) { $("#detect").textContent = ""; $("#recog").textContent = ""; throw err; } finally { e.target.value = ""; }
  });
  $("#file").onchange = up; $("#cam").onchange = up;
  form.addEventListener("input", e => { if (e.target.name) touched.add(e.target.name); });
  form.addEventListener("change", e => { if (e.target.name) touched.add(e.target.name); });
  const LABEL = { name: "Name", brand: "Brand", price: "Price", category: "Category", subcategory: "Subcategory", primary_color: "Primary colour", secondary_colors: "Other colours", pattern: "Pattern", description: "Description", material: "Fabric" };
  if ($("#imp")) $("#imp").onclick = guard(async () => {
    const b = $("#imp"), out = $("#impres"), url = $("#url").value.trim();
    out.replaceChildren(); $("#impmsg").textContent = "";
    if (!url) { $("#impmsg").textContent = "Paste a product link first."; return; }
    b.disabled = true; b.textContent = "Fetching…"; $("#impmsg").textContent = "Reading the product page… this can take up to 20 seconds.";
    try {
      const r = await api("/import-url", { method: "POST", body: { url } });
      if (!r.ok) { $("#impmsg").textContent = (r.error || "The import did not work.") + " Nothing was changed. You can still add this item manually."; return; }
      const filled = [], kept = [], suggested = [], missing = [];
      for (const row of r.report || []) {
        const label = LABEL[row.field]; if (!label) continue;
        if (row.status === "filled") {
          const el = form.elements[row.field];
          if (!el) continue;
          if (touched.has(row.field) && String(el.value).trim() !== "") { kept.push(label); continue; }
          if (el.tagName === "SELECT" && ![...el.options].some(o => o.value === String(row.value))) { suggested.push(`${label}: ${row.value}`); continue; }
          el.value = row.value; filled.push(label);
        } else if (row.status === "suggested") suggested.push(`${label}: ${row.value} (${row.source_label}, low confidence)`);
        else missing.push(label);
      }
      if (r.fields.secondary_colors && form.elements.secondary_colors && !touched.has("secondary_colors") && !form.elements.secondary_colors.value) { form.elements.secondary_colors.value = r.fields.secondary_colors.join(", "); if (!filled.includes("Other colours")) filled.push("Other colours"); }
      if (r.fields.subcategory && form.elements.subcategory && !touched.has("subcategory") && !form.elements.subcategory.value) { form.elements.subcategory.value = r.fields.subcategory; filled.push("Subcategory"); }
      if (form.elements.product_url && !touched.has("product_url")) form.elements.product_url.value = url;
      if (r.image) fromData(r);
      for (const sg of r.suggestions || []) suggested.push(`${sg.field}: ${sg.value} (image model, ${Math.round(sg.confidence * 100)}% sure)`);
      const line = (cls, head, items) => { if (!items.length) return; const p = document.createElement("p"); p.className = cls; const bold = document.createElement("b"); bold.textContent = head + " "; p.append(bold, items.join(", ")); out.append(p); };
      const headline = r.status === "complete" ? "Imported. Please check each field before saving." : `Partly imported (${filled.length} detail${filled.length === 1 ? "" : "s"}${r.image ? " and a photo" : ""}). Please check each field and fill in the rest.`;
      $("#impmsg").textContent = headline;
      line("imp-ok", "Filled in:", filled); line("imp-keep", "Kept what you typed:", kept); line("imp-sug", "Suggested, not filled in:", suggested); line("imp-miss", "Not found on the page:", missing.filter(m => !filled.includes(m)));
      if (r.extras && (r.extras.material || r.extras.fit || r.extras.currency)) line("imp-ex", "Also on the page (not stored):", [r.extras.material && `material ${r.extras.material}`, r.extras.fit && `fit ${r.extras.fit}`, r.extras.currency && `currency ${r.extras.currency}`].filter(Boolean));
      for (const w of r.warnings || []) line("imp-warn", "Note:", [w]);
      line("imp-warn", "You may already own this:", (r.possible_duplicates || []).map(d => `${d.name} (${d.reason})`));
    } finally { b.disabled = false; b.textContent = "Fetch details"; }
  });
  form.onsubmit = guard(async e => {
    e.preventDefault(); $("#ferr").textContent = "";
    const v = n => form.elements[n].value;
    if (!v("category")) { $("#ferr").textContent = "Choose a category: swipe the row above."; form.querySelector(".cp-card").focus(); return; }
    const body = { name: v("name"), category: v("category"), subcategory: v("subcategory"), primary_color: v("primary_color"), pattern: v("pattern"), brand: v("brand"), material: v("material"),
      product_url: v("product_url"), price: v("price") === "" ? null : +v("price"), description: v("description"), style: v("style"), formality: +v("formality"), status: v("status"),
      notes: v("notes"), favorite: form.elements.favorite.checked, occasions: checked(form, "occasions"), seasons: checked(form, "seasons"),
      secondary_colors: v("secondary_colors").split(",").map(s => s.trim()).filter(Boolean), image };
    try { const saved = it.id ? await api(`/items/${it.id}`, { method: "PATCH", body }) : await api("/items", { method: "POST", body }); toast(it.id ? "Changes saved" : "Added to your wardrobe"); onSaved(saved); }
    catch (err) { $("#ferr").textContent = err.message; }
  });
  if ($("#del")) $("#del").onclick = guard(async () => { if (!confirm(`Delete “${it.name}”? Saved outfits that use it will lose this piece.`)) return; await api(`/items/${it.id}`, { method: "DELETE" }); toast("Item deleted"); location.hash = "#/wardrobe"; });
}
async function pageAdd() { document.body.dataset.page = "add"; main.innerHTML = `<h1>Add an item</h1><p class="muted">Upload or take a photo, import from a link, or just type the details.</p><p><a class="btn" href="#/extract">Extract items from an outfit photo</a></p>${itemForm()}`; bindForm({}, s => location.hash = `#/${{ clothes: "stand", shoes: "rack", accessories: "accessories" }[s.section] || "wardrobe"}?added=${s.id}`); }
async function pageItem(id) {
  document.body.dataset.page = "item"; const it = await api(`/items/${id}`);
  main.innerHTML = `<p><a href="#/wardrobe">← Wardrobe</a></p><div class="row between"><h1>${esc(it.name)}</h1><div class="row"><button class="btn sm" id="fav">${it.favorite ? "♥ Favourite" : "♡ Mark favourite"}</button></div></div>
  <p class="muted">${esc(it.category_label)}, worn ${it.wear_count} time${it.wear_count === 1 ? "" : "s"}${it.last_worn ? ", last on " + esc(it.last_worn) : ""}${it.is_demo ? ", Demo item" : ""}</p>${itemForm(it)}`;
  bindForm(it, () => route());
  $("#fav").onclick = guard(async () => { await api(`/items/${id}`, { method: "PATCH", body: { favorite: !it.favorite } }); route(); });
}

/* ---------- Saved outfits ---------- */
let OUTFIT = null;
async function pageOutfits() {
  const list = await api("/outfits");
  main.innerHTML = `<h1>Saved outfits</h1>${list.length ? `<div class="grid" style="margin-top:1.2rem">${list.map(o => `<a class="card" href="#/outfit/${o.id}"><div class="ph">${img(o.items[0] || {})}</div><div class="meta"><b>${esc(o.name || "Outfit " + o.id)}${o.favorite ? " ♥" : ""}</b><span>${o.items.length} pieces, worn ${o.wear_count}×${o.all_available ? "" : ", needs attention"}</span></div></a>`).join("")}</div>` : '<div class="empty"><h3>No saved outfits yet</h3><p>Generate an outfit on Today and choose Save.</p><a class="btn" href="#/">Get an outfit</a></div>'}`;
}
function renderOutfit() {
  const o = OUTFIT, today = iso(new Date());
  main.innerHTML = `<p><a href="#/outfits">← Saved outfits</a></p><div class="row between"><h1>${esc(o.name || "Outfit " + o.id)}</h1><button class="btn sm" id="ofav">${o.favorite ? "♥ Favourite" : "♡ Mark favourite"}</button></div>
  ${o.all_available ? "" : '<p class="err">Some pieces are in laundry or no longer owned. Swap them to keep this outfit usable.</p>'}${outfitCard(o, 0, false, { saved: true })}
  <form class="f" id="of"><label>Name<input name="name" value="${esc(o.name)}" maxlength="120"></label><label>Plan or log for<input type="date" name="date" value="${today}"></label>
  <label class="wide">Notes<textarea name="notes">${esc(o.notes)}</textarea></label>
  <div class="wide row"><button class="btn primary" type="submit">Save notes</button><button type="button" class="btn" id="plan">Plan for date</button><button type="button" class="btn" id="wore">Mark as worn on date</button><button type="button" class="btn" id="copy">Copy summary</button><button type="button" class="btn danger" id="odel">Delete</button></div></form>`;
  const f = $("#of");
  $("#ofav").onclick = guard(async () => { OUTFIT = await api(`/outfits/${o.id}`, { method: "PATCH", body: { favorite: !o.favorite } }); renderOutfit(); });
  f.onsubmit = guard(async e => { e.preventDefault(); OUTFIT = await api(`/outfits/${o.id}`, { method: "PATCH", body: { name: f.elements.name.value, notes: f.elements.notes.value } }); toast("Saved"); renderOutfit(); });
  $("#plan").onclick = guard(async () => { await api("/calendar", { method: "POST", body: { date: f.elements.date.value, outfit_id: o.id } }); toast("Added to planner"); });
  $("#wore").onclick = guard(async () => { await api(`/outfits/${o.id}/wear`, { method: "POST", body: { date: f.elements.date.value } }); OUTFIT = await api(`/outfits/${o.id}`); toast("Logged as worn"); renderOutfit(); });
  $("#copy").onclick = guard(async () => { await navigator.clipboard.writeText(`${o.name || "Outfit"} (OFTLY)\n` + o.items.map(i => `- ${i.name} (${i.category_label}${i.primary_color ? ", " + i.primary_color : ""})`).join("\n") + (o.notes ? `\nNotes: ${o.notes}` : "")); toast("Summary copied"); });
  $("#odel").onclick = guard(async () => { if (confirm("Delete this saved outfit? Its planner entries will be removed too.")) { await api(`/outfits/${o.id}`, { method: "DELETE" }); location.hash = "#/outfits"; } });
}
async function pageOutfit(id) { document.body.dataset.page = "outfit"; OUTFIT = await api(`/outfits/${id}`); renderOutfit(); }

/* ---------- Planner ---------- */
const addDays = (d, n) => { const x = new Date(d); x.setDate(x.getDate() + n); return x; };
async function pagePlanner(_, q) {
  document.body.dataset.page = "planner";
  const base = q.w ? new Date(q.w + "T00:00:00") : new Date(); const start = addDays(base, -((base.getDay() + 6) % 7)), end = addDays(start, 6);
  const [cal, outfits, hist, wk] = await Promise.all([api(`/calendar?start=${iso(start)}&end=${iso(end)}`), api("/outfits"), api("/history?days=60"), api(`/history/week?start=${iso(start)}`)]);
  const mini = o => `<div class="minis">${o.items.map(i => i.image_url ? `<img src="${esc(i.image_url)}" alt="${esc(i.name)}" title="${esc(i.name)}">` : "").join("")}</div>`;
  main.innerHTML = `<div class="row between"><h1>Planner</h1><div class="row"><a class="btn sm" href="#/planner?w=${iso(addDays(start, -7))}">Previous week</a><a class="btn sm" href="#/planner">This week</a><a class="btn sm" href="#/planner?w=${iso(addDays(start, 7))}">Next week</a></div></div>
  ${window.weekTrackerHTML ? window.weekTrackerHTML(wk) : ""}<h2 style="margin-top:1.4rem">Plan the week</h2><div class="week" style="margin-top:.6rem">${[...Array(7)].map((_, k) => { const d = addDays(start, k), key = iso(d), es = cal.filter(e => e.date === key);
    return `<div class="day ${key === iso(new Date()) ? "today" : ""}"><b>${d.toLocaleDateString(undefined, { weekday: "short", day: "numeric", month: "short" })}</b>
    ${es.map(e => `<div class="entry"><a href="#/outfit/${e.outfit_id}">${esc(e.outfit.name || "Outfit " + e.outfit_id)}</a>${mini(e.outfit)}<div class="row"><button class="link" data-act="worn" data-id="${e.id}" data-v="${e.worn ? 0 : 1}">${e.worn ? "Worn ✓ (undo)" : "Mark worn"}</button><button class="link" data-act="unplan" data-id="${e.id}">Remove</button></div></div>`).join("")}
    ${outfits.length ? `<div class="row" style="margin-top:.5rem"><select id="s${key}" aria-label="Outfit for ${key}">${outfits.map(o => `<option value="${o.id}">${esc(o.name || "Outfit " + o.id)}</option>`).join("")}</select><button class="btn sm" data-act="plan" data-d="${key}">Plan</button></div>` : '<small>Save an outfit to plan it.</small>'}</div>`; }).join("")}</div>
  <h2>Recently worn</h2>${hist.entries.length ? hist.entries.slice(0, 12).map(e => `<div class="entry"><b>${esc(e.date)}</b>, <a href="#/outfit/${e.outfit_id}">${esc(e.outfit.name || "Outfit " + e.outfit_id)}</a> ${e.repeat_of ? `<span class="badge warn">Repeat of ${esc(e.repeat_of)}</span>` : ""}${e.recent_items.length ? `<span class="badge">Re-worn this week: ${esc(e.recent_items.join(", "))}</span>` : ""}${mini(e.outfit)}</div>`).join("") : '<p class="muted">Nothing logged yet. Mark an outfit as worn to build your history.</p>'}
  <h2>Give these a turn</h2><p class="muted">Available pieces not worn in the last 30 days.</p>${hist.rotation.not_worn_recently.length ? `<div class="grid">${hist.rotation.not_worn_recently.map(card).join("")}</div>` : '<p class="muted">Everything has had a recent outing.</p>'}`;
}
Object.assign(ACTIONS, {
  async worn({ id, v }) { await api(`/calendar/${id}`, { method: "PATCH", body: { worn: v === "1" } }); route(); },
  async unplan({ id }) { await api(`/calendar/${id}`, { method: "DELETE" }); route(); },
  async plan({ d }) { await api("/calendar", { method: "POST", body: { date: d, outfit_id: +$(`#s${d}`).value } }); toast("Planned"); route(); },
});

/* ---------- Settings ---------- */
async function pageSettings() {
  document.body.dataset.page = "settings"; PREFS = await api("/preferences");
  main.innerHTML = `<h1>Settings</h1>${accountSection()}<h2>Accessibility</h2><p class="muted" style="max-width:60ch">Presets for vision, colour vision, reading, movement and comfort, plus fine-tuning. Reopen it here whenever you like (keyboard shortcut: Alt + A).</p><div class="row" style="margin:.8rem 0 1.4rem"><button class="btn primary" type="button" id="open-a11y2">Open accessibility settings</button></div>
  <h2>About you</h2><form class="f" id="pf" style="margin-top:1.2rem">
  <label>Preferred name<input name="preferred_name" maxlength="80" autocomplete="given-name" value="${esc(PREFS.preferred_name)}"></label>
  <label>Gender <small>(optional)</small><select name="gender">${[["", "Skip"], ...OFTLY_CATS.GENDERS].map(([v, l]) => `<option value="${v}" ${OFTLY_CATS.normGender(PREFS.gender) === v ? "selected" : ""}>${l}</option>`).join("")}</select></label>
  <label>Preferred fit<select name="fit">${[["", "No preference"], ["relaxed", "Relaxed"], ["regular", "Regular"], ["fitted", "Fitted"]].map(([v, l]) => `<option value="${v}" ${PREFS.fit === v ? "selected" : ""}>${l}</option>`).join("")}</select></label>
  <label>Body type <small>(optional, only shown on your profile)</small><input name="body_type" maxlength="40" value="${esc(PREFS.body_type || "")}"></label>
  <label>Clothing size <small>(optional, e.g. M / 6)</small><input name="clothing_size" maxlength="20" value="${esc(PREFS.clothing_size || "")}"></label>
  <label>Shoe size <small>(optional, e.g. EU 38)</small><input name="shoe_size" maxlength="20" value="${esc(PREFS.shoe_size || "")}"></label>
  <div class="wide"><label>Preferred silhouettes</label>${checks("silhouettes", ["Fitted", "Flowing", "Relaxed", "Structured", "Oversized"], PREFS.silhouettes || [])}</div>
  <label>City <small>(for weather)</small><input name="city" maxlength="80" autocomplete="address-level2" value="${esc(PREFS.city)}"></label>
  <label class="chip wide"><input type="checkbox" name="use_weather" ${PREFS.use_weather ? "checked" : ""}>Use weather for suggestions — sends only my city name to Open-Meteo (off by default)</label>
  <label class="wide">Colours I avoid (comma separated)<input name="disliked_colors" list="colors" value="${esc(PREFS.disliked_colors.join(", "))}"></label>
  <div class="wide"><label>Preferred styles</label>${checks("preferred_styles", STYLES, PREFS.preferred_styles)}</div>
  <label class="wide">Favourite colours (comma separated)<input name="favorite_colors" list="colors" value="${esc(PREFS.favorite_colors.join(", "))}"></label><datalist id="colors">${COLORS.map(c => `<option value="${c}">`).join("")}</datalist>
  <div class="wide"><label>Preferred occasions</label>${checks("preferred_occasions", OCC, PREFS.preferred_occasions)}</div>
  <label>Default occasion<select name="default_occasion">${opts(OCC, PREFS.default_occasion, "Any")}</select></label>
  <div class="wide"><label>Clothing categories</label><p class="muted" style="margin:.2rem 0 .5rem">${CATS.filter(c => !c.parent).length - (PREFS.hidden_categories || []).length} of ${CATS.filter(c => !c.parent).length} shown. Hide what you don't wear and bring it back any time.</p><button type="button" class="btn sm" id="editcats">Edit categories</button></div>
  <div class="wide"><button class="btn primary">Save preferences</button></div></form>
  <h2>Your data</h2><div class="row"><a class="btn" href="/api/export" download>Export data (JSON)</a><a class="btn" href="/api/export/backup" download>Backup (database + photos)</a>${CFG.demo_enabled ? '<button class="btn" id="rdemo">Remove sample items</button><button class="btn" data-act="demo">Load sample items (testing only)</button>' : ""}<button class="btn danger" id="wipe">Delete all my data</button></div>
  <h2>About OFTLY</h2><p class="muted" style="max-width:60ch">Your Wardrobe. Reimagined. Style More. Buy Less.<br>OFTLY runs on this computer. Photos and data are stored locally, nothing is sent to AI services, and there is no tracking. Outfit suggestions come from a transparent rule-based engine (colour harmony, formality, occasion, season, your preferences and wear history). Automatic colour detection from photos is only a suggestion — you confirm it.</p>`;
  const f = $("#pf"); $("#editcats").onclick = () => OFTLY_CATS.editSheet(() => pageSettings());
  f.onsubmit = guard(async e => { e.preventDefault(); const v = n => f.elements[n].value;
    PREFS = await api("/preferences", { method: "PUT", body: { preferred_styles: checked(f, "preferred_styles"), preferred_occasions: checked(f, "preferred_occasions"), favorite_colors: v("favorite_colors").split(",").map(s => s.trim().toLowerCase()).filter(Boolean), default_occasion: v("default_occasion"),
      preferred_name: v("preferred_name").trim(), gender: v("gender"), body_type: v("body_type").trim(), clothing_size: v("clothing_size").trim(), shoe_size: v("shoe_size").trim(), silhouettes: checked(f, "silhouettes"), fit: v("fit"), city: v("city").trim(), use_weather: f.elements.use_weather.checked,
      disliked_colors: v("disliked_colors").split(",").map(s => s.trim().toLowerCase()).filter(Boolean) } });
    GEN = { list: [], seen: [], occ: "", dest: "", day: 0, msg: "", weather: null }; toast("Preferences saved"); });
  $("#open-a11y2").onclick = () => OFTLYA11y.open(); wireAccount();
  if ($("#rdemo")) $("#rdemo").onclick = guard(async () => { if (confirm("Remove all demo items?")) { const r = await api("/demo", { method: "DELETE" }); GEN.list = []; toast(`Removed ${r.removed} demo items`); } });
  $("#wipe").onclick = guard(async () => { if (prompt("This permanently deletes every item, outfit and photo. Type DELETE to confirm.") === "DELETE") { await api("/data?confirm=true", { method: "DELETE" }); GEN = { list: [], seen: [], occ: "", season: "", msg: "" }; PREFS = await api("/preferences"); toast("All data deleted"); location.hash = "#/"; } });
}

addEventListener("online", () => $("#offline").hidden = true); addEventListener("offline", () => $("#offline").hidden = false);
(async () => {
  if (!navigator.onLine) $("#offline").hidden = false;
  CFG = { ...CFG, ...(await api("/auth/config").catch(() => ({}))) };
  SESSION = await api("/auth/me").catch(() => null);
  if (SESSION) { CATS = await api("/categories"); PREFS = await api("/preferences"); document.body.dataset.auth = "in"; } else document.body.dataset.auth = "out";
  route();
})().catch(e => { main.innerHTML = `<div class="empty"><h2>Can’t reach OFTLY</h2><p>${esc(e.message)}</p><button class="btn" onclick="location.reload()">Try again</button></div>`; });
