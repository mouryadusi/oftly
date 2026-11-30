# OFTLY 5.0 design system (wardrobe screens)

Builds on the 2.0 MOURYA system (`docs/DESIGN_SYSTEM.md`, `frontend/mourya.css`): Fraunces display, Instrument Sans body, warm paper, near-black ink, one plum accent. 5.0 adds only what the digital wardrobe needed.

**Rules held on every new screen:** flat surfaces, no gradients, no glows, no decorative dots, no arrows used as ornament; no invented statistics (every number on Home comes from a server count); no decorative labels; one primary action per area; plain verbs on buttons.

## Web (`frontend/wardrobe.css`, `frontend/wardrobe.js`)
| Piece | Use |
|---|---|
| Section tabs `Clothes stand / Shoe rack / Accessories` | `div role="navigation"`; the global `nav` element is the fixed bottom bar, so pages never use `<nav>` |
| Hanger rail `.hrail` | A rod with garments hanging from hangers, grouped by type (Shirts, T-shirts, Jackets, Coats, Dresses, Trousers, Skirts, Traditional, Other) |
| Shelf `.hshelf`/`.htray` | Shoes sit on a board, never on a hanger; accessories sit in trays |
| Jump chips | One chip per group present, with its count; anchors to the group |
| Filters | Search, colour, status, sort (server-side); Clear appears only while a filter is on |
| Hanger view `.hv` | Large photograph, facts, date added, wear history, saved outfits containing it, Favourite, Edit, Delete |
| Delete dialog | States exactly which saved outfits will be removed (those left with fewer than two pieces) together with their diary entries |
| Success confirmation | `?added=ID` shows the real saved item and its section |
| Home shelf | Counts and thumbnails per section, recently worn, planned, favourite outfits, links to Diary and Style memory |

Motion: none required to understand a screen; all transitions respect `prefers-reduced-motion` and the in-app motion setting. Touch targets 44 px or more; focus ring from the base system; colour never the only signal (status is also text).

## iOS (`ios/OFTLY/Core/Theme.swift`)
Tokens (paper, panel, ink, mute, line, danger, spacing, radius, 44 pt minimum tap), serif display type through the system serif design so it scales with Dynamic Type, `PrimaryButtonStyle`, `QuietButtonStyle`, `HangerShape`, and `Haptics` (only for real outcomes: saved, deleted, planned). **Never compiled or run: NOT VERIFIED.**
