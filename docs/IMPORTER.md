# Product-link importer (Add Item > "Import from a product link")

## Root causes of the v0.4.0 failure (found by reading `backend/app/importer.py` and the Add Item handler; the live site was not reachable from the build environment)
1. **Only Open Graph tags were read.** No JSON-LD (`schema.org/Product`), microdata, product meta, headings or URL slug. Pages that publish product data only as JSON-LD returned nothing useful.
2. **"Success" meant "found any title".** `ok = bool(name or image)`; a shop-wide `og:title` counted as a successful import.
3. **Wrong mapping.** `og:site_name` (the shop) was stored as the **brand**; `og:title` including the shop suffix was stored as the name. Category, colour, pattern and subcategory were never mapped.
4. **User input was overwritten.** The front end assigned every returned field to the form unconditionally.
5. **Misleading messages.** "Imported what was available" appeared whatever was found; no field-level feedback.
6. **Weak image handling.** Any decodable image was accepted, including 1x1 tracking pixels; one candidate only.
7. **Fetcher gaps.** DNS was resolved for the check and again for the connection (DNS rebinding), URLs with credentials were allowed, non-HTML responses were read, error messages for sign-in walls and bot protection were generic, no overall deadline.

## What it does now (`backend/app/extract.py`, `backend/app/importer.py`, `frontend/app.js`)
Sources, strongest first, with confidence: JSON-LD Product 0.95 > microdata 0.85 > product/Open Graph meta 0.70 > the page's own embedded JSON (conservative) 0.60 > `<h1>` 0.60 > product-name text 0.60 > `<title>` 0.45 > description text 0.45 > URL slug 0.35.
* Highest confidence wins; agreeing sources add a little. If the two best candidates for category, colour or price **disagree within 0.15**, the field is left empty and reported as a conflict.
* Only candidates at or above **0.5** fill the form. Weaker ones are returned as *suggested* and shown, not written.
* Never extracted: style, formality, occasions, climate, notes. Brand never comes from `og:site_name`. Category uses the head noun ("shirt dress" is a dress); categories OFTLY has no slot for (coats, jackets) stay empty rather than being forced into another.
* Material, fit, currency and SKU/GTIN are returned as "also on the page (not stored)": the form has no such fields and none were added.
* Images: JSON-LD, Open Graph, Twitter and `image_src` candidates (up to 3 tried); each must be an image, at least 120 px on the short side, and pass the existing upload validation/re-encoding. The dominant colour is a suggestion only.
* Optional model suggestions (VEYA colour suggester, or the loopback provider) are shown as suggestions and never filled in.
* Honest outcomes: `complete` / `partial` / `failed`, with a per-field report (`filled`, `suggested`, `conflict`, `not_found`), warnings, and a note when a page needs JavaScript. Typed values are never overwritten. The original URL is kept. If the same product link or name+category+colour is already owned, the person is told.

## Safety
http(s) only; no credentials in URLs; ports 80/443; every address of every hop must be public (`is_global`, including IPv4-mapped IPv6); the connection is **pinned to the checked address** (Host header and SNI set to the real name) so DNS rebinding cannot swap it; max 5 redirects, each re-validated; 20 s overall deadline, 6 s per request; 1.5 MB page / 5 MB image caps counted after decompression; HTML-only for pages; 30 imports per 10 minutes per account. A 401/403/429 or a "verify you are human" page is reported as protected and **not bypassed**. Extracted text is inserted into the form as values and `textContent`, never as HTML.

## Not done (and why)
* **No JavaScript rendering.** A headless browser on the server would be a large new attack surface and dependency; pages that only build content in the browser are reported as unreadable (the page's embedded JSON, e.g. `__NEXT_DATA__`, is read when present).
* **No OCR.** Not implemented; no dependency was added.
* **No image-based garment recognition** beyond colour: VEYA 0.2 has no learned garment model (see `VEYA_INTEGRATION.md`).
* **Real shops were not tested.** The build environment has no general internet access, so the extractor was tested on hand-written pages that mimic common markup (JSON-LD, Open Graph only, microdata, partial, JS shell, bot wall), not on live retailers. Expect shop-specific surprises; the report shows what was found and why.
