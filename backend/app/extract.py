"""Multi-source product extraction from one page's HTML. Pure functions: no network, no database, no images.

Every value is a *candidate* with a source and a confidence; nothing is invented. Sources, strongest first:
  jsonld (schema.org Product) 0.95 > microdata 0.85 > product/Open Graph meta 0.70 > embedded page JSON 0.60 >
  visible <h1> 0.60 > product name text 0.55-0.65 > <title> 0.45 > description text 0.45 > URL slug 0.35.
For each field the highest-confidence candidate wins. If the two best candidates disagree and are within 0.15 of each
other, the field is left empty and reported as a conflict. Only candidates at or above FILL (0.5) are meant to fill a form
field; weaker ones are returned as `suggested`. Style, formality, occasions and climate are never extracted.
OFTLY does not run a page's JavaScript. Data a page only builds in the browser is therefore not seen (reported honestly).
"""
import json
import re
from html.parser import HTMLParser
from urllib.parse import unquote, urljoin, urlparse

FILL = 0.5
SRC_CONF = {"jsonld": 0.95, "microdata": 0.85, "meta": 0.70, "embedded-json": 0.60, "h1": 0.60, "name": 0.60, "title": 0.45, "description": 0.45, "slug": 0.35}
SRC_LABEL = {"jsonld": "product data (JSON-LD)", "microdata": "product data (microdata)", "meta": "page metadata", "embedded-json": "the page's embedded data",
             "h1": "the page heading", "name": "the product name", "title": "the page title", "description": "the description", "slug": "the web address"}

COLORS = ["black", "white", "grey", "beige", "cream", "brown", "tan", "khaki", "navy", "blue", "light blue", "denim", "green", "olive", "teal", "red",
          "burgundy", "pink", "orange", "yellow", "mustard", "purple", "silver", "gold"]
COLOR_WORDS = {  # phrase -> OFTLY colour. Longest phrase wins, so "light blue" is never read as "blue".
    "light blue": "light blue", "sky blue": "light blue", "baby blue": "light blue", "powder blue": "light blue", "navy blue": "navy", "off white": "white", "off-white": "white",
    "dark blue": "navy", "royal blue": "blue", "forest green": "green", "olive green": "olive", "dark green": "green", "light grey": "grey", "light gray": "grey",
    "dark grey": "grey", "dark gray": "grey", "charcoal": "grey", "heather grey": "grey", "gray": "grey", "grey": "grey", "ivory": "cream", "ecru": "cream", "oatmeal": "beige",
    "sand": "beige", "stone": "beige", "taupe": "beige", "camel": "tan", "caramel": "tan", "cognac": "tan", "maroon": "burgundy", "wine": "burgundy", "oxblood": "burgundy",
    "rose": "pink", "blush": "pink", "fuchsia": "pink", "coral": "orange", "rust": "orange", "lilac": "purple", "lavender": "purple", "violet": "purple", "plum": "purple",
    "aqua": "teal", "turquoise": "teal", "indigo": "denim", "mustard": "mustard", "khaki": "khaki", **{c: c for c in COLORS},
}
_COLOR_RE = re.compile(r"(?<![a-z])(" + "|".join(sorted((re.escape(k) for k in COLOR_WORDS), key=len, reverse=True)) + r")(?![a-z])")

