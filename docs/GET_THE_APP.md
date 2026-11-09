# Get the App: what exists

* **Installable web app (PWA): available.** Manifest and icons, a service worker (`frontend/sw.js`) that caches only the app shell, an install button on `#/app` (shown only when the browser offers installation) and written steps for iPhone/iPad, Android/Chrome, Samsung Internet and desktop. Verified in headless Chromium only (`tests/frontend/pwa_check.py`), not on iOS Safari or Android devices.
* **A PWA is not a native app.** The page says so. It needs a network to talk to the server; offline it opens the shell and states that it cannot reach OFTLY.
* **iOS / Android store apps: planned, not published.** No store link is invented. To add real links later, put the URL into `stores.ios` / `stores.android` in `frontend/content.js`. A button appears only if the URL starts with `https://apps.apple.com/` or `https://play.google.com/store/apps/`.
