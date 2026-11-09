/* OFTLY replaceable photography manifest.
   OFTLY ships NO third-party photographs (none were licensed for this project). Discover and look pages therefore render original colour compositions
   built from each look's palette. To use real photography, put licensed images in /photos/ and list them here by look id; the UI uses them automatically
   (cropped with object-fit, lazy-loaded) and keeps the palette as a small swatch strip. Every entry needs the licence and credit for your records.
   See docs/PHOTOGRAPHY.md for sizes, formats and the licensing checklist.
   Example:
     "old-money": { src: "/photos/old-money-800.jpg", srcset: "/photos/old-money-480.jpg 480w, /photos/old-money-800.jpg 800w, /photos/old-money-1200.jpg 1200w",
                    alt: "Cream knit, tailored beige trousers, brown loafers", credit: "Photographer name, licence", w: 800, h: 1000 }  */
window.OFTLY_PHOTOS = window.OFTLY_PHOTOS || {};
