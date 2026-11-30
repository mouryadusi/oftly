"""Product-URL import. Fetching is SSRF-hardened; reading is delegated to extract.py (multi-source, confidence-scored).

Fetching rules: http(s) only, ports 80/443, no credentials in the URL, every address of every hop must be public (re-checked on
each redirect) and the connection is PINNED to the address that was checked, so the name cannot resolve somewhere else between the
check and the connect (DNS rebinding). Short timeouts, an overall deadline, size caps on the page and the image (counted after
decompression), HTML only. Websites that require sign-in or use bot protection are reported as protected; OFTLY never tries to get around them.
"""
import ipaddress
import socket
import threading
import re
import time
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urljoin, urlparse, urlunparse

import httpx
from PIL import Image
import io

from . import extract, images, intelligence

TIMEOUT, MAX_HTML, MAX_IMG, DEADLINE = httpx.Timeout(6.0, connect=4.0), 1_500_000, 5_000_000, 15.0
CACHE_TTL, CACHE_MAX = 600.0, 64
MIN_IMG_SIDE = 120
UA = "OFTLYWardrobe/0.5 (personal wardrobe app; reads public product pages on request)"
MESSAGES = {401: "This page needs a sign-in, so OFTLY cannot read it.", 403: "The shop refused automatic access (it uses bot protection). OFTLY does not bypass that.",
            404: "That page was not found (HTTP 404). Check the link.", 410: "That page no longer exists.", 429: "The shop is limiting automatic requests right now. Try again later.",
            451: "The shop does not allow access to that page."}


class ImportFailure(Exception):
    pass


def resolve(host, port):
    """All addresses for host. Separate function so tests can substitute DNS without touching the network."""
    return [i[4][0] for i in socket.getaddrinfo(host, port, proto=socket.IPPROTO_TCP)]


def check_url(url):
    """Validate the URL and return (scheme, host, port, ip) where ip is a PUBLIC address the connection must use."""
    p = urlparse(url)
    if p.scheme not in ("http", "https") or not p.hostname:
        raise ImportFailure("Only http:// and https:// product links are supported.")
    if p.username or p.password:
        raise ImportFailure("Links containing a username or password are not supported.")
    try:
        port = p.port
    except ValueError:
        raise ImportFailure("That link has an invalid port.")
    if port not in (None, 80, 443):
        raise ImportFailure("Unusual ports are blocked.")
    port = port or (443 if p.scheme == "https" else 80)
    try:
        addrs = resolve(p.hostname, port)
    except socket.gaierror:
        raise ImportFailure("Could not find that website.")
    if not addrs:
        raise ImportFailure("Could not find that website.")
    for a in addrs:
        ip = ipaddress.ip_address(a.split("%")[0])
        if not ip.is_global or (isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped and not ip.ipv4_mapped.is_global):
            raise ImportFailure("Blocked: that address is not on the public internet.")
    return p.scheme, p.hostname, port, addrs[0].split("%")[0]


def pin(url):
    """-> (url with the checked IP as host, Host header, SNI/verification name). Raises ImportFailure for any unsafe URL."""
    scheme, host, port, ip = check_url(url)
    p = urlparse(url)
    ip_host = f"[{ip}]" if ":" in ip else ip
    netloc = ip_host + ("" if p.port in (None, 80, 443) else f":{p.port}")
    host_header = host if p.port in (None, 80, 443) else f"{host}:{p.port}"
    return urlunparse((p.scheme, netloc, p.path or "/", p.params, p.query, "")), host_header, host


def _enough_html(buf):
    """True once a complete JSON-LD block that describes a Product has arrived: the rest of the page cannot improve on it, so stop downloading."""
    i = buf.rfind(b"application/ld+json")
    if i < 0:
        return False
    j = buf.find(b"</script>", i)
    return j > 0 and b'"Product"' in buf[i:j] or j > 0 and b"/Product" in buf[i:j]


