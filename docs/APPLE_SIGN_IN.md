# Sign in with Apple

**Status.** Implemented in code and unit-tested against locally generated signing keys. **Not verified with Apple**: it has never run on a device or against Apple's real keys. It is **off by default** (`OFTLY_APPLE_SIGNIN` unset), so the app shows no Apple button until you turn it on.

## How it works (native iOS flow)
1. The app asks the server for a one-time nonce (`GET /api/auth/apple/nonce`) and gives Apple its SHA-256.
2. The person approves in Apple's sheet. Apple returns a signed identity token.
3. The app sends the token and nonce to `POST /api/auth/apple`. The server checks: RS256 signature against Apple's public keys (`appleid.apple.com/auth/keys`), issuer, audience = your bundle ID, expiry, `sub`, nonce = SHA-256 of a nonce it issued, and that nonce is unused (then it is consumed: no replay).
4. Known `sub` → signed in (same session cookie and Keychain mirror as a password login). New `sub` → account created. **First name is required**; Apple only reports it the first time, so if it is missing the app asks and re-sends the same token (the server answers 428 without consuming the nonce). Age is confirmed on the app's existing age screen.
5. **No secret exists in the app or the repository.** The native flow needs only Apple's public keys and the bundle ID.

## Account rules and why
* **No automatic linking by email.** If Apple's email already belongs to a password account the server refuses (409). Anyone can register somebody else's address without proof (OFTLY does not verify email yet), so auto-linking would let them inherit the real owner's Apple sign-in. The person signs in with the password and links Apple inside the app (`POST /api/auth/apple/link`, needs a session). The in-app "link" button is **not built yet**; the endpoint exists and is tested.
* Apple-only accounts get an unguessable random password, so password login is impossible until they use "Forgot password" (which then makes it possible). An account without a shared email gets an address ending `@users.oftly.invalid` (cannot receive mail).
* Accounts that need an invite code: the Apple button is hidden (the Apple sheet has nowhere to type one).
* **Deleting an Apple account** needs no password: Settings > Delete my account shows "Confirm with Apple" (`POST /api/auth/apple/delete-account`); the identity must belong to that account. Same erasure as the password route.

## What you must do (owner actions)
1. Apple Developer > Certificates, Identifiers & Profiles > Identifiers > `com.mouryadusi.oftly`: enable **Sign in with Apple**. (`ios/OFTLY/OFTLY.entitlements` is generated from `project.yml`; with automatic signing and `-allowProvisioningUpdates`, Xcode can enable the capability for a team Admin.)
2. Set `OFTLY_APPLE_SIGNIN=1` on the server (`OFTLY_APPLE_AUDIENCE` only if the bundle ID changes). The server must be able to reach `appleid.apple.com` (public keys, cached an hour).
3. Test on a device or a simulator signed into an Apple ID: new account, sign out, sign in again, delete account.
4. **Decide before enabling: token revocation.** Apple's account-deletion rules for apps with Sign in with Apple expect the app to revoke the Apple tokens when an account is deleted (Apple's REST API `POST https://appleid.apple.com/auth/revoke`). That needs a Sign in with Apple **private key (.p8)**, its Key ID and your Team ID to sign a client-secret JWT (ES256), and the phone's `authorizationCode`. **Not implemented** (it needs your key and could not be tested here). Until it is, deleting an account removes everything on OFTLY's side but does not tell Apple; read Apple's current guidance and either implement it or accept the review risk. Never put the key in the repository.
5. App Store privacy answers: add that sign-in identifiers/email/name may come from Apple if you enable it. The Privacy Policy (v2.2.0) already says so.

## Tests
`tests/test_apple_signin.py`: 30 PASS offline (real RSA signatures; tamper, wrong key, `alg: none`, HS256, wrong issuer/audience, expiry, future `iat`, unknown key, key rotation refetch, keys unreachable, nonce replay/expiry, new/returning user, first-name retry, no auto-link, invite, link, delete by the owner only). iOS: nonce hash vector and model decoding written, NOT RUN. Apple's real tokens and the authorisation sheet: NOT TESTED.
