# Commercial, privacy and consent findings (2026-12-29)

Findings from the repository and the licence pages read so far. **Not legal advice and not a clearance.** Open items need a person's decision.

## Implemented and covered by executed tests (handler level)
- Per-account databases and photo folders; one account cannot read another's images (isolation tests).
- Account deletion removes the account folder and verifies it is gone; data export (`GET /api/export`) and encrypted backup (`/api/export/backup`).
- Uploads: size and pixel limits (40 MP guard before decoding), type validation, no file paths in errors, inference timeout and concurrency limits.
- Recognition never states brand or material; uncertain results are flagged, nothing is saved to the closet until the person confirms; their own category, name and colour edits always win over the model's.
- The Gemini free tier is not used for photos. No photo is used for training or evaluation without consent.
- iOS privacy manifest present (`ios/OFTLY/Resources/PrivacyInfo.xcprivacy`: no tracking; app-functionality data types). Checked by text search only; Apple's validator has not been run.

## Open (needs a decision or evidence)
| Topic | Finding | Needed |
|---|---|---|
| Grounding DINO weights | Apache-2.0 on the card; training-data terms (Objects365, GoldG, Cap4M) unverified | Legal view on the exact checkpoint, or NVIDIA's commercial variant |
| Fashion SigLIP | Card: Apache-2.0 (read 2026-12-13); fine-tuned from ViT-B-16-SigLIP (webli); training data not named; base-model terms unchecked | Read the base model's terms; legal view |
| SAM 2.1 | Apache-2.0; SA-V dataset terms not read | Record the answer |
| Optional external engine package | No licence known | Obtain a licence before any commercial release; app works without it |
| Evaluation photographs (Pexels) | Licence permits commercial use of the photo; **no model releases** for pictured people | Keep photos private, never commit or publish them; do not use them for training; get releases or use own-consent photos for anything shared |
| Privacy policy and support URLs | Drafts exist in `docs/`; no hosted URLs verified | You supply the hosted URLs and legal sign-off |
| Age rating, App Privacy answers | Prepared in `docs/APP_STORE_*`; not entered in App Store Connect | Your Apple account |
| Data protection (GDPR/UK, etc.) | Controls above exist; no DPIA, retention schedule review or processor agreements (hosting, mail) done | Legal/privacy review; choose hosting region |
| Dependency vulnerability scan, penetration test | Not performed (package hosts blocked here) | Run `pip-audit` and an independent test on your side |