def fetch(url, limit, want="html", deadline=None, client=None):
    """-> (bytes, final_url, charset). `want` is "html" or "image". Pass `client` to reuse connections within one import."""
    deadline = deadline or time.monotonic() + DEADLINE
    headers_base = {"User-Agent": UA, "Accept": "text/html,application/xhtml+xml" if want == "html" else "image/*", "Accept-Language": "en"}
    own = client is None
    client = client or httpx.Client(timeout=TIMEOUT, follow_redirects=False)
    try:
        for _ in range(5):
            if time.monotonic() > deadline:
                raise ImportFailure("The website took too long to respond.")
            pinned, host_header, sni = pin(url)
            h = {**headers_base, "Host": host_header}
            with client.stream("GET", pinned, headers=h, extensions={"sni_hostname": sni}) as r:
                if r.status_code in (301, 302, 303, 307, 308):
                    loc = r.headers.get("location", "")
                    if not loc:
                        raise ImportFailure("The website redirected without saying where.")
                    url = urljoin(url, loc)
                    continue
                if r.status_code >= 400:
                    raise ImportFailure(MESSAGES.get(r.status_code) or (f"The website had a problem (HTTP {r.status_code}). Try again later." if r.status_code >= 500 else f"The site returned HTTP {r.status_code}; it may block automated access."))
                ctype = r.headers.get("content-type", "").split(";")[0].strip().lower()
                if want == "html" and ctype and ctype not in ("text/html", "application/xhtml+xml", "text/plain"):
                    raise ImportFailure("That link does not point to a web page.")
                if want == "image" and ctype and not ctype.startswith("image/"):
                    raise ImportFailure("That address is not an image.")
                buf = bytearray()
                for chunk in r.iter_bytes():
                    buf += chunk
                    if len(buf) > limit:
                        raise ImportFailure("The response was too large.")
                    if time.monotonic() > deadline:
                        raise ImportFailure("The website took too long to respond.")
                    if want == "html" and len(buf) > 20_000 and _enough_html(buf):
                        break
                return bytes(buf), url, (r.charset_encoding or "")
        raise ImportFailure("Too many redirects.")
    finally:
        if own:
            client.close()


def decode(raw, charset=""):
    for enc in (charset, "utf-8"):
        if enc:
            try:
                return raw.decode(enc)
            except (UnicodeDecodeError, LookupError):
                pass
    return raw.decode("utf-8", "replace")


def valid_image(data):
    """Reject images too small to be a product photo (tracking pixels, icons) before storing."""
    try:
        w, h = Image.open(io.BytesIO(data)).size
    except Exception:
        raise images.UploadError("not a readable image")
    if min(w, h) < MIN_IMG_SIDE:
        raise images.UploadError(f"image is only {w}x{h}px")


def _get(url, limit, want, **kw):
    got = fetch(url, limit, want, **kw)
    return got if len(got) == 3 else (*got, "")


def _fetch_html(url, **kw):
    raw, final, cs = _get(url, MAX_HTML, "html", **kw)
    return decode(raw, cs), final


_cache, _inflight, _lock = {}, {}, threading.Lock()


def _key(url):
    from . import config
    return (config.current_uid(), url)


def import_product(url):
    """Cached per account for ten minutes (successful results only) and de-duplicated: a second request for the same link while the first is running waits for it instead of fetching again."""
    import copy
    url = (url or "").strip()
    if not url:
        return _import(url)
    k = _key(url)
    with _lock:
        hit = _cache.get(k)
        if hit and time.monotonic() - hit[0] < CACHE_TTL:
            return {**copy.deepcopy(hit[1]), "cached": True}
        ev = _inflight.get(k)
        if ev is None:
            _inflight[k] = ev = threading.Event()
            leader = True
        else:
            leader = False
    if not leader:
        ev.wait(DEADLINE + 5)
        with _lock:
            hit = _cache.get(k)
        if hit:
            return {**copy.deepcopy(hit[1]), "cached": True}
        return _import(url)
    try:
        r = _import(url)
        if r.get("ok"):
            with _lock:
                if len(_cache) >= CACHE_MAX:
                    _cache.pop(min(_cache, key=lambda x: _cache[x][0]), None)
                _cache[k] = (time.monotonic(), copy.deepcopy(r))
        return r
    finally:
        with _lock:
            _inflight.pop(k, None)
        ev.set()


def clear_cache():
    with _lock:
        _cache.clear()


def _pick_image(urls, client, deadline, warnings):
    """Download the candidate images at the same time and use the first (in priority order) that is a real product photo."""
    def one(u):
        try:
            data, _, _ = _get(u, MAX_IMG, "image", client=client, deadline=deadline)
            valid_image(data)
            return data, None
        except (ImportFailure, httpx.HTTPError, images.UploadError) as e:
            return None, str(e) or e.__class__.__name__
    if not urls:
        return None
    with ThreadPoolExecutor(max_workers=len(urls)) as ex:
        results = list(ex.map(one, urls))
    chosen = None
    for data, err in results:
        if data is not None:
            if chosen is None:
                chosen = data
        else:
            warnings.append(f"Skipped one product image ({err}).")
    return chosen


GENERIC_NAME = re.compile(r"^\s*(home(page)?|welcome|404|page not found|not found|error|access denied|sign in|log in|login|(shopping )?cart|just a moment|attention required|our story|about us|new arrivals?)\b", re.I)
STRUCTURED = {"jsonld", "microdata", "embedded-json", "name"}


