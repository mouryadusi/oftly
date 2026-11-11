# OFTLY 2.0: redesign, discovery and stylist features

Version 2.0.0. Written 6 November 2026. Everything below states what exists, what was executed, and what was not.

## What changed for the person using it
- **Five tabs**: Today, Discover, Wardrobe, Planner, Profile (bottom bar on phones, top bar on desktop). Saved outfits live under Planner, Collections/Face-Off/Closet Refresh/Style memory/guides/settings/help under Profile.
- **Today**: greeting, large outfit imagery, a plain-language "why" (no scores), Wear this / Save (animated heart) / Shuffle / Replace one piece / Why this works (bottom sheet), an "Ask for a look" box, weather line, and inspiration modules computed from the person's own wardrobe (most versatile pieces, colours to try, three ways to wear one top, this week's edit).
- **Discover**: masonry feed of 32 hand-written looks, category chips, keyword search with recent searches and suggestions, save to collections from anywhere in the feed, share. Opening a look shows how much of it the person's own wardrobe can make: exact / close / stand-in, and every missing piece marked as missing. "Save this as an outfit" appears only when every required piece is owned.
- **Collections**: default set (Everyday Style, College Fits, Future Purchases, Minimal Wardrobe, Special Occasions), create, rename, set cover, move, remove, delete.
- **Wardrobe**: masonry grid, category chips, search, one filter sheet (colour, brand, occasion, style, formality, favourites, not worn recently, status, sort) with a count.
- **Item page**: photo, facts (brand, colour, fabric, style, formality, occasions, price, cost per wear, date added, wear history), care text only when a fabric is recorded, "How to style this" (three real outfits), "Your style opportunities" (best partners with reasons), edit form.
- **Ask the stylist**: a sentence such as "Style my white shirt for work" is read for an occasion, a direction (more casual / more elegant) and one owned item. It states what it understood and builds outfits with the same engine as Style Me.
- **Face-Off**: two different outfits from the wardrobe, the engine's suggestion and reason, the person's own pick saved separately; picks feed Style Me as likes.
- **Closet Refresh**: underused pieces, other ways to wear a favourite, gaps and duplicates. No products are invented.
- **Style memory**: what the learning engine holds from the person's own signals, stated preferences, and a clear button.
- **Style guides**: eight short written guides (fabrics, white shirt, denim fits, shoes, colour, capsule wardrobe, garment care, occasions).
- **Importer speed**: see below.
- **Identity**: new original icon (italic "o" with an olive dot, rendered from the bundled Fraunces), ivory/charcoal palette with dark mode, five-step skippable onboarding (plus the optional accessibility step).

## Design system (frontend/v2.css)
Palette tokens: ivory `#F8F6F1`, cream `#F1EEE7`, charcoal `#252522`, warm grey `#D9D5CD`, taupe `#A49B8D` and olive `#858B70` (decorative only; text and controls use `#625C51` and `#5C6246` so contrast stays above AA), dark mode tokens, 18 px radius, 44 px touch targets. Fonts: Fraunces (editorial serif) and Instrument Sans (both OFL, bundled and preloaded). **Deviation from the brief:** Instrument Serif and Cormorant could not be fetched offline, so Fraunces is the display face. Motion: page entrance, image fade-in, heart pop, sheet slide-up, skeleton shimmer, pull-to-refresh on Today (touch); all disabled under `prefers-reduced-motion` and the in-app motion setting.

## Importer performance (measured cause, then fixed)
Causes found in the code: a new HTTP client and TLS handshake for every request, up to three image candidates downloaded one after another (each up to 6 s), the whole page downloaded even after the product data had arrived, and nothing cached. Fixes: one shared client per import; page reading stops once the JSON-LD product block has arrived; image candidates download in parallel and the first valid one in priority order wins; 6 s read / 4 s connect timeouts and a 15 s overall deadline; per-account 10-minute cache of successful results (64 entries) with in-flight de-duplication (two identical requests share one fetch); `timing_ms` is returned. Security is unchanged: same SSRF checks, pinned IPs, redirect re-validation, size caps and rate limit. Executed tests: parallel images beat the sequential floor (two 0.4 s images finish in under 0.75 s, sequential needs 0.8 s+), cache hit makes no new request, failures are not cached. **Not measured against real shops** (no internet in the build sandbox), so no real-world speed-up figure is claimed.

## What is rule-based, and what is not "AI"
There is no language model in this app. The stylist, Face-Off, search and Today modules are deterministic rules over the person's own data and a hand-written catalogue. The UI says "rule-based" on the stylist page and "matches words, not pictures" on search. Visual search and photo-based "recreate this picture" are **not implemented**.

## Not built, and why
- **Photography.** No licensed fashion photography exists in the repository, and none was fabricated or scraped. Discover shows composed colour-palette visuals; wardrobe items use the person's own photos. Real editorial imagery needs licensed or commissioned photography (or user-submitted content with rights). This is the largest gap between this build and the reference design.
- **Shopping / "Complete the look" with products, prices and ratings.** Requires a verified product source (affiliate feed or retailer API). Not available, so nothing is shown rather than invented. The person can paste a product link and the importer reads it.
- **Infinite scroll/pagination for Discover**: the catalogue is finite (32 looks), so none is needed. Wardrobe is paginated.
- **Personalised Discover ranking**: search and ordering are not personalised yet; Today and Face-Off are.
- **Outerwear category tab, sizes in profile, saved *outfits* inside collections** (collections hold looks; outfits are saved under Planner).
- **Responsive image variants / thumbnails**: uploads are re-encoded at upload time (existing behaviour), but no separate thumbnail size is generated.
- **Reference sites** (niklaspeterson.com, shahimim.com, tanujadesign.in, anukriti.work, darshitapatankar.framer.website): not accessible from the build sandbox, so **not inspected**. No claim is made that they influenced the design.
- **Stack in the brief** (Next.js, TypeScript, Tailwind, Drizzle, Neon, Auth.js, R2, Inngest, Upstash, Claude API): none of these are in this repository, which is FastAPI + SQLite + vanilla JS. They were not introduced.
