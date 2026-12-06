# Outfit Extractor (backend `outfit_extract.py`, page `#/extract`)

Upload one to six outfit photos (JPG, JPEG or PNG, 8 MB each, camera capture where the browser supports it). Each photo is analysed on its own. Every item found is cut out on a transparent background, classified, saved to My Closet, and read back from the database before it is reported as saved.

## What is real, and what is not
| Brief item | Status |
|---|---|
| Segmentation of every visible item | **Real, but needs a model YOU supply** (below). None is bundled, so by default the page says "No outfit-segmentation model is configured" and extracts nothing. |
| Per-item transparent RGBA PNG | Real: a cut-out of the photographed pixels with an alpha channel (edge shaved 1 px, softened). Validated: RGBA, fully transparent pixels present, opaque pixels present, at least 48 px. |
| "Generate a studio product image" on magenta/orange, then chroma-key | **Not built.** No image-generation or image-editing model exists in this project or its sandbox. Nothing is redrawn, hidden parts are not reconstructed, and there is no front-facing re-pose. Items that are cut by the photo edge or mostly covered are flagged "only the visible part is shown". |
| Brand, material | Never guessed: stored empty and noted "could not be identified". |
| Colour, secondary colour | Real: measured from the opaque pixels of the cut-out. |
| Pattern | Only `solid` or `patterned` (one colour covers at least 75% of the item or not). |
| Confidence | Real: mean model probability over the item's pixels. |
| Duplicate prevention | Real: same photo (SHA-256, or a perceptual hash within 3 bits, so a re-saved copy counts), and same-category cut-outs whose hash is within 6 bits of one already saved. |
| Original photo | Kept in the account's private folder, never served by any route, never used as a product image. Removed when the last item that came from it is deleted, and by "Delete all my data". |
| Saved only when confirmed | After the insert the item is re-read on a separate connection and the PNG is re-opened and re-validated; if either fails the row and file are removed and the item is reported as failed. |

## Configure the model
Needs `onnxruntime` and an ONNX human-parsing / clothing-segmentation model whose input is `[1,3,S,S]` and whose output is per-class logits `[1,C,h,w]` (for example a SegFormer clothes-parsing export). You are responsible for its licence and accuracy; OFTLY states none.

    OFTLY_SEGMENTER_MODEL=/path/model.onnx
    OFTLY_SEGMENTER_LABELS=/path/labels.json

    { "labels": ["background","hat","hair","sunglasses","upper-clothes","skirt","pants","dress","belt","left-shoe","right-shoe","face","left-leg","right-leg","left-arm","right-arm","bag","scarf"],
      "size": 512, "mean": [0.485,0.456,0.406], "std": [0.229,0.224,0.225], "min_area_frac": 0.004,
      "groups": {
        "upper-clothes": {"key":"top",    "category":"tshirts", "name":"Top"},
        "pants":         {"key":"pants",  "category":"pants",   "name":"Trousers"},
        "skirt":         {"key":"skirt",  "category":"skirts",  "name":"Skirt"},
        "dress":         {"key":"dress",  "category":"dresses", "name":"Dress"},
        "left-shoe":     {"key":"shoes",  "category":"shoes",   "name":"Shoes"},
        "right-shoe":    {"key":"shoes",  "category":"shoes",   "name":"Shoes"},
        "bag":           {"key":"bag",    "category":"bags",    "name":"Handbag"},
        "sunglasses":    {"key":"glasses","category":"sunglasses","name":"Sunglasses"} } }

Only labels listed under `groups` are ever extracted; face, hair, skin, limbs and background are simply absent, so they cannot be. Labels that share a `key` become one item (left and right shoe). `category` must be one of the closet's category ids; unknown ids fall back to Accessories rather than dropping the item. A model that has no label for watches, rings or belts cannot find them: "every visible item" is only as complete as the model's label set.

## Closet groups
TOPS (shirts, T-shirts, tops), PANTS (pants, jeans, shorts), SHOES, ACCESSORIES (bags, watches, glasses, jewellery, belts), and OTHER CLOTHING (dresses, skirts, custom categories). Nothing is discarded for lacking a group.

## API
`GET /api/extract/status` -> `{available, reason}`. `POST /api/extract` (multipart `files`, 1 to 6) -> `{photos:[{filename,status,message,stages,items:[{status:saved|duplicate|failed,id,name,category,group,image_url,confidence,uncertain,reason}]}],saved,duplicates,failed}`; 503 with the reason when no model is configured; 12 requests per minute per account.

## How it was tested
`tests/test_outfit_extract.py` (14) and `tests/frontend/outfit_extract_ui.py` (25) use a SYNTHETIC segmenter: a 1x1 convolution that assigns each pixel the class of the nearest prototype colour, run by the real onnxruntime on synthetic flat-colour "people". They prove the plumbing (mask, cut-out, alpha, colour, dedupe, database, closet, search, filter, item detail, engine, persistence, error states). They do NOT show that any real model recognises real clothing, so the brief's acceptance tests A to E are met only in that plumbing sense. Real photographs, a real model, and a real server have not been run.


## Review flow (confirm before saving)
`POST /api/extract?stage=true` returns each detection with status `staged` and a `stage_token`. The cut-out PNG and a private sidecar record exist, but **no closet row**. `POST /api/extract/confirm {items:[{token,name?,category?,primary_color?}]}` creates the items (read back after writing); `POST /api/extract/discard {tokens}` removes drafts. Unconfirmed drafts are purged after 24 hours. Without `stage=true` the endpoint still saves immediately (legacy behaviour, covered by existing tests). Tokens are 32-hex, looked up only inside the signed-in account's private folder.