def assess(fields, report, has_image):
    """Decide the import outcome from what was really read. Returns (status, ok, missing).
    failed   : no evidence this is a product page (a heading or title alone, a logo, a 404 or home page). ok=False, ask for manual entry.
    partial  : a real product name plus evidence, but something is missing (category, colour or photo). ok=True, `missing` says what to enter.
    complete : name, category, colour and a photo all found."""
    name = (fields.get("name") or "").strip()
    if GENERIC_NAME.match(name):
        name = ""
    src = next((r.get("source") for r in report if r.get("field") == "name" and r.get("status") == "filled"), None)
    other = any(fields.get(k) not in (None, "") for k in ("price", "brand", "category", "primary_color", "material"))
    evidence = bool(name) and (src in STRUCTURED or other)
    if not evidence:
        return "failed", False, []
    missing = [lbl for k, lbl in (("category", "category"), ("primary_color", "colour")) if not fields.get(k)] + ([] if has_image else ["photo"])
    return ("partial" if missing else "complete"), True, missing


def _import(url):
    t0 = time.monotonic()
    result = {"ok": False, "status": "failed", "fields": {"product_url": url}, "image": None, "image_url": None, "suggested_color": None,
              "warnings": [], "report": [], "extras": {}, "suggestions": [], "timing_ms": {}}
    if not url:
        result["error"] = "Paste a product link first."
        return result
    deadline = time.monotonic() + DEADLINE
    client = httpx.Client(timeout=TIMEOUT, follow_redirects=False)
    try:
        try:
            html, final = _fetch_html(url, client=client, deadline=deadline)
        except ImportFailure as e:
            result["error"] = str(e)
            return result
        except httpx.TimeoutException:
            result["error"] = "The website took too long to respond."
            return result
        except httpx.HTTPError:
            result["error"] = "Could not reach the website (network error)."
            return result
        t1 = time.monotonic()
        ex = extract.extract(html, url, final)
        result["fields"].update(ex["fields"])
        result["report"], result["extras"], result["warnings"] = ex["report"], ex["extras"], list(ex["notes"])
        if extract.looks_blocked(html, bool(ex["fields"])):
            result["fields"] = {"product_url": url}
            result["report"] = []
            result["error"] = "The shop showed a verification or access-denied page instead of the product. OFTLY does not bypass bot protection; enter the details manually."
            return result
        t2 = time.monotonic()
        data = _pick_image(ex["images"][:3], client, deadline, result["warnings"])
        if data is not None:
            try:
                result["image"], result["suggested_color"] = images.save_upload(data)
                result["image_url"] = f"/media/{result['image']}"
                try:                               # optional VEYA / provider suggestions: shown as suggestions, never written to a field
                    for sg in intelligence.get_provider().suggest_attributes(data, "image/jpeg")[:8]:
                        result["suggestions"].append({"field": sg.field, "value": sg.value, "confidence": sg.confidence, "source": "image model", "status": "suggested"})
                except Exception:
                    result["warnings"].append("The optional image-recognition service was unavailable; this does not affect the import.")
            except images.UploadError as e:
                result["warnings"].append(f"Skipped one product image ({e}).")
        if not result["image"]:
            result["warnings"].append("No usable product image was found. Please upload a photo.")
        if result["suggested_color"] and not result["fields"].get("primary_color"):
            result["report"].append({"field": "primary_color", "value": result["suggested_color"], "source": "image", "source_label": "the photo's dominant colour", "confidence": 0.5, "status": "suggested"})
        status, ok, missing = assess(result["fields"], result["report"], bool(result["image"]))
        result["ok"], result["status"], result["missing"] = ok, status, missing
        if not ok:
            if result["image"]:                              # an image on its own (a logo, a banner) is not a product: do not keep it
                images.remove_image(result["image"])
                result["image"] = result["image_url"] = result["suggested_color"] = None
            result["fields"] = {"product_url": url}
            result["report"] = [r for r in result["report"] if r.get("status") != "filled"]
            result["error"] = "No product information could be read from that page. Enter the details manually."
        elif status == "partial":
            result["warnings"].append("Only some details could be read. Please check what was filled in and enter the missing ones manually: " + ", ".join(missing) + ".")
        t3 = time.monotonic()
        result["timing_ms"] = {"page": round((t1 - t0) * 1000), "read": round((t2 - t1) * 1000), "image": round((t3 - t2) * 1000), "total": round((t3 - t0) * 1000)}
        return result
    finally:
        client.close()
