# Android readiness

**No Android project exists in this release** (same npm/toolchain limits as iOS; no Android SDK was available). The PWA installs from Chrome/Samsung Internet and is the supported path today.

Ready: manifest with 192/512 and maskable icons, service worker, install prompt handling, responsive layouts audited at 280–1440 px in emulation (not on real Samsung/Pixel devices).

Options when the owner wants Play Store presence: a Trusted Web Activity (Bubblewrap/PWABuilder) around the hosted HTTPS site, which needs Digital Asset Links on the domain and a Play Developer account; or a Capacitor wrapper. Prepare the Data safety form, Privacy Policy URL and signed release keystore (never commit it).
