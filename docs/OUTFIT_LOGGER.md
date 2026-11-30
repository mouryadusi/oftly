# Smart Outfit Logger (OFTLY 2.4 / brief 5.2)

Flow: Log Today's Outfit -> photo (camera or upload, JPG/PNG, 8 MB, optional past date up to 60 days) -> `outfit_extract.analyse` finds garments and cuts each out -> each is matched to the closet or marked new or marked "needs confirmation" -> if nothing needs confirmation and the outfit is complete, it is recorded at once; otherwise one confirmation screen.

## Rules
- Nothing is written to the closet, outfits or calendar until a plan is committed (one transaction; cut-out files moved, not copied, and put back on failure).
- Only individual garments become closet items. The photo itself is stored once, privately, and served only to its owner.
- Matching: same garment group + cut-out fingerprint within the extractor's threshold = matched (existing record reused). Colour-only similarity, low confidence (<60%), or a partly visible garment = needs confirmation. No similar item = new.
- Outfit: built from the individual item ids via the existing `save_outfit` (same combination reuses the same outfit). Needs at least two garments and a complete outfit (shoes + dress, or shoes + top + bottom) unless the person explicitly allows an incomplete one.
- Worn: calendar row `worn=1` with the date and the UTC time (`worn_at`), feedback `wear`. The same outfit on the same day is recorded once.
- Repeats: the same photo (hash, or near-identical picture) never creates a second log; the database enforces it with a unique index on live photo hashes.
- A matched garment that was marked laundry/retired is set available again and the person is told.
- Corrections: `PATCH /api/log-outfit/{id}` replaces the garments; `DELETE` undoes the log and removes only what that log created (calendar entry, outfit if unused, garments if unused elsewhere).
- Weekly tracker: `GET /api/history/week` and the Planner section.

## Limits
See ISSUES.md ISS-053 to ISS-056. In short: needs an operator model, colour/shape matching only, limited attributes, unverified on a real server/device.
