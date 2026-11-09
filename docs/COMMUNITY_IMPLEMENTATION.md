# Community: status and implementation path

**Status in v0.5.0: not available.** The Community page (`#/community`) says so plainly. It shows no users, posts, likes, counts or activity, because none exist. Its only dynamic content is the signed-in user's own wardrobe summary from the existing `/api/insights`, which is never shared.

## What a real Community needs (none of it is built)
* **Identity:** opt-in public profile with a display name separate from the login email; default private.
* **Data model:** `posts`, `post_images`, `reactions`, `reports`, `blocks`, `follows`, kept in a shared database separate from the private per-account databases.
* **Privacy controls:** per-post visibility (private / followers / public), sharing outfits without original photos or with the user's consent per image, delete-my-posts-on-account-deletion, block and mute.
* **Safety:** image moderation or at least report queue, rate limits (existing limiter can be reused), abuse reports reviewed by a named human, community guidelines (drafted in `content.js`).
* **Legal:** updated Privacy Policy and Terms (user-generated content, takedown process), age rules, moderator contact. See `LEGAL_REVIEW.md`.
* **API:** new routes behind the existing `AuthGuard`/CSRF; no change to the private-wardrobe routes.
Until the owner decides to take on moderation and hosting costs, leaving this page honest is the safe choice.
