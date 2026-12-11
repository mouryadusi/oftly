# Web sign-in with Google and Apple

Both buttons are **off until you configure them**. With nothing set, the login and register pages show only the email form, and the server answers 404 on the provider endpoints.
No secret is needed by either flow: the server verifies the provider's signed token with the provider's public keys. Only public identifiers are required.

## Google
1. Google Cloud Console → APIs & Services → Credentials → *Create OAuth client ID* → type **Web application**.
2. Add your site origin (for example `https://oftly.onrender.com`) under *Authorised JavaScript origins*. No redirect URI is needed for the popup button.
3. Set on the server: `OFTLY_GOOGLE_CLIENT_ID=<the client id>`.

What the server does when it is set: serves `GET/POST /api/auth/google…`, adds `https://accounts.google.com/gsi/…` to the Content-Security-Policy (only then), and switches
Cross-Origin-Opener-Policy to `same-origin-allow-popups` (Google's popup needs it). Without it, the strict policy stays.

## Apple (web)
Needs a paid Apple Developer account. The iOS app already uses `OFTLY_APPLE_SIGNIN=1`.
1. Certificates, Identifiers & Profiles → Identifiers → *Services IDs* → create one (for example `com.mouryadusi.oftly.web`), enable *Sign in with Apple*, and configure the domain and an **https return URL**.
2. Set on the server: `OFTLY_APPLE_SIGNIN=1`, `OFTLY_APPLE_WEB_CLIENT_ID=<the Services ID>`, `OFTLY_APPLE_WEB_REDIRECT=<the https return URL>`.

The Services ID is added to the accepted token audiences next to the iOS bundle id. A non-https redirect URL is never offered to the browser.

## Rules both follow
- One provider identity maps to one OFTLY account. An email that already belongs to a password account is **never auto-linked**; the person signs in with the password and links the provider from Settings.
- A Google email is used for a new account only when Google reports it as verified.
- Every sign-in uses a single-use, server-issued nonce, so a captured token cannot be replayed.
- A provider-only account can delete itself by re-confirming with that provider (Google: Settings; Apple: in the iOS app).

## Verification status
- Verified here: token verification, nonce replay, account rules, deletion, link, headers, `/auth/config` (tests/test_google_signin.py, tests/test_apple_signin.py: real RSA signatures, endpoint functions through a FastAPI stand-in).
- Verified here in Chromium: buttons appear only when configured; an unreachable provider script is reported honestly (tests/web_flows signin).
- **NOT verified:** the HTTP routing and CSRF layer (FastAPI is not installable here), Google's and Apple's real keys and real tokens, and the provider buttons in a real browser with network access.
  Test on staging with your client id before relying on it.
