# Changelog
## 5.3.0 consolidated release candidate (validation pending)
- AI-first outfit read ("The read"): formality, layering, palette story, out-of-place pieces, occasion and weather *estimates* with stated basis, never brand or material; web and iOS.
- Confirmed outfit photo becomes one saved outfit and today's wear automatically (idempotent, optional `log_wear`).
- Recognition: Grounding DINO + SAM 2 detector bindings, zero-shot Fashion SigLIP slot, inference guard (pixel limit, timeout, concurrency, counters), pinned-weights fetch/verify (hashes still unpinned), CI workflow, recognition Dockerfile.
- Evaluation: provenance validator, scorer, runner that refuses to run without the real model, 18-photo machine-assisted ground truth. No results yet.
- Docs: AI, database, troubleshooting, release and reconciliation documents; root release reports.
- Not changed: tests were not weakened or removed.
## Unreleased (earlier)
- Styling quality: a 16-case corpus (tests/test_styling_quality.py) found and fixed three engine defects: a mismatched piece hidden in the formality average (tee + sneakers at work), the variety rule filling slots with far weaker outfits, and two loud patterns combined despite plain options. Formality now penalises outliers, variety is bounded by a score floor, pattern clashes cost more.
- Recognition: zero-shot model mode, attributes (pattern pre-fill), squash resize, export tool, evaluation doc; real-server HTTP check script and iOS verify script written, both NEVER RUN (no FastAPI, no macOS).
- Brand: new OFTLY mark and regenerated icon set (web, Apple touch, iOS app icon, launch logo); see docs/BRAND_IDENTITY.md.
- 3D clothes rail on the web Clothes stand (drag/wheel/keys, depth, sway, windowed rendering, reduced-motion and no-3D fallbacks); price per wear on the hanger view; layering: Style Me adds one jacket/coat when weather, season or a dressy occasion calls for it, traditional clothing is a one-piece look (migration 9); design research notes (docs/DESIGN_RESEARCH.md).
- Reverse styling: `GET /api/outfits/generate?anchor=ID` returns only outfits containing that owned garment (tops, bottoms, dresses, shoes, bags, accessories; layers say plainly they are not combined yet). Web: "Style around this" on the hanger view with a banner; iOS: same button. Styling story now includes grounded advice (contrast, tonal dressing, brown/black shoe pairings, tucked shirt, formality vs occasion) and leads with the chosen piece. Charcoal, ivory, taupe, camel, stone and off-white now count as neutrals (charcoal was wrongly treated as an accent colour).
- 5.1 review pass: wear-today now sends the person's own calendar day (web and iOS) instead of the server's UTC day; account deletion verifies the folder is gone and audits residue; category picker rapid-tap hardening (unreproduced). See docs/DEFECT_INVENTORY_5_1.md.
- 5.0 Digital wardrobe: Clothes stand, Hanger view, Shoe rack, Accessories, section-aware placement, new categories (jackets, coats, traditional, other clothing, seven shoe types), Home shelf, `GET /api/items?section=`, `GET /api/items/{id}/usage`; iOS source updated (unbuilt). See docs/WARDROBE_5_0.md, docs/RELEASE_GATE_5_0.md, docs/UNRESOLVED_ISSUES_5_0.md.
- 4.0 iOS SwiftUI source (unbuilt) and release package documents (see docs/CHANGELOG.md, docs/RELEASE_GATE.md).
- 3.0 Security, privacy, age gate, idempotency, encrypted backups, design clean-up and full documentation set (see docs/CHANGELOG.md).
- 2.5 Personal colour pairings and Outfit Diary (see docs/CHANGELOG.md, docs/FINAL_MISSION_STATUS.md).
- 5.2 Smart Outfit Logger: photo to garments to worn outfit, weekly Wear tracker (see docs/CHANGELOG.md, docs/OUTFIT_LOGGER.md).
- Added grounded stylist narration, gradual feedback learning, optional weather, profile fields, greeting personalisation.
- Added accessibility display settings and info pages (Help, Privacy, Terms draft, Community, Get the app).
- Outfit `reason` is now a specific, outfit-unique summary. API: `GET /api/weather`, `GET /api/engine`; generated/evaluated outfits include `style` and `adjustments`; feedback accepts `wear`.
## 0.1.0 — local FastAPI MVP
