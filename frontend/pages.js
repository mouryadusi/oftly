/* OFTLY info pages: Help & support, Privacy policy, Terms, Community, Get the app. Renders the data in content.js.
   Loaded after ui-auth.js and before app.js; uses app.js globals (main, $, esc, api, SESSION, CFG, FX) at call time.
   Nothing here talks to the server except Community's optional personal summary (the existing /api/insights). */

/* ---------- small helpers ---------- */
const CONTACT_EMAIL = /^[^\s@<>"':/\\]{1,64}@[^\s@<>"':/\\]{1,190}\.[A-Za-z]{2,}$/;
const CONTACT_URL = /^https:\/\/[^\s<>"']{4,300}$/;
const supportContact = () => { const v = String((typeof CFG !== "undefined" && CFG.support_contact) || "").trim(); return CONTACT_EMAIL.test(v) || CONTACT_URL.test(v) ? v : ""; };
const contactHTML = () => { const v = supportContact();
  if (!v) return "no support contact has been set up for this installation, so please ask the person who gave you access";
  return CONTACT_EMAIL.test(v) ? `<a href="mailto:${esc(v)}">${esc(v)}</a>` : `<a href="${esc(v)}" target="_blank" rel="noopener noreferrer">${esc(v)}</a>`; };
/* Escape first, then turn only [label](#/route) and [label](https://…) into links and fill {{contact}}. No HTML ever comes from content. */
const inline = s => esc(s)
  .replace(/\[([^\]]{1,80})\]\((#\/[a-z/?=&;-]{0,40}|https:\/\/[^\s)]{4,200})\)/g, (_, label, href) => href.startsWith("#/")
    ? `<a href="${href}">${label}</a>` : `<a href="${href}" target="_blank" rel="noopener noreferrer">${label}</a>`)
  .replace(/\{\{contact\}\}/g, contactHTML);
const block = b => typeof b === "string" ? `<p>${inline(b)}</p>`
  : b.list ? `<ul>${b.list.map(x => `<li>${inline(x)}</li>`).join("")}</ul>`
  : b.note ? `<p class="callout">${inline(b.note)}</p>` : "";
const chipRow = items => `<div class="chips" role="group" aria-label="On this page">${items.map(s => `<button type="button" class="chip" data-goto="${esc(s.id)}">${esc(s.title)}</button>`).join("")}</div>`;
const infoHead = (c, extra = "") => `<header><span class="eyebrow">OFTLY · ${esc(c.title)}</span><h1>${esc(c.title)}</h1><p class="hero-sub">${esc(c.lead)}</p>${extra}</header>`;
const legalBanner = () => `<p class="legal" role="note"><b>Draft.</b> ${esc(OFTLY_CONTENT.legalStatus.replace(/^Draft\.\s*/, ""))} Version ${esc(OFTLY_CONTENT.version)}, updated ${esc(OFTLY_CONTENT.updated)}.</p>`;
function wireGoto() {
  main.querySelectorAll("[data-goto]").forEach(b => b.onclick = () => { const t = document.getElementById(b.dataset.goto); if (!t) return;
    t.scrollIntoView({ behavior: FX.motionOff() ? "auto" : "smooth", block: "start" }); const h = t.querySelector("h2"); if (h) { h.tabIndex = -1; h.focus({ preventScroll: true }); } });
}

/* ---------- Help & support ---------- */
function pageHelp() {
  const H = OFTLY_CONTENT.help, faqCount = H.sections.reduce((n, s) => n + s.items.length, 0);
  const text = it => (it.q + " " + it.a.map(a => typeof a === "string" ? a : (a.list || []).join(" ")).join(" ")).toLowerCase();
  main.innerHTML = `<article class="info" data-info="help">${infoHead(H)}
    <div class="info-search"><label for="hs">Search the help</label><input id="hs" type="search" placeholder="For example: laundry, weather, score, delete" autocomplete="off" maxlength="80"><p id="hs-n" class="muted" role="status" aria-live="polite">${faqCount} answers</p></div>
    ${chipRow([...H.sections, { id: "contact", title: H.contact.title }])}
    ${H.sections.map(s => `<section id="${esc(s.id)}" data-sec><h2>${esc(s.title)}</h2>${s.items.map(it => `<details class="faq" data-text="${esc(text(it))}"><summary>${esc(it.q)}</summary><div>${it.a.map(block).join("")}</div></details>`).join("")}</section>`).join("")}
    <section id="contact"><h2>${esc(H.contact.title)}</h2>${supportContact() ? `<p>${esc(H.contact.withContact)} ${contactHTML()}</p>` : `<p>${esc(H.contact.withoutContact)}</p><p class="muted"><small>${esc(H.contact.operatorNote)}</small></p>`}</section></article>`;
  wireGoto();
  const input = $("#hs"), note = $("#hs-n");
  input.oninput = () => { const q = input.value.trim().toLowerCase(), terms = q.split(/\s+/).filter(Boolean); let shown = 0;
    main.querySelectorAll(".faq").forEach(d => { const hit = !terms.length || terms.every(t => d.dataset.text.includes(t)); d.hidden = !hit; d.open = !!terms.length && hit; if (hit) shown++; });
    main.querySelectorAll("[data-sec]").forEach(s => s.hidden = ![...s.querySelectorAll(".faq")].some(d => !d.hidden));
    note.textContent = !terms.length ? `${faqCount} answers` : shown ? `${shown} answer${shown === 1 ? "" : "s"} found` : "No answers match. Try a simpler word, or see Contact support below."; };
}

/* ---------- Privacy and Terms ---------- */
function pageDoc(key) {
  const D = OFTLY_CONTENT[key];
  main.innerHTML = `<article class="info" data-info="${key}">${infoHead(D, legalBanner())}${chipRow(D.sections)}
    ${D.sections.map((s, n) => `<section id="${esc(s.id)}"><h2>${n + 1}. ${esc(s.title)}</h2>${s.body.map(block).join("")}</section>`).join("")}
    <p class="muted"><small>See also: ${key === "privacy" ? '<a href="#/terms">Terms of use</a>' : '<a href="#/privacy">Privacy policy</a>'} · <a href="#/help">Help &amp; support</a></small></p></article>`;
  wireGoto();
}

/* ---------- Community ---------- */
async function pageCommunity() {
  const C = OFTLY_CONTENT.community, list = a => `<ul>${a.map(x => `<li>${inline(x)}</li>`).join("")}</ul>`;
  let mine = "";
  if (typeof SESSION !== "undefined" && SESSION) {
    try { const ins = await api("/insights");
      mine = ins.total ? `<div class="mine"><p>${ins.total} piece${ins.total === 1 ? "" : "s"} in your wardrobe${ins.neutral_share == null ? "" : `, ${Math.round(ins.neutral_share * 100)}% neutral colours and ${100 - Math.round(ins.neutral_share * 100)}% colour`}.</p>
          ${ins.colours.length ? `<div class="legend" role="list" aria-label="Your most common colours">${ins.colours.slice(0, 6).map(([c, n]) => `<span role="listitem"><i class="dot" style="background:${FX.hex(c)}"></i>${esc(c)} ${n}</span>`).join("")}</div>` : ""}
          <p class="muted"><small>Calculated from your own wardrobe on this server. Nothing here is shared.</small></p></div>`
        : `<p>Add some garments and your style summary appears here. <a href="#/add">Add an item</a></p>`; }
    catch (e) { mine = `<p class="muted">Your style summary could not be loaded right now.</p>`; }
  } else mine = `<p><a href="#/login">Sign in</a> to see a summary of your own style. It is calculated from your wardrobe and never shared.</p>`;
  main.innerHTML = `<article class="info wide" data-info="community">${infoHead(C)}
    <p class="callout"><b>${esc(C.statusTitle)}.</b> ${esc(C.status)}</p>
    <div class="cards">
      <section><h2>${esc(C.todayTitle)}</h2>${list(C.today)}<h3>Your style so far</h3>${mine}</section>
      <section><h2>${esc(C.privacyTitle)}</h2>${list(C.privacy)}</section>
      <section><h2>${esc(C.guidelinesTitle)}</h2>${list(C.guidelines)}</section>
      <section><h2>${esc(C.buildTitle)}</h2>${list(C.build)}<h3>${esc(C.reportTitle)}</h3><p>${inline(C.report)}</p></section>
    </div></article>`;
}

/* ---------- Get the app ---------- */
let INSTALL_EVENT = null;
addEventListener("beforeinstallprompt", e => { e.preventDefault(); INSTALL_EVENT = e; const b = document.getElementById("pwa-install"); if (b) b.hidden = false; });
addEventListener("appinstalled", () => { INSTALL_EVENT = null; const b = document.getElementById("pwa-install"); if (b) b.hidden = true; });
const STORE_OK = { ios: /^https:\/\/apps\.apple\.com\/[^\s"'<>]+$/, android: /^https:\/\/play\.google\.com\/store\/apps\/[^\s"'<>]+$/ };
function devicePlatform() {
  const ua = navigator.userAgent || "";
  if (/iPhone|iPad|iPod/.test(ua) || (/Macintosh/.test(ua) && navigator.maxTouchPoints > 1)) return "ios";
  if (/SamsungBrowser/.test(ua)) return "samsung";
  if (/Android/.test(ua)) return "android";
  return "desktop";
}
function pageApp() {
  const A = OFTLY_CONTENT.app, plat = devicePlatform();
  const standalone = matchMedia("(display-mode: standalone)").matches || navigator.standalone === true;
  const stores = [["ios", "Download on the App Store"], ["android", "Get it on Google Play"]].filter(([k]) => STORE_OK[k].test(A.stores[k] || ""))
    .map(([k, label]) => `<a class="btn primary" href="${esc(A.stores[k])}" target="_blank" rel="noopener noreferrer">${label}</a>`).join("");
  main.innerHTML = `<article class="info wide" data-info="app">${infoHead(A)}
    ${standalone ? `<p class="callout">You are already using OFTLY as an installed app.</p>` : ""}
    <div class="row" style="margin:1rem 0 2rem"><button type="button" class="btn primary" id="pwa-install" ${INSTALL_EVENT ? "" : "hidden"}>Install OFTLY on this device</button>${stores}<a class="btn" href="#/">Open OFTLY</a></div>
    <section><h2>What is available</h2><div class="cards">${A.availability.map(a => `<div class="avail"><h3>${esc(a.name)}</h3><span class="badge ${a.state === "Available now" ? "ok" : "plan"}">${esc(a.state)}</span><p>${esc(a.detail)}</p></div>`).join("")}</div></section>
    <section><h2>Add OFTLY to your device</h2><p class="muted">Steps for your device are open first.</p>
      ${A.guides.map(g => `<details class="faq" ${g.id === plat ? "open" : ""}><summary>${esc(g.title)}${g.id === plat ? " · this device" : ""}</summary><div><ol>${g.steps.map(s => `<li>${esc(s)}</li>`).join("")}</ol></div></details>`).join("")}</section>
    <section><h2>Good to know</h2><ul>${A.notes.map(n => `<li>${esc(n)}</li>`).join("")}</ul></section></article>`;
  const b = $("#pwa-install");
  if (b) b.onclick = async () => { if (!INSTALL_EVENT) return; INSTALL_EVENT.prompt(); try { await INSTALL_EVENT.userChoice; } catch { /* dismissed */ } INSTALL_EVENT = null; b.hidden = true; };
}

/* ---------- router entry (app.js maps help/privacy/terms/community/app here) ---------- */
function pageInfo(name) {
  document.body.dataset.page = name;
  if (name === "help") return pageHelp();
  if (name === "privacy" || name === "terms") return pageDoc(name);
  if (name === "community") return pageCommunity();
  if (name === "app") return pageApp();
  throw new Error("Unknown page");
}

/* ---------- offline app shell (never caches your data; see sw.js) ---------- */
if ("serviceWorker" in navigator) addEventListener("load", () => { navigator.serviceWorker.register("/sw.js").catch(() => { /* unsupported or blocked: the app works without it */ }); });
