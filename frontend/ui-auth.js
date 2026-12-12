/* OFTLY sign-in, registration, password recovery, first-run walkthrough and account actions.
   Loaded before app.js; uses app.js globals (main, $, esc, api, guard, toast, route, PREFS, CATS, GEN) at call time. */
let SESSION = null, CFG = { demo_enabled: false, invite_required: false, recovery_available: false };
const PUBLIC_PAGES = ["welcome", "login", "register", "forgot", "reset", "help", "privacy", "terms", "community", "app"];
const csrfToken = () => (document.cookie.match(/(?:^|; )oftly_csrf=([^;]+)/) || [])[1] || "";

const SIDE_ART = `<svg viewBox="0 0 200 250" aria-hidden="true"><path d="M34 18 L10 36 L16 70 L30 62 L30 124 L82 124 L82 62 L96 70 L102 36 L78 18 Q56 36 34 18Z" transform="translate(44 6) scale(1.1)" fill="#EFE6D6" stroke="rgba(41,39,34,.5)" stroke-width="1.2"/><path d="M30 12 L70 12 L74 108 L54 108 L50 48 L46 108 L26 108Z" transform="translate(53 128) scale(1.0)" fill="#2E3A4F" stroke="rgba(41,39,34,.5)" stroke-width="1.4"/></svg>`;
const authShell = (title, lead, inner, quote = "Already yours. Newly composed.") => `<section class="au"><aside class="au-side" aria-hidden="true">${SIDE_ART}<blockquote>${esc(quote)}<small>OFTLY</small></blockquote></aside>
  <div class="au-main"><div class="au-card" id="au-card"><div><p class="at-eyebrow" style="margin:0 0 .8rem">OFTLY</p><h1>${title}</h1></div>${lead ? `<p class="at-lead">${lead}</p>` : ""}${inner}
  <div class="au-ok" role="status"><span class="tick"><svg viewBox="0 0 24 24"><path d="M5 12.5l4.5 4.5L19 7.5"/></svg></span><h2 id="au-ok-t"></h2><p class="at-lead" style="margin:0">One moment.</p></div>
  <p class="au-honest"><button class="link" type="button" data-a11y-open>Accessibility options</button></p></div></div></section>`;
const field = (id, label, attrs, hint = "") => `<div class="au-field" data-f="${id}"><label for="${id}" class="l">${label}</label><input id="${id}" name="${id}" ${attrs} aria-describedby="${id}-h"><span class="hint" id="${id}-h">${hint}</span></div>`;
const pwField = (id, label, ac, hint = "", meter = false) => `<div class="au-field" data-f="${id}"><label for="${id}" class="l">${label}</label><span class="pw"><input id="${id}" name="${id}" type="password" autocomplete="${ac}" required maxlength="256" aria-describedby="${id}-h">
  <button type="button" data-show="${id}" aria-pressed="false" aria-label="Show password">Show</button></span>${meter ? '<span class="au-meter" data-s="0" aria-hidden="true"><i></i><i></i><i></i><i></i></span>' : ""}<span class="hint" id="${id}-h">${hint}</span></div>`;
const submitBtn = t => `<button class="at-btn primary lg" type="submit"><span class="t">${t}</span></button>`;
const NOTICE = { signedout: "You’re signed out.", reset: "Password updated. Please sign in.", deleted: "Your account and all its data were deleted.", expired: "Your session ended. Please sign in again." };
const notice = qs => (qs && NOTICE[qs.msg]) ? `<p class="notice" role="status">${NOTICE[qs.msg]}</p>` : "";

