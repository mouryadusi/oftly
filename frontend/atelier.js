/* OFTLY Atelier: scroll reveal, the signed-out landing page, and small shared UI helpers.
   Loaded last. Overrides pages.welcome (landing). Uses app.js globals (pages, main, esc) at call time.
   Illustrations here are drawings, not photographs: the landing shows no one's real wardrobe. If licensed photographs are placed at
   /img/hero-1.jpg and /img/hero-2.jpg they replace the drawings automatically (see docs/WEB_REDESIGN.md). */
(() => {
  "use strict";
  const calm = () => document.documentElement.dataset.motion === "none" || document.documentElement.dataset.motion === "reduce" || matchMedia("(prefers-reduced-motion: reduce)").matches;

  /* ---------- reveal on scroll ---------- */
  let io;
  function reveal(scope) {
    const els = (scope || document).querySelectorAll(".rv:not(.in),.rv-img:not(.in)");
    if (calm() || !("IntersectionObserver" in window)) { els.forEach(e => e.classList.add("in")); return; }
    io = io || new IntersectionObserver(es => es.forEach(e => { if (e.isIntersecting) { e.target.classList.add("in"); io.unobserve(e.target); } }), { rootMargin: "0px 0px -8% 0px", threshold: .08 });
    els.forEach(e => io.observe(e));
  }
  window.OFTLY_REVEAL = reveal;
  new MutationObserver(() => reveal(document.getElementById("main"))).observe(document.getElementById("main"), { childList: true });

  /* ---------- garment drawings (flat, honest illustrations) ---------- */
  const SH = {
    top: "M30 18 L10 34 L20 48 L30 42 L30 104 L70 104 L70 42 L80 48 L90 34 L70 18 Q50 32 30 18Z",
    bottom: "M30 12 L70 12 L74 108 L54 108 L50 48 L46 108 L26 108Z",
    shoe: "M12 66 L42 62 L54 76 Q80 78 94 90 L94 102 L12 102Z",
    coat: "M34 14 L12 30 L16 62 L28 56 L28 108 L72 108 L72 56 L84 62 L88 30 L66 14 L58 28 L50 20 L42 28Z",
    dress: "M38 12 L62 12 L66 40 L82 108 L18 108 L34 40Z",
    bag: "M26 46 H74 L80 104 H20Z M36 46 Q36 18 50 18 Q64 18 64 46",
  };
  const piece = (k, fill, stroke = "rgba(41,39,34,.55)") => `<svg viewBox="0 0 100 120" aria-hidden="true"><path d="${SH[k]}" fill="${fill}" stroke="${stroke}" stroke-width="1.6" stroke-linejoin="round"/></svg>`;
  const E = { cream: "#EFE6D6", navy: "#2E3A4F", sand: "#C9B79C", sage: "#78816C", char: "#3A3732", taupe: "#A58B75", white: "#FBF9F5", camel: "#B58C5E" };

  /* ---------- landing ---------- */
  const heroSlot = (n, cls, fallback) => `<div class="lp-arch ${cls} rv-img" data-slot="${n}">${fallback}<img src="/img/hero-${n}.jpg" alt="" loading="eager" hidden onload="this.hidden=false;this.previousElementSibling&&(this.previousElementSibling.style.display='none')" onerror="this.remove()"></div>`;
  const tile = (k, fill, bg, label) => `<div class="lp-item" style="background:${bg}">${piece(k, fill)}<small>${label}</small></div>`;

  function landing() {
    document.body.dataset.page = "landing";
    main.innerHTML = `<div class="lp">
    <section class="lp-hero" aria-labelledby="lp-h">
      <div class="lp-copy">
        <p class="at-eyebrow rv">Your personal stylist</p>
        <h1 id="lp-h" class="rv" style="--d:1">Rediscover<br>your <em>wardrobe.</em></h1>
        <p class="at-lead rv" style="--d:2">Create new outfits from the clothes you already own. Add your pieces once, and OFTLY styles them for the day, the weather and the occasion.</p>
        <div class="lp-cta rv" style="--d:3"><a class="at-btn primary lg" href="#/register">Build My Wardrobe</a><a class="at-btn lg" href="#how" data-scroll="how">Explore How It Works</a></div>
        <p class="lp-note rv" style="--d:4">Free to start. Your photos stay private to your account.</p>
      </div>
      <div class="lp-plate rv" style="--d:2" role="img" aria-label="Illustration of a styled outfit: a cream shirt, navy trousers and a camel coat">
        ${heroSlot(1, "a", `<svg viewBox="0 0 200 250" preserveAspectRatio="xMidYMid meet"><g transform="translate(4 40) scale(.9)">${piece("top", E.cream).replace(/<\/?svg[^>]*>/g, "")}</g><g transform="translate(4 128) scale(.9)">${piece("bottom", E.navy).replace(/<\/?svg[^>]*>/g, "")}</g></svg>`)}
        ${heroSlot(2, "b", `<svg viewBox="0 0 200 250" preserveAspectRatio="xMidYMid meet"><g transform="translate(38 52) scale(1.25)">${piece("coat", E.camel).replace(/<\/?svg[^>]*>/g, "")}</g></svg>`)}
        <div class="lp-tag"><b>Dressed for a dinner out</b>Cream shirt, navy trousers, camel coat. Example look.</div>
      </div>
    </section>

    <div class="lp-band"><p class="rv">Style more. <em>Buy less.</em> The best outfit is usually already hanging in your wardrobe.</p></div>

    <section class="lp-sec" id="how" aria-labelledby="how-h">
      <header><p class="at-eyebrow rv">How it works</p><h2 id="how-h" class="rv" style="--d:1">Three steps from <em>closet</em> to confident.</h2></header>
      <div class="lp-steps">
        <div class="lp-step rv"><span class="n">01</span><h3>Add what you own</h3><p>Take a photo, upload from your gallery, paste a product link, or type it in. Your real photo is always kept.</p></div>
        <div class="lp-step rv" style="--d:1"><span class="n">02</span><h3>See it styled</h3><p>OFTLY builds outfits only from your own pieces, explains each choice in plain words, and lets you swap any item.</p></div>
        <div class="lp-step rv" style="--d:2"><span class="n">03</span><h3>Plan and wear</h3><p>Save looks, plan the week on a calendar, and log what you wear so your suggestions keep getting better.</p></div>
      </div>
    </section>

    <section class="lp-sec lp-closet" aria-labelledby="cl-h">
      <div class="lp-copy"><p class="at-eyebrow rv">Your digital wardrobe</p><h2 id="cl-h" class="rv" style="--d:1">Every piece, <em>one calm place.</em></h2>
        <p class="at-lead rv" style="--d:2">Browse by category, search by name or colour, filter by occasion, and see what you have not worn in a while. Edit or remove anything in a tap.</p></div>
      <div class="lp-frame rv" style="--d:2" aria-label="Illustration of the wardrobe screen">
        <div class="lp-frame-bar"><i></i><i></i><i></i><span style="margin-left:.4rem">Example only: your own photos appear here</span></div>
        <div class="lp-chips"><span class="on">All</span><span>Tops</span><span>Bottoms</span><span>Outerwear</span><span>Shoes</span><span>Bags</span></div>
        <div class="lp-grid">
          ${tile("top", E.cream, "#EFEAE2", "Cream shirt")}${tile("bottom", E.navy, "#E5E3DE", "Navy trousers")}${tile("coat", E.camel, "#ECE4D8", "Camel coat")}
          ${tile("shoe", E.char, "#E8E5DF", "Leather shoes")}${tile("dress", E.sage, "#E6E9E0", "Sage dress")}${tile("bag", E.taupe, "#EFE7DD", "Tote bag")}
        </div>
      </div>
    </section>

    <section class="lp-sec lp-closet flip" aria-labelledby="lk-h">
      <div class="lp-copy"><p class="at-eyebrow rv">Outfit recommendations</p><h2 id="lk-h" class="rv" style="--d:1">A look, and <em>why it works.</em></h2>
        <p class="at-lead rv" style="--d:2">Each outfit comes with its colour story, the occasion it suits and a reason for every piece. Save it, wear it, add it to your planner, or replace a single item.</p>
        <div class="lp-cta rv" style="--d:3"><a class="at-btn primary" href="#/register">Start styling</a></div></div>
      <div class="lp-frame rv" style="--d:2" aria-label="Illustration of an outfit recommendation">
        <div class="lp-frame-bar"><i></i><i></i><i></i><span style="margin-left:.4rem">Example look</span></div>
        <div class="lp-look">${tile("top", E.white, "#EFEAE2", "")}${tile("bottom", E.navy, "#E5E3DE", "")}${tile("shoe", E.char, "#E8E5DF", "")}</div>
        <div class="lp-why"><span class="at-eyebrow">Smart casual · Mild day</span><b>Quiet confidence</b><p>Neutral top against a deep navy base keeps the palette calm. Dark shoes tie the look together.</p></div>
      </div>
    </section>

    <section class="lp-sec" aria-labelledby="st-h2">
      <header><p class="at-eyebrow rv">Personal styling</p><h2 id="st-h2" class="rv" style="--d:1">A stylist that <em>shows its working.</em></h2>
        <p class="at-lead rv" style="--d:2">OFTLY is rule-based, not a chatbot. It tells you what it looked at, and it never claims to know what it cannot see.</p></header>
      <ul class="lp-rules">
        <li class="rv"><b>Colour and balance</b><span>Colour harmony, neutrals and a focal point, worked out from the colours you entered.</span></li>
        <li class="rv" style="--d:1"><b>Occasion and formality</b><span>From casual to wedding, matched to how dressed-up each piece is.</span></li>
        <li class="rv" style="--d:2"><b>Weather, if you want it</b><span>Off until you switch it on. Only the place name is sent to the weather service.</span></li>
        <li class="rv" style="--d:3"><b>Your own taste</b><span>Saves, wears and “not for me” shape later suggestions. You can see and clear what it learned.</span></li>
      </ul>
    </section>

    <section class="lp-sec"><div class="lp-privacy rv"><p class="at-eyebrow">Private by design</p><h2>Your photos <em>stay yours.</em></h2>
      <p class="at-lead">Each account is isolated, photos are never used for advertising, and you can export or delete everything from your profile at any time.</p>
      <p><a class="at-btn" href="#/privacy">Read the privacy policy</a></p></div></section>

    <section class="lp-final"><p class="at-eyebrow rv">Ready when you are</p><h2 class="rv" style="--d:1">Dress from the wardrobe <em>you already have.</em></h2>
      <div class="lp-cta rv" style="--d:2"><a class="at-btn primary lg" href="#/register">Build My Wardrobe</a><a class="at-btn ghost lg" href="#/login">I already have an account</a></div></section>
    </div>`;
    main.querySelectorAll("[data-scroll]").forEach(a => a.addEventListener("click", e => { e.preventDefault(); const t = document.getElementById(a.dataset.scroll); if (t) t.scrollIntoView({ behavior: calm() ? "auto" : "smooth", block: "start" }); t && t.setAttribute("tabindex", "-1"); t && t.focus({ preventScroll: true }); }));
    document.title = "OFTLY: Rediscover your wardrobe";
  }
  const hook = () => { if (typeof pages !== "undefined") pages.welcome = landing; };
  hook();
  document.addEventListener("DOMContentLoaded", () => reveal());
})();
