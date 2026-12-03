# Sign in with Apple, Google and phone OTP: status BLOCKED (not built, no buttons shipped)

**Email + password (Argon2id, CSRF, rate limits, Keychain-mirrored session) is the only sign-in method that exists.** The app shows no Apple, Google or phone button, because a button that cannot complete a real, verified login would be fake. This is deliberate. They need things only the owner can create, and security-critical code that cannot be executed here (no FastAPI, no Xcode, no provider sandbox) must not be shipped unverified.

## What each needs from the owner
| Method | Owner must provide | Then implement and test |
|---|---|---|
| Sign in with Apple | Apple Developer account: enable the *Sign in with Apple* capability on `com.mouryadusi.oftly` (entitlement), a Services ID if the web app also uses it | iOS: `ASAuthorizationAppleIDProvider` -> send `identityToken` + nonce to `POST /api/auth/apple`. Backend: verify the JWT signature against Apple's JWKS (`https://appleid.apple.com/auth/keys`), `iss`, `aud` = bundle ID, `exp`, and the nonce; link by `sub` (the email may be a private relay or absent). Handle "Hide My Email". **Apple requires in-app account deletion and token revocation** (`/auth/revoke`) when an Apple-linked account is deleted |
| Google | A Google Cloud OAuth client (iOS client ID + reversed client ID URL scheme), consent screen configured | iOS: GoogleSignIn SDK (a new third-party dependency: update the privacy manifest and disclosures) -> ID token to `POST /api/auth/google`. Backend: verify with Google's certs, `aud` = your client ID, `iss`, `exp`, `email_verified`; link by `sub` |
| Phone number + OTP | An SMS/verification provider account (e.g. Twilio Verify), sender registration, a budget | Backend: E.164 normalisation, per-number and per-IP rate limits, resend cooldown, short expiry, attempt limit, hashed codes, no code in logs; iOS: country picker + OTP entry. Cost, abuse (SMS pumping) and regional sender rules apply |
| Email verification | An outbound e-mail provider (SMTP/API key) | Verification link or code at sign-up; accounts stay "unverified" until confirmed. The server never marks an account verified without it |

## Design constraints already met by the current code
Accounts are keyed by email; adding provider identities needs a `identities(provider, subject, user_id)` table in `accounts.db` (an additive migration), one account per verified identity, and an explicit linking flow so two providers never silently merge on an unverified email.
If Apple sign-in is added, App Store Guideline 4.8 applies to any other third-party login (Google): an equivalent privacy-preserving option such as Sign in with Apple must be offered.
The owner can send the credentials/entitlements through their own secure channel; never commit them.