# category id (OFTLY default categories) -> words. The LAST match in a phrase is the head noun ("shirt dress" is a dress, "dress shirt" a shirt).
CATEGORY_WORDS = {
    "tshirts": ["t-shirt", "t shirt", "tshirt", "tee", "polo shirt", "polo"],
    "shirts": ["shirt", "oxford", "button-down", "button down", "kurta"],
    "tops_blouses": ["blouse", "top", "tank", "camisole", "sweater", "jumper", "hoodie", "sweatshirt", "cardigan", "pullover", "knitwear"],
    "jeans_shorts": ["jeans", "denim jeans", "shorts", "jorts"],
    "pants": ["trousers", "trouser", "pants", "chinos", "chino", "joggers", "leggings", "slacks", "cargo pants"],
    "skirts": ["skirt", "skort"],
    "dresses": ["dress", "gown", "frock", "jumpsuit", "playsuit"],
    "shoes": ["shoes", "shoe", "sneakers", "sneaker", "trainers", "trainer", "boots", "boot", "loafers", "loafer", "sandals", "sandal", "heels", "pumps", "flats", "oxfords", "slippers", "footwear"],
    "bags": ["bag", "backpack", "tote", "handbag", "purse", "clutch", "satchel", "crossbody", "duffel", "rucksack"],
    "watches": ["watch", "smartwatch", "chronograph"],
    "sunglasses": ["sunglasses", "glasses", "eyewear", "spectacles"],
    "jewelry": ["necklace", "bracelet", "earrings", "earring", "pendant", "jewellery", "jewelry", "bangle", "anklet"],
    "belts": ["belt"],
    "jackets": ["jacket", "blazer", "bomber", "windbreaker", "gilet", "shacket", "overshirt"],
    "coats": ["coat", "overcoat", "trench", "trenchcoat", "peacoat", "parka", "puffer", "anorak"],
    "accessories": ["tie", "bowtie", "bow tie", "scarf", "hat", "cap", "beanie", "gloves", "glove", "cufflinks", "pocket square"],
}
GENERIC = {"shirts": {"shirt"}, "shoes": {"shoes", "shoe", "footwear"}, "pants": {"pants", "trousers", "trouser"}, "dresses": {"dress"}, "skirts": {"skirt"}, "bags": {"bag"},
           "watches": {"watch"}, "belts": {"belt"}, "tshirts": {"t-shirt", "t shirt", "tshirt", "tee"}, "jeans_shorts": {"jeans", "shorts"}}
_CAT_RE = re.compile(r"(?<![a-z])(" + "|".join(sorted({w for ws in CATEGORY_WORDS.values() for w in ws}, key=len, reverse=True)) + r")(?:s|es)?(?![a-z])")
_WORD2CAT = {w: c for c, ws in CATEGORY_WORDS.items() for w in ws}
# "shirt" inside these phrases is not a shirt
_CAT_NOISE = re.compile(r"\b(shirt dress|t-?shirt dress|sweater dress|shoe bag|shoe care|shoe tree|watch strap|watch band|top handle|top-handle|top stitch|top-stitch)\b")

PATTERN_WORDS = {"striped": ["striped", "stripe", "stripes", "pinstripe", "pinstriped"], "checked": ["checked", "check", "plaid", "gingham", "tartan", "houndstooth"],
                 "floral": ["floral", "flowers", "flower"], "printed": ["printed", "print", "polka dot", "polka-dot", "paisley", "graphic", "camo", "camouflage", "animal print", "leopard"],
                 "textured": ["textured", "ribbed", "waffle", "cable knit", "cable-knit", "quilted", "boucle", "corduroy"], "solid": ["solid", "plain"]}
_PAT_RE = re.compile(r"(?<![a-z])(" + "|".join(sorted({w for ws in PATTERN_WORDS.values() for w in ws}, key=len, reverse=True)) + r")(?![a-z])")
_WORD2PAT = {w: p for p, ws in PATTERN_WORDS.items() for w in ws}

MATERIALS = ["cotton", "organic cotton", "linen", "wool", "merino", "cashmere", "silk", "polyester", "viscose", "rayon", "nylon", "elastane", "spandex", "leather", "suede",
             "denim", "satin", "velvet", "fleece", "acrylic", "lyocell", "tencel", "modal", "canvas", "rubber", "stainless steel", "gold", "silver", "brass"]
_MAT_RE = re.compile(r"(?<![a-z])(" + "|".join(sorted((re.escape(m) for m in MATERIALS), key=len, reverse=True)) + r")(?![a-z])")
FITS = ["slim fit", "regular fit", "relaxed fit", "oversized", "skinny", "straight fit", "straight leg", "wide leg", "tailored fit", "loose fit", "boot cut", "bootcut", "classic fit", "cropped"]
_FIT_RE = re.compile(r"(?<![a-z])(" + "|".join(sorted((re.escape(f) for f in FITS), key=len, reverse=True)) + r")(?![a-z])")

BOT_WALL = re.compile(r"(captcha|access denied|are you a robot|verify you are (a )?human|just a moment\.\.\.|attention required|enable javascript and cookies|px-captcha|request blocked|unusual traffic)", re.I)