const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/;
const strength = p => { let n = 0; if (p.length >= 12) n++; if (p.length >= 16) n++; if (/[a-z]/.test(p) && /[A-Z0-9]/.test(p)) n++; if (/\s|[^A-Za-z0-9]/.test(p) && p.length >= 12) n++; return Math.min(4, p.length < 12 ? Math.min(1, n) : Math.max(2, n)); };
function mark(f, ok, msg) { const w = main.querySelector(`[data-f="${f}"]`); if (!w) return; w.classList.toggle("bad", ok === false); w.classList.toggle("good", ok === true); const h = w.querySelector(".hint"); if (msg !== undefined) h.textContent = msg; }
async function celebrate(msg) { const c = $("#au-card"); if (!c) return; $("#au-ok-t").textContent = msg; c.classList.add("done"); await new Promise(r => setTimeout(r, document.documentElement.dataset.motion === "none" ? 0 : 750)); }
function wireAuth(form, fn) {
  main.querySelectorAll("[data-show]").forEach(b => b.onclick = () => { const i = $("#" + b.dataset.show), show = i.type === "password"; i.type = show ? "text" : "password"; b.textContent = show ? "Hide" : "Show"; b.setAttribute("aria-pressed", String(show)); b.setAttribute("aria-label", show ? "Hide password" : "Show password"); });
  main.querySelector("[data-a11y-open]").onclick = () => OFTLYA11y.open();
  const em = form.querySelector("[name=email]"); if (em) em.addEventListener("blur", () => { if (em.value) mark("email", EMAIL_RE.test(em.value.trim()), EMAIL_RE.test(em.value.trim()) ? "" : "That doesn’t look like an email address."); });
  const meter = form.querySelector(".au-meter"), np = form.querySelector("[autocomplete=new-password]");
  if (np && meter) np.addEventListener("input", () => { const s = np.value ? strength(np.value) : 0; meter.dataset.s = s; mark("password", np.value.length >= 12 ? true : np.value ? false : null, np.value.length >= 12 ? ["", "Long enough.", "Good.", "Strong."][Math.max(1, s - 1)] || "Strong." : np.value ? `${12 - np.value.length} more character${12 - np.value.length === 1 ? "" : "s"} needed.` : "At least 12 characters. A few random words make a strong, memorable password."); });
  form.onsubmit = async e => {
    e.preventDefault(); const err = $("#auth-err"), btn = form.querySelector("[type=submit]"), t = btn.querySelector(".t"), old = t.textContent; err.textContent = ""; btn.disabled = true; t.innerHTML = '<span class="spin" aria-hidden="true"></span>';
    btn.setAttribute("aria-busy", "true");
    try { await fn(Object.fromEntries(new FormData(form))); } catch (x) { err.textContent = x.message; err.focus(); } finally { btn.disabled = false; btn.removeAttribute("aria-busy"); t.textContent = old; }
  };
}
async function enterApp() {
  CATS = await api("/categories"); PREFS = await api("/preferences"); GEN = { list: [], seen: [], occ: "", dest: "", day: 0, msg: "", weather: null };
  document.body.dataset.auth = "in"; const t = SESSION && SESSION.age_needed ? "#/age" : PREFS.walkthrough_done ? "#/" : "#/start";
  if (location.hash === t || (t === "#/" && !location.hash)) route(); else location.hash = t;
}

