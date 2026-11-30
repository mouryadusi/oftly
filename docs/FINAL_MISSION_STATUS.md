# OFTLY: status against "The Final Product Vision" (2026-11-24)

Honest mapping of each section of the mission to what exists, what was built in this pass, and what is blocked. "Verified" means run in the authoring sandbox (headless Chromium, FastAPI stand-in, real SQLite, synthetic recognition model). Nothing here was run on a real server, an iPhone, or with a real vision model.

| # | Section | State |
|---|---|---|
| 1 | Feel / design | Existing ivory-charcoal-olive editorial identity kept. Design is subjective and was not re-judged by a human here; layouts pass the automated responsive (4 viewports x themes) and accessibility checks. |
| 2 | Digital wardrobe from photos | Built earlier (extractor + 5.2 logger): individual garments cut out, correction/approve/reject only where uncertain, honest "not detected" for attributes. **Blocked for real photos:** needs an operator-supplied segmentation model (ISS-053). Collar/sleeve/silhouette/fabric are NOT detected and not invented. |
| 3 | Personalisation | **Built this pass:** per-person colour-pairing learning (what you wear/like/reject with each colour), evidence threshold (3), bounded influence (max 5 points), on/off switch, forget per pairing, reset-all, shown in plain words in Style Memory. Item-level learning, stated preferences and disliked colours already existed. Not learned: occasions/"confidence" (no signal captured for it). |
| 4 | Recommendations | Existing engine (occasion, weather, formality, recents, feedback, laundry/retired, rejected combinations), now also using learned colour pairs. Explainable score parts incl. `colour_pairs`. |
| 5 | Outfit diary | **Built this pass:** month-view Diary (`#/diary`): any date opens; record by photo (date carried to the Log page), by saved outfit, or plan a future day; remove/undo without touching garments or saved outfits. Manual "wear" is now idempotent per day, timestamped and refuses future dates. |
| 6 | Fashion knowledge / datasets | Research and licence position already in DATASET_PLAN.md and MODELS_AND_LICENSES.md. No dataset or model is bundled, nothing scraped, no invented links or trends. |
| 7 | One coherent app | Today, Discover, Wardrobe, Style Memory, Recommendations, Planner (with weekly tracker), Diary, Search, Face-Off, Closet Refresh, Collections, extraction/logging all exist and are reachable from navigation or Profile. |
| 8 | Design excellence | See 1. Tablet/desktop/phone layouts checked by automated audit only. |
| 9 | Engineering | Auth, per-account DBs, validation, rate limits, account deletion (`DELETE /api/auth/account`), export and data deletion exist. Private photos are never served from `/media`. |
| 10 | Testing | See QA_REPORT.md. Real-server, real-phone and real-model testing: **not possible here.** |
| 11 | App Store | **Not ready, and not claimed to be.** Needs: an Apple Developer account, Xcode/macOS build of the native shell, App Store privacy labels, a hosted production backend with HTTPS, a recognition model, and review of LEGAL_REVIEW.md. See IOS_PREPARATION.md. No iOS build was produced. |
| 12 | Final responsibility | Limitations listed in ISSUES.md; nothing was pushed, published or paid for. |