# ---------- HTML collection ----------
class _Page(HTMLParser):
    """One pass: meta tags, <title>, first <h1>, JSON blobs from scripts, microdata itemprops, link rel=image_src."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.meta, self.title, self.h1, self.jsonld, self.blobs, self.micro, self.links = {}, "", "", [], [], [], []
        self._in = None           # what text we are collecting: "title" | "h1" | "ld" | "json" | ("prop", name, tag)
        self._buf, self._depth = [], 0
        self._script_kind = None
        self.has_root, self.script_count = False, 0

    def handle_starttag(self, tag, attrs):
        a = {k: (v or "") for k, v in attrs}
        if tag == "meta":
            key = (a.get("property") or a.get("name") or a.get("itemprop") or "").lower()
            if key and a.get("content"):
                self.meta.setdefault(key, a["content"])
                self.meta.setdefault("\0all:" + key, [])
                self.meta["\0all:" + key].append(a["content"])
        elif tag == "link" and a.get("rel", "").lower() == "image_src" and a.get("href"):
            self.links.append(a["href"])
        elif tag == "title" and not self.title:
            self._in, self._buf = "title", []
        elif tag == "h1" and not self.h1 and self._in is None:
            self._in, self._buf = "h1", []
        elif tag == "script":
            self.script_count += 1
            t = a.get("type", "").lower()
            if "ld+json" in t:
                self._in, self._buf = "ld", []
            elif t == "application/json" or a.get("id") == "__NEXT_DATA__":
                self._in, self._buf = "json", []
        elif tag in ("div", "main") and a.get("id") in ("root", "app", "__next", "__nuxt"):
            self.has_root = True
        if a.get("itemprop") and self._in is None:
            if a.get("content"):
                self.micro.append((a["itemprop"].lower(), a["content"]))
            elif tag in ("span", "div", "p", "h1", "h2", "a", "b", "strong", "li", "td"):
                self._in, self._buf, self._depth = ("prop", a["itemprop"].lower(), tag), [], 0

    def handle_endtag(self, tag):
        k = self._in
        if k == "title" and tag == "title":
            self.title = "".join(self._buf).strip(); self._in = None
        elif k == "h1" and tag == "h1":
            self.h1 = " ".join("".join(self._buf).split()); self._in = None
        elif k == "ld" and tag == "script":
            self.jsonld.append("".join(self._buf)); self._in = None
        elif k == "json" and tag == "script":
            self.blobs.append("".join(self._buf)); self._in = None
        elif isinstance(k, tuple) and tag == k[2]:
            txt = " ".join("".join(self._buf).split())
            if txt:
                self.micro.append((k[1], txt[:300]))
            self._in = None

    def handle_data(self, data):
        if self._in is not None and sum(map(len, self._buf)) < 600_000:
            self._buf.append(data)


def _loads(text):
    text = text.strip().removeprefix("<!--").removesuffix("-->").strip()
    if text.startswith("//<![CDATA[") or text.startswith("/*<![CDATA[*/"):
        text = re.sub(r"^(//|/\*)<!\[CDATA\[(\*/)?|(//|/\*)\]\]>(\*/)?$", "", text).strip()
    try:
        return json.loads(text)
    except (ValueError, RecursionError):
        return None


def _walk(node, depth=0):
    if depth > 12:
        return
    if isinstance(node, dict):
        yield node
        for v in node.values():
            yield from _walk(v, depth + 1)
    elif isinstance(node, list):
        for v in node[:200]:
            yield from _walk(v, depth + 1)


def _types(d):
    t = d.get("@type")
    return {str(x).lower().rsplit("/", 1)[-1] for x in (t if isinstance(t, list) else [t])} if t else set()


def _s(v):
    """Schema.org values arrive as strings, numbers, {"name":...}, {"@value":...} or lists. Return a clean string or ''."""
    if v is None or isinstance(v, bool):
        return ""
    if isinstance(v, (str, int, float)):
        return " ".join(str(v).split())
    if isinstance(v, dict):
        return _s(v.get("name") or v.get("@value") or v.get("value") or v.get("url") or "")
    if isinstance(v, list):
        return ", ".join(x for x in (_s(i) for i in v[:8]) if x)
    return ""


def parse_price(raw):
    """'1,299.00' / '1.299,00' / 'AED 349' / 349 -> float, or None. Refuses anything it cannot read unambiguously."""
    if raw is None or isinstance(raw, bool):
        return None
    if isinstance(raw, (int, float)):
        return float(raw) if 0 <= raw < 10_000_000 else None
    m = re.search(r"\d[\d.,\s ]*", str(raw))
    if not m:
        return None
    s = re.sub(r"[\s ]", "", m.group(0)).rstrip(".,")
    if "," in s and "." in s:
        s = s.replace(".", "").replace(",", ".") if s.rfind(",") > s.rfind(".") else s.replace(",", "")
    elif "," in s:
        head, tail = s.rsplit(",", 1)
        s = head.replace(",", "") + ("." + tail if len(tail) in (1, 2) else tail)
    try:
        v = float(s)
    except ValueError:
        return None
    return v if 0 <= v < 10_000_000 else None


# ---------- candidates ----------
class Cands:
    def __init__(self):
        self.items = {}

    def add(self, field, value, source, conf=None, **extra):
        if value in (None, "", []):
            return
        self.items.setdefault(field, []).append({"field": field, "value": value, "source": source, "confidence": conf if conf is not None else SRC_CONF[source], **extra})

    def best(self, field):
        """Highest confidence wins; a near tie between different values is a conflict, so the field stays empty."""
        c = sorted(self.items.get(field, []), key=lambda x: -x["confidence"])
        if not c:
            return None, None
        top = c[0]
        rival = next((x for x in c[1:] if str(x["value"]).lower() != str(top["value"]).lower() and top["confidence"] - x["confidence"] < 0.15), None)
        if rival and field in ("category", "primary_color", "price"):
            return None, {"field": field, "reason": f"sources disagree ({top['value']} from {SRC_LABEL[top['source']]} vs {rival['value']} from {SRC_LABEL[rival['source']]})"}
        agree = sum(1 for x in c[1:] if str(x["value"]).lower() == str(top["value"]).lower())
        return {**top, "confidence": round(min(0.99, top["confidence"] + 0.03 * agree), 2)}, None


def find_colors(text):
    """Colour words in order of appearance, mapped to OFTLY colours, no repeats."""
    out = []
    for m in _COLOR_RE.finditer(text.lower().replace("_", " ")):
        c = COLOR_WORDS[m.group(1)]
        if c not in out:
            out.append(c)
    return out


def find_category(text):
    """(category_id, matched_word) from the head noun of the phrase, or (None, None)."""
    t = _CAT_NOISE.sub(lambda m: m.group(1).split()[-1], text.lower().replace("_", " "))
    hits = [(m.end(), m.group(1)) for m in _CAT_RE.finditer(t)]
    if not hits:
        return None, None
    word = max(hits)[1]
    return _WORD2CAT[word], word


def slug_words(url):
    segs = [s for s in urlparse(url).path.split("/") if s]
    pick = ""
    for s in reversed(segs):                                   # the most product-like segment: has letters and at least two words
        w = re.sub(r"\.(html?|php|aspx?)$", "", unquote(s), flags=re.I)
        w = re.sub(r"[-_+]+", " ", w)
        w = re.sub(r"\b(?=\w*\d)\w+\b", " ", w)                # drop ids / skus
        w = " ".join(w.split())
        if len(re.findall(r"[a-zA-Z]{2,}", w)) >= 2:
            pick = w
            break
    return pick


def clean_title(title, site_name="", host=""):
    """'Linen Shirt | Acme Store' -> 'Linen Shirt'. Drops segments that are the site name or the domain; keeps the first otherwise."""
    t = " ".join(title.split())
    parts = [p.strip() for p in re.split(r"\s+[|–—·:]\s+|\s+-\s+", t) if p.strip()]
    if len(parts) < 2:
        return t
    dom = re.sub(r"^www\.", "", host).split(".")[0].lower()
    keep = [p for p in parts if p.lower() != site_name.lower() and re.sub(r"[^a-z0-9]", "", p.lower()) != re.sub(r"[^a-z0-9]", "", dom)]
    return (keep[0] if keep else parts[0])[:120]


def _offer_price(offers):
    """(price, currency, note). One price when every offer agrees; lowPrice for aggregates; None if offers disagree."""
    prices, cur = [], ""
    for o in (offers if isinstance(offers, list) else [offers]):
        if not isinstance(o, dict):
            continue
        sub = o.get("offers") if isinstance(o.get("offers"), (list, dict)) else None
        if sub is not None:
            p, c, n = _offer_price(sub)
            if p is not None:
                prices.append(p); cur = cur or c
            continue
        spec = o.get("priceSpecification")
        spec = spec[0] if isinstance(spec, list) and spec else spec
        raw = o.get("price", o.get("lowPrice", (spec or {}).get("price") if isinstance(spec, dict) else None))
        p = parse_price(raw)
        if p is not None:
            prices.append(p)
            cur = cur or _s(o.get("priceCurrency") or (spec or {}).get("priceCurrency") if isinstance(spec, dict) else o.get("priceCurrency"))
    if not prices:
        return None, "", ""
    if len(set(prices)) == 1:
        return prices[0], cur, ""
    return None, cur, "the page lists several different prices"


def _from_jsonld(page, cands, notes):
    found = 0
    crumbs = []
    products = []
    for raw in page.jsonld[:12]:
        data = _loads(raw)
        for d in _walk(data):
            ty = _types(d)
            if ty & {"product", "productgroup", "individualproduct"}:
                products.append(d)
            elif "breadcrumblist" in ty and isinstance(d.get("itemListElement"), list):
                crumbs.append(" ".join(_s(e.get("name") or (e.get("item") or {}).get("name") if isinstance(e.get("item"), dict) else e.get("name")) for e in d["itemListElement"] if isinstance(e, dict)))
    for d in products[:3]:
        found += 1
        cands.add("name", _s(d.get("name"))[:120], "jsonld")
        b = d.get("brand")
        cands.add("brand", _s(b)[:80] if not isinstance(b, str) or len(b) < 80 else "", "jsonld")
        cands.add("description", _s(d.get("description"))[:2000], "jsonld")
        for k in ("sku", "mpn", "gtin", "gtin13", "gtin12", "gtin14", "gtin8", "productID"):
            if _s(d.get(k)):
                cands.add("identifier:" + k, _s(d[k])[:60], "jsonld")
        col = _s(d.get("color"))
        if col:
            cs = [c for part in re.split(r"[/,;&]| and ", col) for c in find_colors(part)[:1]]
            for i, c in enumerate(dict.fromkeys(cs)):
                cands.add("primary_color" if i == 0 else "secondary_colors", c, "jsonld")
        mat = _s(d.get("material")).lower()
        mm = _MAT_RE.search(mat)
        cands.add("material", mm.group(1) if mm else mat[:60], "jsonld")
        cands.add("pattern_raw", _s(d.get("pattern")).lower()[:60], "jsonld")
        imgs = d.get("image")
        for im in (imgs if isinstance(imgs, list) else [imgs])[:6]:
            u = _s(im.get("url") or im.get("contentUrl") if isinstance(im, dict) else im)
            cands.add("image", u, "jsonld")
        p, cur, note = _offer_price(d.get("offers"))
        if p is not None:
            cands.add("price", p, "jsonld"); cands.add("currency", cur.upper()[:3], "jsonld")
        elif note:
            notes.append(note + ", so the price was left empty")
        cat = _s(d.get("category"))
        if cat:
            c, w = find_category(cat)
            cands.add("category", c, "jsonld", subword=w, via="category")
    for text in crumbs[:2]:
        c, w = find_category(text)
        cands.add("category", c, "meta", 0.7, subword=w, via="breadcrumb")
    return found


def _from_micro(page, cands):
    for k, v in page.micro:
        v = " ".join(v.split())
        if k == "name":
            cands.add("name", v[:120], "microdata")
        elif k == "brand":
            cands.add("brand", v[:80], "microdata")
        elif k == "price":
            p = parse_price(v)
            if p is not None:
                cands.add("price", p, "microdata")
        elif k == "pricecurrency":
            cands.add("currency", v.upper()[:3], "microdata")
        elif k == "color":
            cs = find_colors(v)
            if cs:
                cands.add("primary_color", cs[0], "microdata")
        elif k == "image":
            cands.add("image", v, "microdata")
        elif k == "description":
            cands.add("description", v[:2000], "microdata")
        elif k in ("sku", "gtin13", "mpn"):
            cands.add("identifier:" + k, v[:60], "microdata")


def _from_meta(page, cands, host):
    m = page.meta
    site = m.get("og:site_name", "")
    og_title = m.get("og:title") or m.get("twitter:title") or ""
    if og_title:
        cands.add("name", clean_title(og_title, site, host)[:120], "meta")
    cands.add("description", (m.get("og:description") or m.get("description") or m.get("twitter:description") or "")[:2000], "meta")
    brand = m.get("product:brand") or m.get("og:brand") or m.get("brand")        # NOT og:site_name: that is the shop, not the maker
    cands.add("brand", brand[:80] if brand else "", "meta")
    p = parse_price(m.get("product:price:amount") or m.get("og:price:amount"))
    if p is not None:
        cands.add("price", p, "meta")
        cands.add("currency", (m.get("product:price:currency") or m.get("og:price:currency") or "").upper()[:3], "meta")
    cands.add("primary_color", next(iter(find_colors(m.get("product:color", ""))), ""), "meta")
    for k in ("og:image:secure_url", "og:image", "og:image:url", "twitter:image", "twitter:image:src"):
        for u in m.get("\0all:" + k, []):
            cands.add("image", u, "meta")
    for u in page.links:
        cands.add("image", u, "meta", 0.55)
    cands.add("material", (m.get("product:material") or "").lower()[:60], "meta")
    cands.add("identifier:sku", (m.get("product:retailer_item_id") or "")[:60], "meta")


def _from_embedded(page, cands):
    """Conservative: only dicts that look like a product (a name plus a price/offers/sku) inside the page's own JSON blobs."""
    n = 0
    for raw in page.blobs[:6]:
        if len(raw) > 1_500_000:
            continue
        for d in _walk(_loads(raw)):
            if n >= 3:
                return
            nm = d.get("name") or d.get("title") or d.get("productName")
            if not isinstance(nm, str) or not (d.get("price") is not None or d.get("offers") or d.get("sku") or d.get("variants")):
                continue
            n += 1
            cands.add("name", " ".join(nm.split())[:120], "embedded-json")
            b = d.get("brand")
            cands.add("brand", _s(b)[:80], "embedded-json")
            p = parse_price(d.get("price") if not isinstance(d.get("price"), dict) else d["price"].get("amount"))
            if p is not None:
                cands.add("price", p, "embedded-json")
            cands.add("primary_color", next(iter(find_colors(_s(d.get("color")))), ""), "embedded-json")
            cands.add("description", _s(d.get("description"))[:2000], "embedded-json")
            for key in ("image", "featuredImage", "imageUrl"):
                v = d.get(key)
                cands.add("image", _s(v.get("url") if isinstance(v, dict) else v), "embedded-json")