async function pageLogin(_, qs) {
  main.innerHTML = authShell("Welcome <em>back.</em>", "Sign in to your wardrobe.", `${notice(qs)}<form class="au-form" id="lf" novalidate>
    ${field("email", "Email", 'type="email" autocomplete="username" inputmode="email" required maxlength="254"')}${pwField("password", "Password", "current-password")}
    <p id="auth-err" class="err" role="alert" tabindex="-1"></p>${submitBtn("Sign in")}</form>
    <p class="au-links"><a href="#/forgot">Forgot your password?</a><span>New here? <a href="#/register">Create an account</a></span></p>`, "Quiet confidence, composed from what you own.");
  wireAuth($("#lf"), async v => {
    if (!EMAIL_RE.test((v.email || "").trim())) { mark("email", false, "Enter the email you signed up with."); throw new Error("Please check your email address."); }
    SESSION = await api("/auth/login", { method: "POST", body: { email: v.email, password: v.password } }); await celebrate("Welcome back."); await enterApp();
  });
}
async function pageRegister() {
  main.innerHTML = authShell("Create your <em>wardrobe.</em>", "Your clothes and photos stay private to your account.", `<form class="au-form" id="rf" novalidate>
    ${field("display_name", "First name", 'autocomplete="given-name" maxlength="60" required', "Used to greet you.")}
    ${field("email", "Email", 'type="email" autocomplete="username" inputmode="email" required maxlength="254"')}
    ${pwField("password", "Password", "new-password", "At least 12 characters. A few random words make a strong, memorable password.", true)}
    ${OFTLY_CATS.genderField()}
    <fieldset class="age-set" style="border:0;padding:0;margin:0"><legend class="l" style="font-size:.82rem;font-weight:500;margin-bottom:.4rem">How old are you?</legend><p class="muted" style="margin:0 0 .6rem;font-size:.84rem">OFTLY is for people aged 13 and over. We keep only this choice, never your date of birth.</p>
      <div class="au-seg"><label class="chip"><input type="radio" name="age_band" value="13_17" required> <span>13 to 17</span></label>
      <label class="chip"><input type="radio" name="age_band" value="18_plus"> <span>18 or over</span></label>
      <label class="chip"><input type="radio" name="age_band" value="under_13"> <span>Under 13</span></label></div></fieldset>
    ${CFG.invite_required ? field("invite", "Invite code (private beta)", 'autocomplete="off" required maxlength="100"') : ""}
    <label class="chip consent" style="border-radius:var(--r);align-items:flex-start;font-weight:400"><input type="checkbox" name="agree" required style="margin-top:.2rem"> <span>I’ve read the <a href="#/privacy" target="_blank" rel="noopener">Privacy policy</a> and <a href="#/terms" target="_blank" rel="noopener">Terms</a>.</span></label>
    <p id="auth-err" class="err" role="alert" tabindex="-1"></p>${submitBtn("Create account")}</form>
    <p class="au-links"><span>Already have an account? <a href="#/login">Sign in</a></span></p>`, "Style more. Buy less.");
  wireAuth($("#rf"), async v => {
    if (!(v.display_name || "").trim()) throw new Error("Please enter your first name.");
    if (!EMAIL_RE.test((v.email || "").trim())) throw new Error("Please check your email address.");
    if ((v.password || "").length < 12) throw new Error("Your password needs at least 12 characters.");
    if (!v.age_band) throw new Error("Please choose your age group.");
    if (v.age_band === "under_13") throw new Error("OFTLY is for people aged 13 and over.");
    if (!v.agree) throw new Error("Please confirm you’ve read the Privacy policy and Terms.");
    SESSION = await api("/auth/register", { method: "POST", body: { email: v.email, password: v.password, display_name: v.display_name.trim(), invite: v.invite || "", age_band: v.age_band } });
    if (v.gender) { try { await OFTLY_CATS.applyGender(v.gender); } catch (e) { /* optional: the account is created either way */ } }
    await celebrate("Your wardrobe is ready."); await enterApp();
  });
}
async function pageForgot() {
  main.innerHTML = authShell("Reset your <em>password.</em>", "Enter your email and we’ll send a link that works for 30 minutes.", `${CFG.recovery_available ? "" : `<p class="notice" role="note">Email delivery isn’t set up on this test server, so no reset email can be sent yet.</p>`}
    <form class="au-form" id="ff" novalidate>${field("email", "Email", 'type="email" autocomplete="username" inputmode="email" required maxlength="254"')}
    <p id="auth-err" class="err" role="alert" tabindex="-1"></p><p id="ok" class="notice" role="status" hidden></p>${submitBtn("Send reset link")}</form>
    <p class="au-links"><a href="#/login">Back to sign in</a></p>`);
  wireAuth($("#ff"), async v => { const r = await api("/auth/forgot", { method: "POST", body: { email: v.email } }); $("#ok").hidden = false; $("#ok").textContent = r.detail; });
}
async function pageReset(_, qs) {
  const token = (qs && qs.token) || "";
  main.innerHTML = authShell("Choose a new <em>password.</em>", token ? "" : "This link is missing its token. Request a new reset link.", token ? `<form class="au-form" id="sf" novalidate>
    ${pwField("password", "New password", "new-password", "At least 12 characters.", true)}<p id="auth-err" class="err" role="alert" tabindex="-1"></p>${submitBtn("Save new password")}</form>` : `<a class="at-btn" href="#/forgot">Request a new link</a>`);
  if (token) wireAuth($("#sf"), async v => { await api("/auth/reset", { method: "POST", body: { token, password: v.password } }); location.hash = "#/login?msg=reset"; });
}

