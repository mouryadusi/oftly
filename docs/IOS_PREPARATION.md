# iOS preparation

**No native iOS project exists in this release.** Generating a genuine one needs Xcode and either Swift sources or the Capacitor CLI, which needs npm; npm was blocked in the build environment and no macOS/Xcode was available. A skeleton that has never been built would be a fake deliverable, so none is shipped.

What is ready: manifest and icons, standalone display, safe-area CSS (`env(safe-area-inset-*)`), 16px inputs (no iOS zoom), service worker, and `IPHONE_TESTING.md` for testing the PWA in Safari.

Steps for the owner (not done or verified here):
1. Mac with Xcode, an Apple Developer account (paid), a final bundle id.
2. Decide architecture: a Capacitor/WKWebView wrapper around the hosted HTTPS site, or a Swift app against the API. Apple may reject thin wrappers that add nothing (App Review 4.2); plan native value (camera/photo picker, share sheet, notifications).
3. Host the backend on HTTPS with a stable domain; cookies need `OFTLY_COOKIE_SECURE=1`. Cookie auth inside WKWebView needs testing.
4. App Privacy label, a live Privacy Policy URL and Support URL (`#/privacy`, `#/help` after legal review), screenshots, TestFlight.

## Strategy assessment (framework inspected: vanilla-JS single-page app + FastAPI, cookie sessions with CSRF, no bundler)
* **Capacitor is compatible** as a thin shell loading the hosted HTTPS site (`server.url`), because there is no build step to integrate and auth is cookie-based. Cookie auth inside WKWebView/Android WebView must be tested (SameSite, third-party cookie rules).
* A shell that only shows the website risks App Review 4.2 rejection; plan genuinely native value (camera/photo picker, share sheet).
* Needs: HTTPS domain, `OFTLY_COOKIE_SECURE=1`, account deletion (exists: Settings), live Privacy Policy and Support URLs (after legal review), app icons/splash (PWA icons exist; native sets are not generated), privacy labels, signing identities. Do not claim readiness until each is checked on a real build.
