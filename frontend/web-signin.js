/* Sign in with Google / Apple on the web. Shown ONLY when the server reports a configured provider (public client ids from /api/auth/config);
   otherwise nothing is rendered. The provider scripts load on demand; if they cannot load, the person is told and the email form still works.
   The server verifies the provider's signed token and a single-use nonce (the browser sends SHA-256 of it to the provider). Nothing is simulated. */
(function () {
  "use strict";
  const GSI = "https://accounts.google.com/gsi/client", APPLE_JS = "https://appleid.cdn-apple.com/appleauth/static/jsapi/appleid/1/en_US/appleid.auth.js";
  const loadScript = src => new Promise((ok, no) => {
    if (document.querySelector(`script[src="${src}"]`)) return ok();
    const s = document.createElement("script"); s.src = src; s.async = true; s.onload = ok; s.onerror = () => no(new Error("blocked")); document.head.appendChild(s);
  });
  const sha256 = async raw => [...new Uint8Array(await crypto.subtle.digest("SHA-256", new TextEncoder().encode(raw)))].map(b => b.toString(16).padStart(2, "0")).join("");
  const say = (msg, bad) => { const el = $("#sso-msg"); if (el) { el.textContent = msg || ""; el.classList.toggle("bad", !!bad); } };
  const askFirstName = () => new Promise(done => {
    const box = $("#sso-name"); box.hidden = false; box.innerHTML = `<label>First name<input id="sso-fn" maxlength="60" autocomplete="given-name"></label><button class="at-btn primary" type="button" id="sso-fn-go">Continue</button>`;
    $("#sso-fn").focus(); $("#sso-fn-go").onclick = () => { const v = $("#sso-fn").value.trim(); if (v) { box.hidden = true; done(v); } };
  });
  async function finish(path, key, token, raw) {
    const invite = (document.querySelector("[name=invite]") || {}).value || "";
    let body = { [key]: token, nonce: raw, invite, first_name: "" };
    try { SESSION = await api(path, { method: "POST", body }); }
    catch (e) {
      if (e.status === 428 && e.code === "first_name_required") { body = { ...body, first_name: await askFirstName() }; SESSION = await api(path, { method: "POST", body }); }
      else throw e;
    }
    await celebrate("Welcome."); await enterApp();
  }
  const nonce = async provider => { const raw = (provider === "google" ? await api("/auth/google/nonce") : await api("/auth/apple/nonce")).nonce; return { raw, hashed: await sha256(raw) }; };

  async function googleFlow(onToken) {
    await loadScript(GSI);
    const n = await nonce("google");
    google.accounts.id.initialize({ client_id: CFG.google_web.client_id, nonce: n.hashed, ux_mode: "popup", callback: r => onToken(r.credential, n.raw).catch(e => say(e.message, true)) });
    return n;
  }
  async function appleFlow() {
    await loadScript(APPLE_JS);
    const n = await nonce("apple");
    AppleID.auth.init({ clientId: CFG.apple_web.client_id, scope: "name email", redirectURI: CFG.apple_web.redirect_uri, state: n.raw.slice(0, 12), nonce: n.hashed, usePopup: true });
    const r = await AppleID.auth.signIn();
    return { token: r.authorization.id_token, raw: n.raw, first: (((r.user || {}).name || {}).firstName) || "" };
  }

  function block() {
    const g = CFG.google_web, a = CFG.apple_web; if (!g && !a) return "";
    return `<div class="au-sso" id="sso"><p class="au-or"><span>or continue with</span></p><div class="au-sso-btns">${g ? '<div id="sso-google" class="sso-google" aria-label="Continue with Google"></div>' : ""}${a ? '<button type="button" class="at-btn sso-apple" id="sso-apple">Continue with Apple</button>' : ""}</div>
      <div id="sso-name" class="sso-name" hidden></div><p id="sso-msg" class="sso-msg" role="status"></p></div>`;
  }
  async function wire() {
    if (CFG.google_web) {
      try {
        await googleFlow((cred, raw) => finish("/auth/google", "credential", cred, raw));
        google.accounts.id.renderButton($("#sso-google"), { theme: "outline", size: "large", shape: "pill", text: "continue_with", width: 320 });
      } catch (e) { $("#sso-google").outerHTML = `<p class="sso-msg bad">Google sign-in could not load here. You can still use your email.</p>`; }
    }
    const ab = $("#sso-apple");
    if (ab) ab.onclick = async () => {
      say(""); ab.disabled = true;
      try { const r = await appleFlow(); const body = { identity_token: r.token, nonce: r.raw, invite: (document.querySelector("[name=invite]") || {}).value || "", first_name: r.first };
        try { SESSION = await api("/auth/apple", { method: "POST", body }); }
        catch (e) { if (e.status === 428 && e.code === "first_name_required") { SESSION = await api("/auth/apple", { method: "POST", body: { ...body, first_name: await askFirstName() } }); } else throw e; }
        await celebrate("Welcome."); await enterApp();
      } catch (e) { say(e && e.error === "popup_closed_by_user" ? "" : (e && e.message && e.message !== "blocked" ? e.message : "Apple sign-in could not load here. You can still use your email."), true); }
      finally { ab.disabled = false; }
    };
  }
  for (const name of ["login", "register"]) {
    const orig = pages[name];
    pages[name] = async function (...a) { await orig.apply(this, a); const form = main.querySelector("form.au-form"); if (form) { form.insertAdjacentHTML("afterend", block()); wire(); } };
  }

  /* Settings: link Google to the signed-in account, and delete the account with Google when there is no password to type. */
  const origSettings = pages.settings;
  pages.settings = async function (...a) {
    await origSettings.apply(this, a);
    if (!CFG.google_web || !SESSION) return;
    const host = $("#se-account"); if (!host) return;
    host.insertAdjacentHTML("beforeend", `<div class="se-sso"><b>Google</b><p class="at-lead">${SESSION.google_linked ? "Google is linked to this account." : "Link Google to sign in with it next time."}</p><div id="se-google"></div>
      ${SESSION.google_linked ? '<button class="at-btn danger" type="button" id="se-gdel">Delete my account with Google</button><div id="se-gdel-btn"></div>' : ""}<p class="sso-msg" id="sso-msg" role="status"></p></div>`);
    const act = async (path, after) => {
      try { await loadScript(GSI); const n = await nonce("google");
        google.accounts.id.initialize({ client_id: CFG.google_web.client_id, nonce: n.hashed, ux_mode: "popup", callback: r => api(path, { method: "POST", body: { credential: r.credential, nonce: n.raw } }).then(after).catch(e => say(e.message, true)) });
        return true; } catch (e) { say("Google could not load here.", true); return false; }
    };
    if (!SESSION.google_linked && await act("/auth/google/link", () => { SESSION.google_linked = true; toast("Google linked"); route(); })) google.accounts.id.renderButton($("#se-google"), { theme: "outline", size: "large", shape: "pill", text: "continue_with", width: 280 });
    const del = $("#se-gdel");
    if (del) del.onclick = async () => {
      if (!confirm("This permanently deletes your account, wardrobe, outfits and photos. Continue by confirming with Google.")) return;
      if (await act("/auth/google/delete-account", () => { SESSION = null; document.body.dataset.auth = "out"; location.hash = "#/"; toast("Account deleted"); })) google.accounts.id.renderButton($("#se-gdel-btn"), { theme: "filled_black", size: "large", shape: "pill", text: "continue_with", width: 280 });
    };
  };
})();