/* ---------- first-run walkthrough: optional accessibility step, then three steps ---------- */
const ILLU = {
  build: `<svg viewBox="0 0 120 120" aria-hidden="true"><path d="M60 22a9 9 0 1 1 9 9c-5 1-9 4-9 9v6M12 92l48-40 48 40z" fill="none" stroke="currentColor" stroke-width="4" stroke-linecap="round" stroke-linejoin="round"/><rect x="30" y="94" width="60" height="8" rx="4" fill="currentColor" opacity=".25"/></svg>`,
  style: `<svg viewBox="0 0 120 120" aria-hidden="true"><path d="M40 28l-24 20 14 12 10-8v48h40V52l10 8 14-12-24-20c-4 8-12 12-20 12s-16-4-20-12z" fill="none" stroke="currentColor" stroke-width="4" stroke-linejoin="round"/><path d="M96 16l3 7 7 3-7 3-3 7-3-7-7-3 7-3z" fill="currentColor"/></svg>`,
  plan: `<svg viewBox="0 0 120 120" aria-hidden="true"><rect x="16" y="26" width="88" height="78" rx="12" fill="none" stroke="currentColor" stroke-width="4"/><path d="M16 50h88M40 16v18M80 16v18" stroke="currentColor" stroke-width="4" stroke-linecap="round"/><circle cx="46" cy="78" r="9" fill="currentColor"/><path d="M64 84a10 10 0 0 1 4-19 14 14 0 0 1 26 4 8 8 0 0 1 0 15z" fill="none" stroke="currentColor" stroke-width="3.5" stroke-linejoin="round"/></svg>`,
  a11y: `<svg viewBox="0 0 120 120" aria-hidden="true"><circle cx="60" cy="24" r="9" fill="currentColor"/><path d="M24 44l36 8 36-8M60 52v26m0 0l-16 30m16-30l16 30" fill="none" stroke="currentColor" stroke-width="5" stroke-linecap="round" stroke-linejoin="round"/></svg>`,
};
const WALK = [
  { id: "a11y", k: "Optional first step", t: "Make OFTLY <em>comfortable</em> for you", p: "Choose text size, contrast, night mode, colour-vision support, reduced motion and easier tapping. Everything is optional, applies straight away, and you can change it any time in Settings." },
  { id: "build", k: "Step 1 of 5", t: "Build your <em>wardrobe</em>", p: "Add the clothes you own: take or upload a photo, or paste a product link and OFTLY reads the details. Note colour, fabric and the occasions each piece suits." },
  { id: "discover", k: "Step 2 of 5", t: "Find <em>inspiration</em>", p: "Discover has written looks you can browse and search. Save the ones you like to collections, then open one to see how much of it your own wardrobe can already make. Anything you do not own is shown as missing." },
  { id: "style", k: "Step 3 of 5", t: "Get <em>styled</em>", p: "Today suggests an outfit from your own clothes and explains it in plain words. Replace any piece, shuffle, or ask for a look in your own words (the stylist is rule-based, not a chatbot)." },
  { id: "plan", k: "Step 4 of 5", t: "Plan what to <em>wear</em>", p: "Pick an occasion and, if you switch on weather, a destination and day. Plan your week and log what you wear. Weather is optional and off until you turn it on." },
  { id: "memory", k: "Step 5 of 5", t: "Teach it your <em>taste</em>", p: "Likes, saves, wears, Face-Off picks and “not for me” choices shape future suggestions. You can see what OFTLY has learned in Profile and clear it any time." },
];
async function pageStart(_, qs) {
  const replay = !!(qs && qs.replay); let n = 0;
  const finish = async dest => { if (!replay) { PREFS = await api("/preferences", { method: "PUT", body: { walkthrough_done: true, onboarded: true } }); } location.hash = dest || (replay ? "#/settings" : "#/"); };
  const draw = () => {
    const s = WALK[n], last = n === WALK.length - 1;
    main.innerHTML = `<section class="start" aria-labelledby="st-h"><div class="start-art">${ILLU[s.id]}</div><h1 class="display" id="st-h" tabindex="-1">${s.t}</h1><p class="hero-sub">${s.p}</p>
      <ol class="dots" aria-label="Progress">${WALK.map((w, i) => `<li ${i === n ? 'aria-current="step"' : ""} class="${i <= n ? "on" : ""}"><span class="sr">${w.k}</span></li>`).join("")}</ol>
      <div class="row start-actions">${n ? `<button class="btn" id="back">Back</button>` : ""}
        ${s.id === "a11y" ? `<button class="btn primary" id="seta11y">Set up accessibility</button><button class="btn" id="next">Skip this step</button>` : last ? `<button class="btn primary" id="done-add">Add my first item</button><button class="btn" id="done">Finish</button>` : `<button class="btn primary" id="next">Next</button>`}
        ${last ? "" : `<button class="link" id="skipall">Skip walkthrough</button>`}</div></section>`;
    $("#st-h").focus({ preventScroll: true });
    $("#back")?.addEventListener("click", () => { n--; draw(); });
    $("#next")?.addEventListener("click", () => { n++; draw(); });
    $("#seta11y")?.addEventListener("click", () => OFTLYA11y.open());
    $("#skipall")?.addEventListener("click", guard(() => finish()));
    $("#done")?.addEventListener("click", guard(() => finish()));
    $("#done-add")?.addEventListener("click", guard(() => finish("#/add")));
  };
  draw();
  main.onkeydown = e => { if (e.target.closest("input,select,textarea,dialog")) return; if (e.key === "ArrowRight" && n < WALK.length - 1) { n++; draw(); } else if (e.key === "ArrowLeft" && n) { n--; draw(); } };
}