def _from_text(cands, source, text, conf_cat=None, conf_color=None):
    """Category, colour, pattern, material and fit stated in a piece of text. Used for the name, heading, title, description and slug."""
    if not text:
        return
    base = SRC_CONF[source]
    cat, word = find_category(text)
    if cat:
        cands.add("category", cat, source, base, subword=word, via=source)
    cs = find_colors(text)
    if cs and source != "description":                       # descriptions mention many colours ("also available in…")
        cands.add("primary_color", cs[0], source, base if source != "slug" else 0.35)
    pm = _PAT_RE.search(text.lower())
    if pm:
        cands.add("pattern", _WORD2PAT[pm.group(1)], source, base if source != "description" else 0.45)
    mm = _MAT_RE.search(text.lower())
    if mm:
        cands.add("material", mm.group(1), source, base if source != "description" else 0.5)
    fm = _FIT_RE.search(text.lower())
    if fm:
        cands.add("fit", fm.group(1), source, base if source != "description" else 0.5)


def _is_js_shell(page, found):
    return not found and (page.has_root or page.script_count > 12) and len(page.h1) < 3


def extract(html, url, final_url=None):
    """HTML text + the address -> {"fields": {...}, "report": [...], "images": [...], "extras": {...}, "notes": [...], "found": {...}}.
    `fields` holds only values at or above FILL confidence. `report` lists every candidate decision, filled or not."""
    page = _Page()
    try:
        page.feed(html[:2_500_000])
        page.close()
    except Exception:                                     # malformed markup must never crash an import
        pass
    base = final_url or url
    host = urlparse(base).hostname or ""
    c, notes = Cands(), []
    found = _from_jsonld(page, c, notes)
    _from_micro(page, c)
    _from_meta(page, c, host)
    _from_embedded(page, c)
    if page.h1:
        c.add("name", page.h1[:120], "h1")
    if page.title:
        c.add("name", clean_title(page.title, page.meta.get("og:site_name", ""), host)[:120], "title")
    slug = slug_words(base)
    if slug:
        c.add("name", slug.title()[:120], "slug")
    name_best, _ = c.best("name")
    for src, text in (("name", name_best["value"] if name_best else ""), ("title", page.title), ("slug", slug)):
        _from_text(c, src, text)
    desc_best, _ = c.best("description")
    _from_text(c, "description", (desc_best or {}).get("value", "")[:600])

    fields, report, conflicts = {}, [], []
    for f in ("name", "brand", "description", "price", "category", "primary_color", "pattern", "material"):
        best, conflict = c.best(f)
        if conflict:
            conflicts.append(conflict)
            report.append({"field": f, "status": "conflict", "note": conflict["reason"]})
        elif best:
            ok = best["confidence"] >= FILL
            report.append({"field": f, "value": best["value"], "source": best["source"], "source_label": SRC_LABEL[best["source"]], "confidence": best["confidence"], "status": "filled" if ok else "suggested"})
            if ok:
                fields[f] = best["value"]
        else:
            report.append({"field": f, "status": "not_found"})
    if "category" in fields:                                           # subcategory only when the matched word is more specific than the category
        top = sorted(c.items["category"], key=lambda x: -x["confidence"])[0]
        w = top.get("subword")
        if w and w not in GENERIC.get(fields["category"], set()) and not top.get("via") == "breadcrumb":
            fields["subcategory"] = w
            report.append({"field": "subcategory", "value": w, "source": top["source"], "source_label": SRC_LABEL[top["source"]], "confidence": round(top["confidence"] * 0.9, 2), "status": "filled"})
    sec = [x["value"] for x in sorted(c.items.get("secondary_colors", []), key=lambda x: -x["confidence"]) if x["value"] != fields.get("primary_color")]
    if sec:
        fields["secondary_colors"] = list(dict.fromkeys(sec))[:3]
        report.append({"field": "secondary_colors", "value": fields["secondary_colors"], "source": "jsonld", "source_label": SRC_LABEL["jsonld"], "confidence": 0.95, "status": "filled"})
    extras = {}
    for f in ("currency", "fit"):
        b, _ = c.best(f)
        if b:
            extras[f] = b["value"]
    ids = {k.split(":", 1)[1]: v[0]["value"] for k, v in c.items.items() if k.startswith("identifier:")}
    if ids:
        extras["identifiers"] = ids
    images = []
    for im in sorted(c.items.get("image", []), key=lambda x: -x["confidence"]):
        u = urljoin(base, im["value"].strip())
        if urlparse(u).scheme in ("http", "https") and u not in images:
            images.append(u)
    stated = {"jsonld": found > 0}
    if _is_js_shell(page, found) and not fields.get("name"):
        notes.append("This page builds its content with JavaScript. OFTLY does not run page scripts, so the product details were not available to read.")
    return {"fields": fields, "report": report, "images": images[:6], "extras": extras, "notes": notes, "conflicts": conflicts, "structured_data": bool(stated["jsonld"])}


def looks_blocked(html_text, found_anything):
    """A bot-wall page (CAPTCHA, 'access denied') that returned 200. Only claimed when nothing product-like was found."""
    return (not found_anything) and len(html_text) < 60_000 and bool(BOT_WALL.search(html_text[:60_000]))
