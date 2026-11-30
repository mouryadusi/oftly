# OFTLY privacy: what the software does

This describes the behaviour of the code. The in-app Privacy and Terms pages are **drafts** and need legal review before public release; nothing here is legal advice, and it does not name a legal entity because none exists in the repository.

## What is collected
| Data | Why | Stored where | Removed by |
|---|---|---|---|
| Email, display name | Sign-in and recovery | `accounts.db` | Account deletion |
| Password | Sign-in | Only an Argon2id hash | Account deletion |
| Age band (under 13 / 13 to 17 / 18 plus) | Age gate; no birth date is ever asked or stored | `accounts.db` | Account deletion |
| Wardrobe items, photos, outfits, diary, preferences | The product | The account's own folder | "Delete my wardrobe data" or account deletion |
| Original outfit photos (outfit logger) | Re-reading a photo later | Private folder, served by no route | Deleting the log, wardrobe data, or account |
| Sessions | Staying signed in | Hash only, user-agent text truncated to 120 chars | Logout, expiry, deletion |
| Audit log | Detecting abuse | Event, time, keyed hash of IP | Automatically after 90 days (configurable) |

## What is not collected
No analytics, ads, third-party trackers or fingerprinting. **No keystroke tracking**: the only key handlers in the front end are navigation shortcuts (arrow keys, Enter, Alt+A, skip-intro); they record and send nothing, and form fields are sent only when you submit them. Passwords, tokens and request bodies are never logged. Photos are never sent to an AI service; recognition runs locally with a model the operator supplies (none is shipped).

## IP addresses
* IPs are used in memory for rate limits and are not stored in plain form. The audit log keeps only an HMAC tag (secret from `OFTLY_AUDIT_SALT` or a generated file), so entries can be compared but not read back as addresses.
* No API response contains an IP address, and one account can never see another's data.
* **Unavoidable infrastructure processing:** your host, reverse proxy, tunnel or CDN will see client IPs and may log them under their own policies. Configure those logs and state their retention in your published privacy policy. This repository cannot do that for you.

## Weather
Off by default. When switched on, only a place name is sent to Open-Meteo.

## Children
Under-13 sign-up is refused during registration. Ages 13 to 17 are recorded as a band only; the app does not currently change behaviour for that band, so do not describe it as having teen-specific protections. Whether and how a children's-privacy regime (for example COPPA or the UK Age Appropriate Design Code) applies to your deployment is a legal question for you.

## Your controls
Export (the "Your data" section of Settings): JSON of everything held about you, plus a ZIP with photos. Delete wardrobe data. Delete the account (password-confirmed). Weather toggle. Learning toggles for colour pairing and ignored pairs.

## Backups
A deleted account is removed from live data immediately and from older backups only when those expire. State your backup retention in your policy.

## Consent
There is no marketing email list and no waitlist, so there is nothing to unsubscribe from. If one is added later it needs consent records and a working unsubscribe before use.
