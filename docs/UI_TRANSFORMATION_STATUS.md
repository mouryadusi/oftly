# UI transformation status (2026-12-08)

Everything below is **SwiftUI source that has never been compiled or run**. No screenshots exist: there is no Xcode/simulator here, and I will not present mock-ups as screenshots. After you build on a Mac, capture before/after of Home, Wardrobe, Add Clothes, Discover and AI Stylist (simulator: Cmd-S, or `xcrun simctl io booted screenshot home.png`).

| Area | Change | State |
|---|---|---|
| Tokens | White #FFFFFF / #F8F8F8 / #EEEEEE / #171717; accent near-black; radius 12 | source; contrast tests pass |
| Home | Hero card with a collage of the person's own recent garments, a 3-number wardrobe strip (pieces / worn this month / never worn), larger image-first "Recently added" tiles that open the garment, independent section loading | source, not compiled |
| Wardrobe | Category filter chips, multi-select with bulk favourite/laundry/delete, two-column product grid | source, not compiled |
| Add Clothes | One hub: photos (AI), product link, by hand; batch review with rotate/remove, ADD ALL, Undo, category check | source, not compiled |
| First run | "Let's build your wardrobe." popup, once per account | source, not compiled |
| Settings | Connection report | source, not compiled |
| Product-link import | Already existed (`POST /api/import-url`, SSRF-pinned fetch, robots/anti-bot respected); reachable from the hub. Its real-HTTP tests need httpx: **not run here** | existing, unverified here |
| Not done | Discover and AI Stylist visual redesign, Collections/Outfit Log restyle, "recently worn outfits" on Home, free-form photo crop, real before/after screenshots | NOT DONE |
