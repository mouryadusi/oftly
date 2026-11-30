# Digital wardrobe (5.0)

## Sections
The server decides where a garment is shown, from its category's slot (`service.SECTION_OF_SLOT`): slots top, bottom, dress, outer, other are **clothes**; shoes is **shoes**; bag and accessory are **accessories**. `GET /api/items?section=clothes|shoes|accessories` filters on it and every item carries `section`. Shoes cannot appear on the clothes stand and accessories are never clothing, whatever the client does.

## Categories added (migration 8, `INSERT OR IGNORE`, never touches custom categories)
Clothes: Jackets, Coats, Traditional clothing, Other clothing. Shoes (children of Shoes): Sneakers, Formal shoes, Boots, Sandals, Heels, Flats, Other footwear. Accessories were already Bags, Belts, Watches, Sunglasses, Jewellery.
Tested: an old (version 7) database migrates and keeps its custom categories (`tests/test_wardrobe_50.py`).

## Placement workflow
Photo → upload → the server runs the recogniser **only if a licensed model is configured** (none is shipped) → the person confirms or corrects the category → validation → save → the item appears in its section with a confirmation. With no model the screen says so and the person classifies manually. Nothing is invented.

## Hanger view
`GET /api/items/{id}/usage` returns the saved outfits containing the item (with piece counts) and the days it was worn (newest first, at most 60 each). Edit is `PATCH /api/items/{id}`; Delete is `DELETE`.

## Styling and the new categories
Style Me builds outfits from top, bottom, dress, shoes and accessory slots, and (5.1) adds one outer layer (jackets, coats; slot outer) when the destination or season is cool or the occasion is dressy, never in summer. Traditional clothing is a dress-slot one-piece look. "Other clothing" (slot other) is stored and shown but not combined.

## Photographs
The server keeps the **re-encoded, metadata-stripped** copy of an uploaded photograph, not the original bytes (privacy: GPS and device data are removed). The original on the phone or computer is never modified. The brief asked to preserve the original upload; this is a deliberate, documented difference.

## 3D clothes rail (5.1, web only)
On the Clothes stand, "3D rail" shows every garment on its own hanger along a rod in CSS 3D (`frontend/rail3d.js`): drag, swipe, wheel or arrow keys slide the rail, the garment in front is lifted with a short sway, tapping it (or Enter) opens its hanger view, and a newly added garment drops onto the rail. Only about 19 garments are in the DOM at once. Reduced motion removes inertia, sway and drop-in. Without CSS 3D support the button is not shown and the grouped list stays.
Measured in headless Chromium (software rendering, desktop): 500 garments, 10 in the DOM, median frame 16.7 ms. This says nothing about a real phone or Safari.
**Not provided: 360-degree inspection.** OFTLY has one photograph per garment, which has no back or side view, and no 3D assets. Faking a turn would be inventing content. It needs multi-angle photos or licensed 3D models. There is also no 3D rail in the iOS app (SceneKit/RealityKit work, never compiled here).