/* ---------- account actions (Settings) ---------- */
function askDialog(title, fields, cta, danger, action, intro = "") {
  const d = $("#dlg");
  d.innerHTML = `<form class="f" id="askf"><h2 class="wide">${title}</h2>${intro ? `<p class="wide muted">${intro}</p>` : ""}${fields.map(f => `<label class="wide">${f.label}<input name="${f.name}" type="password" autocomplete="${f.ac}" required maxlength="256"></label>`).join("")}
    <p id="ask-err" class="err wide" role="alert"></p><div class="row wide"><button class="btn ${danger ? "danger" : "primary"}" type="submit">${cta}</button><button class="btn" type="button" id="ask-x">Cancel</button></div></form>`;
  d.showModal(); d.querySelector("input").focus();
  $("#ask-x").onclick = () => d.close();
  $("#askf").onsubmit = async e => { e.preventDefault(); const b = e.submitter; b.disabled = true; $("#ask-err").textContent = "";
    try { await action(Object.fromEntries(new FormData(e.target))); d.close(); } catch (x) { $("#ask-err").textContent = x.message; } finally { b.disabled = false; } };
}
const accountSection = () => `<h2>Account</h2><p class="muted">Signed in as <b>${esc(SESSION.email)}</b></p>
  <div class="row"><button class="btn" id="signout">Sign out</button><button class="btn" id="signoutall">Sign out of all devices</button><button class="btn" id="chpw">Change password</button><button class="btn" id="walk">Replay walkthrough</button><button class="btn danger" id="delacct">Delete account…</button></div>
  <p class="muted"><small>Deleting your account permanently removes your wardrobe, outfits, photos and preferences from the OFTLY server. Export first if you want a copy.</small></p>`;
function wireAccount() {
  const out = async (path, msg) => { await api(path, { method: "POST" }); SESSION = null; PREFS = {}; window.OFTLY_OPEN && OFTLY_OPEN.clear(); document.body.dataset.auth = "out"; location.hash = "#/login?msg=" + msg; };
  $("#signout").onclick = guard(() => out("/auth/logout", "signedout"));
  $("#signoutall").onclick = guard(() => out("/auth/logout-all", "signedout"));
  $("#walk").onclick = () => { location.hash = "#/start?replay=1"; };
  $("#chpw").onclick = () => askDialog("Change password", [{ name: "current", label: "Current password", ac: "current-password" }, { name: "new", label: "New password (12+ characters)", ac: "new-password" }], "Change password", false,
    async v => { await api("/auth/password", { method: "POST", body: v }); toast("Password changed. Other devices were signed out."); });
  $("#delacct").onclick = () => askDialog("Delete your account?", [{ name: "password", label: "Enter your password to confirm", ac: "current-password" }], "Delete everything", true,
    async v => { await api("/auth/account", { method: "DELETE", body: v }); SESSION = null; PREFS = {}; window.OFTLY_OPEN && OFTLY_OPEN.clear(); document.body.dataset.auth = "out"; location.hash = "#/login?msg=deleted"; },
    "This permanently deletes your wardrobe, outfits, photos and preferences. It can’t be undone.");
}
const AUTH_PAGES = { login: pageLogin, register: pageRegister, forgot: pageForgot, reset: pageReset, start: pageStart, welcome: pageStart };

/* One-time age confirmation for accounts created before the age option existed. */
async function pageAge() {
  main.innerHTML = authShell("One quick <em>question.</em>", "OFTLY is for people aged 13 and over.", `<form class="au-form" id="af" novalidate>
    <fieldset style="border:0;padding:0;margin:0"><legend class="l" style="font-size:.82rem;font-weight:500;margin-bottom:.4rem">How old are you?</legend><p class="muted" style="margin:0 0 .6rem;font-size:.84rem">We keep only this choice, never your date of birth.</p>
      <div class="au-seg"><label class="chip"><input type="radio" name="age_band" value="13_17" required> <span>13 to 17</span></label>
      <label class="chip"><input type="radio" name="age_band" value="18_plus"> <span>18 or over</span></label>
      <label class="chip"><input type="radio" name="age_band" value="under_13"> <span>Under 13</span></label></div></fieldset>
    <p id="auth-err" class="err" role="alert" tabindex="-1"></p>${submitBtn("Continue")}</form>`);
  wireAuth($("#af"), async v => {
    if (!v.age_band) throw new Error("Please choose your age group.");
    await api("/auth/age", { method: "POST", body: { age_band: v.age_band } });
    SESSION.age_needed = false; SESSION.age_band = v.age_band; await enterApp();
  });
}
window.pageAge = pageAge;
