# Photography: replaceable asset system

**Status: no photographs are bundled.** No licensed fashion photography was available for this project, and unlicensed images must not be used. Discover and look pages show original colour compositions built from each look's real palette. This is the largest remaining visual gap against an editorial, photography-led design.

## Adding photography
1. Obtain images you have the right to use (commissioned, or licensed stock with a commercial and app licence). Keep a record of licence and credit.
2. Export each as 480, 800 and 1200 px wide JPEG/WebP (aspect about 4:5), compressed (< 150 KB at 800 px). Put them in `frontend/photos/`.
3. Register them in `frontend/photos.js` by look id (the 32 ids are in `backend/app/inspiration.py`):
```js
window.OFTLY_PHOTOS = { "old-money": { src: "/photos/old-money-800.jpg",
  srcset: "/photos/old-money-480.jpg 480w, /photos/old-money-800.jpg 800w, /photos/old-money-1200.jpg 1200w",
  alt: "Cream knit, tailored beige trousers, brown loafers", credit: "Name / licence", w: 800, h: 1000 } };
```
4. Add the `/photos/` files to the service worker `SHELL` list only if you want them available offline; bump `VERSION` in `sw.js`.
The UI then shows the photo (cover-cropped, lazy-loaded) with the palette as a swatch strip and the credit as a small caption. Never use a photo of a real person's wardrobe or likeness without their consent, and never present stock imagery as the user's own items.
**Not tested with real photographs** (none exist in the repository); the code path is exercised only by reading it.
