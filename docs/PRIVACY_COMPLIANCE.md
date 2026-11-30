# Privacy compliance report (4.0)

**Not legal advice. Nothing here is a legal approval or certification. The owner must have the Privacy Policy and Terms reviewed and approve them before submission.** Apple's rules cited below were checked against Apple's pages on 2026-11-25 only where stated; re-read the live App Review Guidelines at submission.

## 1. Data collection inventory (what the code does)
| Data | Purpose | Linked to user | Where | Retention | Deleted by |
|---|---|---|---|---|---|
| Email | Account, recovery | Yes | `accounts.db` | Until account deletion | Account deletion |
| Display name (optional) | Greeting | Yes | `accounts.db` | Same | Same |
| Password | Sign-in | n/a | Argon2id hash only | Same | Same |
| Age band | Age gate | Yes | `accounts.db` | Same; no birth date | Same |
| Garments, outfits, diary, preferences, learned colour pairs | The product | Yes | Account folder | Until deleted | Wardrobe deletion or account deletion |
| Photos (garments; original outfit photos if the web logger is used) | The product | Yes | Account folder; originals in a folder no route serves | Until deleted | Same |
| Sessions | Staying signed in | Yes | Hash only | 7 days idle, 30 absolute | Logout, expiry, deletion |
| Security audit log | Abuse detection | Pseudonymous | Event, time, keyed hash of IP | 90 days | Automatic |
| IP address | Rate limits | n/a | Memory only; hashed in audit log | Not stored in plain form | n/a |
Not collected: location (photos are stripped of GPS), contacts, advertising ID, analytics, crash reports, keystrokes, payment data.

## 2. Retention and deletion policy (as implemented)
* Wardrobe data deletion removes garments, outfits, history, logs, photos and original photos at once. Account deletion (password-confirmed, available in the iOS Settings screen and the web) removes the whole account folder, sign-in and sessions at once.
* **Backups** keep deleted data until they expire. The operator must choose and publish a backup retention period (suggested: 30 days) and rotate accordingly.
* Support email, if the owner handles requests, is outside the software.

## 3. Third parties and SDKs
iOS app: **no third-party SDKs or packages** (checked by `tests/test_ios_contract.py`). Back end: FastAPI, uvicorn, python-multipart, Pillow, httpx, argon2-cffi (self-hosted libraries, no data leaves). Optional weather (web app only, off by default) sends a place name to Open-Meteo; the iOS app has no weather feature. Operator-chosen services: hosting provider, certificate issuer (Caddy/Let's Encrypt), SMTP provider for reset emails. Each will see data in transit or metadata (IP addresses at the host and proxy), which the policy must state.

## 4. Age band and children (issues for counsel)
* The app asks for an age range, never a birth date, and refuses sign-up for under 13 (nothing is stored on refusal; tested).
* **Weaknesses to review:** the picker lists "Under 13" and the form says under-13s cannot sign up, so a child can pick another range. Regulators such as the FTC favour a *neutral* age screen that does not reveal the threshold. Whether that matters depends on the audience and legal advice; the current design is simple, transparent and easy to bypass.
* **COPPA (US)** applies to services directed to children or with actual knowledge of under-13 users. **GDPR Article 8 (EU/UK)** sets a digital age of consent between 13 and 16 depending on the country, so 13 to 15 year olds in some countries may need parental consent. The 13 to 17 band currently changes nothing in the app.
* Apple's Age Rating questionnaire is answered by the owner. Based on the features (no user-to-user content, no web browsing, no purchases) a low rating is likely, but do not submit that without answering the questionnaire yourself.
* Not claimed: parental consent flow, teen-specific protections, kids-category eligibility.

## 5. Apple requirements checklist
| Requirement | State |
|---|---|
| Privacy policy URL | Draft text exists in the app (`#/privacy`); owner must approve and host it at the production domain |
| Terms of Service | Draft (`#/terms`); owner approval needed |
| Account deletion in app (5.1.1(v)) | Implemented in iOS source (not run) |
| Privacy manifest | `ios/OFTLY/Resources/PrivacyInfo.xcprivacy`: no tracking, no tracking domains, no required-reason API use (checked by text search of the Swift code), four collected data types for App Functionality |
| Camera permission string | `NSCameraUsageDescription` set. No photo-library string: `PhotosPicker` runs out of process and needs none, and declaring unused permissions risks review questions |
| Tracking (ATT) | Not used; no `NSUserTrackingUsageDescription` |
| App Privacy answers | Contact info (email, name), User content (photos, other user content): linked to user, App Functionality, no tracking. Owner must confirm in App Store Connect |
| Export compliance | `ITSAppUsesNonExemptEncryption` false (standard HTTPS only). Owner confirms |

## 6. Owner approvals required
Privacy Policy, Terms, age-gate design, backup retention period, support contact, Apple questionnaires. Record the approver and date here before submission: ______.
