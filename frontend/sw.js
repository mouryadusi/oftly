/* OFTLY service worker: lets the app's own screens (HTML, CSS, JS, fonts, icons) open without a connection.
   PRIVACY RULE: it never stores anything about you. Requests to /api/, /media/ and every non-GET request are not touched at
   all (they go straight to the network), so no wardrobe data, photo, account detail or session information is cached.
   Strategy: network first, so you always get the newest screens when online; the cached copy is used only when the network fails.
   Bump VERSION whenever the shell file list changes. */
const VERSION = "oftly-shell-v12";
const SHELL = ["/", "/index.html", "/atelier.css", "/atelier.js", "/atelier-pages.js", "/atelier-more.js", "/fonts/Inter-Regular.woff", "/fonts/Inter-Medium.woff", "/fonts/Inter-SemiBold.woff", "/styles.css", "/v2.css", "/polish.css", "/mourya.css", "/opening.css", "/cats.css", "/cats.js", "/maison.css", "/extract.css", "/extract.js", "/log.css", "/log.js", "/diary.js", "/rail3d.js", "/wardrobe.js", "/wardrobe.css", "/styleme.js", "/opening.js", "/photos.js", "/motion.js", "/a11y.css", "/a11y.js", "/fx.js", "/content.js", "/pages.js", "/ui-auth.js", "/app.js", "/v2.js", "/guides.js",
  "/manifest.webmanifest", "/icons/icon-192.png", "/icons/icon-512.png", "/icons/apple-touch-icon.png",
  "/fonts/Fraunces.woff2", "/fonts/Fraunces-Italic.woff2", "/fonts/InstrumentSans.woff2",
  "/fonts/AtkinsonHyperlegible-Regular.woff2", "/fonts/AtkinsonHyperlegible-Bold.woff2"];
const NEVER = p => p.startsWith("/api/") || p.startsWith("/media/") || p.startsWith("/docs") || p.startsWith("/openapi");

self.addEventListener("install", e => {
  e.waitUntil(caches.open(VERSION).then(c => Promise.all(SHELL.map(u => c.add(u).catch(() => { /* a missing optional file must not block install */ })))).then(() => self.skipWaiting()));
});
self.addEventListener("activate", e => {
  e.waitUntil(caches.keys().then(keys => Promise.all(keys.filter(k => k !== VERSION).map(k => caches.delete(k)))).then(() => self.clients.claim()));
});
self.addEventListener("fetch", e => {
  const r = e.request, u = new URL(r.url);
  if (r.method !== "GET" || u.origin !== self.location.origin || NEVER(u.pathname)) return;          // not ours: browser handles it
  e.respondWith((async () => {
    try {
      const res = await fetch(r);
      if (res.ok && (SHELL.includes(u.pathname) || r.mode === "navigate")) { const c = await caches.open(VERSION); c.put(r.mode === "navigate" ? "/" : r, res.clone()); }
      return res;
    } catch {
      const c = await caches.open(VERSION);
      return (await c.match(r.mode === "navigate" ? "/" : r)) || new Response("OFTLY is offline and this screen has not been saved yet.", { status: 503, headers: { "Content-Type": "text/plain; charset=utf-8" } });
    }
  })());
});
