"""Outfit Extractor: outfit photo -> one transparent RGBA PNG per visible garment/accessory -> saved to the user's Closet.

HOW IT WORKS (and what it is not):
* A human-parsing / clothing SEGMENTATION model that THE OPERATOR SUPPLIES labels every pixel of the photo (garments, shoes, bags, glasses ...).
  OFTLY ships no such model (none could be licensed or bundled here). With none configured, `status()` says so and nothing is extracted.
* Each wanted label group becomes one mask. Face, skin, hair, limbs and background labels are simply not in the `groups` map, so they are never extracted.
* The product image is the segmentation CUT-OUT of the real photographed pixels on a transparent background (alpha channel). It is NOT a re-rendered
  studio image: no image-generation model is available, so nothing is invented, and hidden parts are not reconstructed (they are noted as uncertain).
* Everything saved (PNG file, DB row, private original) is verified after it is written; an item is only reported `saved` once it was read back.

Config (env): OFTLY_SEGMENTER_MODEL = ONNX file, input [1,3,S,S], output logits [1,C,h,w];
              OFTLY_SEGMENTER_LABELS = JSON, see docs/EXTRACTOR.md."""
import hashlib
import io
import json
import logging
import os
import threading
import time
import uuid
from pathlib import Path

from PIL import Image, ImageFilter, ImageOps, UnidentifiedImageError

from . import outfit_read, classify, config, db, detector_provider, images, service
from .models import ItemIn

MAX_PHOTO_BYTES = 8 * 1024 * 1024
MAX_PIXELS = 40_000_000               # refuse decompression bombs before decoding (a 8 MB file can expand to gigabytes)
WORK_SIDE = 1280                      # photos are processed at most this large
MIN_SIDE = 48                         # a cut-out smaller than this is reported as failed, not saved
GROUP_LABELS = {"top": "TOPS", "pants": "PANTS", "shoes": "SHOES", "accessories": "ACCESSORIES", "other": "OTHER CLOTHING"}
CAT_GROUP = {"shirts": "top", "tshirts": "top", "tops_blouses": "top", "pants": "pants", "jeans_shorts": "pants", "shoes": "shoes",
             "bags": "accessories", "accessories": "accessories", "watches": "accessories", "sunglasses": "accessories", "jewelry": "accessories", "belts": "accessories"}
_lock = threading.Lock()
_cache = {"key": None, "sess": None, "cfg": None, "err": ""}


def group_of(category):
    return CAT_GROUP.get(category, "other")          # dresses, skirts, custom categories: shown, never dropped


def _load():
    model, labels = os.environ.get("OFTLY_SEGMENTER_MODEL", ""), os.environ.get("OFTLY_SEGMENTER_LABELS", "")
    key = (model, labels)
    with _lock:
        if _cache["key"] == key:
            return _cache["sess"], _cache["cfg"], _cache["err"]
        sess = cfg = None; err = ""
        if not model or not labels:
            err = "No outfit-segmentation model is configured on this server, so outfits cannot be extracted yet."
        elif not Path(model).is_file() or not Path(labels).is_file():
            err = "The configured segmentation model or labels file was not found."
        else:
            try:
                import onnxruntime as ort
                cfg = json.loads(Path(labels).read_text(encoding="utf-8"))
                groups = cfg.get("groups") or {}
                if not cfg.get("labels") or not groups or any(g not in cfg["labels"] for g in groups) or any(not v.get("key") or not v.get("category") or not v.get("name") for v in groups.values()):
                    raise LookupError("The segmentation labels file is invalid (needs labels and groups with key, category and name).")
                sess = ort.InferenceSession(model, providers=["CPUExecutionProvider"])
            except ImportError:
                err = "onnxruntime is not installed."
            except LookupError as e:
                sess = cfg = None; err = str(e)
            except Exception as e:
                sess = cfg = None; err = f"The segmentation model could not be loaded: {type(e).__name__}"
        _cache.update(key=key, sess=sess, cfg=cfg, err=err)
        return sess, cfg, err


def reset_cache():
    with _lock:
        _cache.update(key=None, sess=None, cfg=None, err="")


def status():
    from . import recog_claims
    sess, cfg, err = _load()
    prov = detector_provider.configured()
    ok = sess is not None or prov is not None
    reason = "" if ok else (detector_provider.error() or err)
    return {"available": ok, "reason": reason, "inference": inference_metrics(), "engine": "detector+segmenter" if prov else "segmentation" if sess else "none", "evaluation": recog_claims.summary(prov.identity if prov else ("onnx-segmenter:" + Path(os.environ.get("OFTLY_SEGMENTER_MODEL", "")).name if sess else None))}


# ------------------------------------------------------------------ image helpers
def dhash(img: Image.Image) -> str:
    g = img.convert("L").resize((9, 8), Image.LANCZOS)
    px = list(g.getdata())
    bits = 0
    for r in range(8):
        for c in range(8):
            bits = (bits << 1) | (1 if px[r * 9 + c] > px[r * 9 + c + 1] else 0)
    return f"{bits:016x}"


def hamming(a: str, b: str) -> int:
    return bin(int(a, 16) ^ int(b, 16)).count("1") if a and b else 64


def validate_rgba(img: Image.Image):
    """Genuine transparency: RGBA, some fully transparent pixels AND some opaque ones, and a sane size. Returns an error string or ''."""
    if img.mode != "RGBA":
        return "not an RGBA image"
    if min(img.size) < MIN_SIDE:
        return f"too small ({img.size[0]}x{img.size[1]})"
    lo, hi = img.getchannel("A").getextrema()
    if lo != 0:
        return "no transparent pixels (the background was not removed)"
    if hi < 250:
        return "no opaque pixels"
    return ""


def palette_of(img: Image.Image):
    """Primary + secondary colour names and the primary's share of the opaque pixels (the cut-out's alpha is the garment mask: the background never counts)."""
    from . import colour
    r = colour.analyse(img.convert("RGBA"))
    if not r["name"]:
        return "", [], 0.0
    return r["name"], [a["name"] for a in r["alternatives"] if a["share"] >= 0.2], r["share"]


# ------------------------------------------------------------------ inference guard: timeout, concurrency limit, observability
log = logging.getLogger("oftly.recognition")
_metrics = {"runs": 0, "ok": 0, "errors": 0, "timeouts": 0, "busy": 0, "last_ms": None, "total_ms": 0}
_mlock = threading.Lock()
_pool = {"n": None, "sem": None, "ex": None}


def _limits():
    return (max(1, int(os.environ.get("OFTLY_INFERENCE_CONCURRENCY", "1"))), float(os.environ.get("OFTLY_INFERENCE_TIMEOUT", "60")),
            float(os.environ.get("OFTLY_INFERENCE_QUEUE_WAIT", "20")))


def _count(**kw):
    with _mlock:
        for k, v in kw.items():
            _metrics[k] = (_metrics[k] or 0) + v if k not in ("last_ms",) else v


def inference_metrics():
    """Counters only (no photo, account or garment data). Mean time is over successful runs."""
    with _mlock:
        m = dict(_metrics)
    m["mean_ms"] = round(m["total_ms"] / m["ok"]) if m["ok"] else None
    m.pop("total_ms")
    conc, timeout, wait = _limits()
    m.update(concurrency=conc, timeout_s=timeout, queue_wait_s=wait)
    return m


def reset_metrics():
    with _mlock:
        _metrics.update(runs=0, ok=0, errors=0, timeouts=0, busy=0, last_ms=None, total_ms=0)


def guarded_find(prov, img):
    """prov.find(img) with a concurrency cap and a deadline. Returns (found, error_message). A model that hangs cannot hold the request open forever;
    its worker thread keeps its slot until it really finishes, so a stuck model cannot be overloaded with more work (callers get 'busy' instead)."""
    import concurrent.futures as cf
    conc, timeout, wait = _limits()
    if _pool["n"] != conc:
        _pool.update(n=conc, sem=threading.BoundedSemaphore(conc), ex=cf.ThreadPoolExecutor(max_workers=conc, thread_name_prefix="oftly-infer"))
    sem, ex = _pool["sem"], _pool["ex"]
    _count(runs=1)
    if not sem.acquire(timeout=wait):
        _count(busy=1); log.warning("recognition busy: no free inference slot within %ss", wait)
        return None, "Recognition is busy right now. Please try again in a minute."
    t0 = time.time()

    def work():
        try:
            return prov.find(img)
        finally:
            sem.release()
    fut = ex.submit(work)
    try:
        found = fut.result(timeout=timeout)
    except cf.TimeoutError:
        _count(timeouts=1); log.error("recognition timed out after %ss", timeout)
        return None, "Recognition took too long on this photo. Try a smaller or clearer photo."
    except Exception as e:
        _count(errors=1); log.error("recognition failed: %s", type(e).__name__)
        raise
    ms = round((time.time() - t0) * 1000)
    _count(ok=1, last_ms=ms, total_ms=ms); log.info("recognition ok: %d candidates in %d ms", len(found), ms)
    return found, ""


# ------------------------------------------------------------------ segmentation
def _segment(img: Image.Image, sess, cfg):
    import numpy as np
    size = int(cfg.get("size", 512))
    mean, std = np.array(cfg.get("mean", [0, 0, 0]), dtype=np.float32), np.array(cfg.get("std", [1, 1, 1]), dtype=np.float32)
    a = (np.asarray(img.resize((size, size), Image.BILINEAR), dtype=np.float32) / 255.0 - mean) / std
    out = np.asarray(sess.run(None, {sess.get_inputs()[0].name: a.transpose(2, 0, 1)[None].astype(np.float32)})[0], dtype=np.float32)
    out = out.reshape(out.shape[-3:])                                  # (C,h,w)
    if out.shape[0] != len(cfg["labels"]):
        raise ValueError(f"model has {out.shape[0]} classes but the labels file lists {len(cfg['labels'])}")
    e = np.exp(out - out.max(0, keepdims=True)); prob = e / e.sum(0, keepdims=True)
    return prob.argmax(0), prob.max(0)


def analyse(data: bytes):
    """-> (candidates, stages, error). candidates: [{key,name,category,confidence,rgba,uncertain,rejected}]. Never returns the photo as a product."""
    import numpy as np
    sess, cfg, err = _load()
    stages = []
    def stage(name, t0, ok=True, note=""):
        stages.append({"stage": name, "ok": ok, "ms": round((time.time() - t0) * 1000), "note": note})
    prov = detector_provider.configured()
    if not sess and not prov:
        return [], stages, detector_provider.error() or err
    t0 = time.time()
    raw = Image.open(io.BytesIO(data))
    if raw.size[0] * raw.size[1] > MAX_PIXELS:
        return [], stages, "This photo is too large to process. Please use a smaller one."
    img = ImageOps.exif_transpose(raw).convert("RGB"); img.thumbnail((WORK_SIDE, WORK_SIDE))
    stage("Analysing outfit", t0, note=f"{img.size[0]}x{img.size[1]} px")
    t0 = time.time()
    if prov:
        try:
            found, gerr = guarded_find(prov, img)
        except Exception as e:
            stage("Identifying clothing items", t0, False, f"{type(e).__name__}"[:160])
            return [], stages, "The detection model failed on this photo."
        if gerr:
            stage("Identifying clothing items", t0, False, gerr[:160])
            return [], stages, gerr
    else:
        t0 = time.time()
        try:
            lab, conf = _segment(img, sess, cfg)
        except Exception as e:
            stage("Identifying clothing items", t0, False, f"{type(e).__name__}: {e}"[:160])
            return [], stages, "The segmentation model failed on this photo."
        labels, groups = cfg["labels"], cfg["groups"]
        by_key = {}
        for lname, g in groups.items():
            by_key.setdefault(g["key"], {"g": g, "idx": []})["idx"].append(labels.index(lname))
        found = []
        minf = float(cfg.get("min_area_frac", 0.004))
        for key, v in by_key.items():
            m = np.isin(lab, v["idx"])
            frac = float(m.mean())
            if frac <= 0:
                continue
            cand = {"key": key, "name": v["g"]["name"], "category": v["g"]["category"], "frac": frac, "uncertain": [], "rejected": ""}
            cand["confidence"] = round(float(conf[m].mean()), 3)
            if frac < minf:
                if frac >= minf / 4:
                    cand["rejected"] = "Seen in the photo but too small to extract cleanly."
                    found.append((cand, None))
                continue
            found.append((cand, m))

    stage("Identifying clothing items", t0, note=f"{len(found)} found")
    t0 = time.time(); out = []
    for cand, m in found:
        if m is None:
            out.append(cand); continue
        mask = Image.fromarray((m * 255).astype("uint8")).resize(img.size, Image.BILINEAR).point(lambda p: 255 if p > 127 else 0).filter(ImageFilter.MedianFilter(5))
        box = mask.getbbox()
        if not box:
            cand["rejected"] = "The item's outline was empty after cleaning."; out.append(cand); continue
        W, H = img.size
        cand.setdefault("box_frac", [round(box[0] / W, 4), round(box[1] / H, 4), round(box[2] / W, 4), round(box[3] / H, 4)])
        if box[0] <= 1 or box[1] <= 1 or box[2] >= W - 1 or box[3] >= H - 1:
            cand["uncertain"].append("Cut by the photo's edge: only the visible part is shown.")
        fill = sum(1 for p in mask.crop(box).resize((64, 64)).getdata() if p) / 4096
        if fill < 0.3:
            cand["uncertain"].append("Thin or partly covered: only the visible part is shown.")
        alpha = mask.filter(ImageFilter.MinFilter(3)).filter(ImageFilter.GaussianBlur(1.0))   # shave 1px of background fringe, soften the edge
        pad = max(4, round(0.04 * max(box[2] - box[0], box[3] - box[1])))
        box = (max(0, box[0] - pad), max(0, box[1] - pad), min(W, box[2] + pad), min(H, box[3] + pad))
        rgba = img.crop(box).convert("RGBA"); rgba.putalpha(alpha.crop(box))
        rgba.thumbnail((800, 800))
        side = max(rgba.size); canvas = Image.new("RGBA", (side, side), (0, 0, 0, 0))
        canvas.paste(rgba, ((side - rgba.size[0]) // 2, (side - rgba.size[1]) // 2))
        cand["rgba"] = canvas; out.append(cand)
    stage("Extracting individual products", t0, note=f"{sum(1 for c in out if 'rgba' in c)} cut out")
    t0 = time.time()
    classify.refine(out)
    stage("Checking categories", t0, note=f"{sum(1 for c in out if c.get('needs_confirmation'))} need confirmation")
    return out, stages, ""


# ------------------------------------------------------------------ persistence
def _read_back(item_id, png_name):
    """Independent connection + the file on disk: the only proof of 'saved'."""
    with db.conn() as c:
        row = c.execute("SELECT id,image,category FROM items WHERE id=?", (item_id,)).fetchone()
    if not row or row["image"] != png_name:
        return "The database did not confirm the item."
    f = config.media_dir() / png_name
    try:
        with Image.open(f) as im:
            im.load(); return validate_rgba(im.copy())
    except Exception:
        return "The saved image could not be read back."


def drop_source_if_unused(c, name):
    if name and not c.execute("SELECT 1 FROM items WHERE source_image=?", (name,)).fetchone():
        (config.private_dir() / name).unlink(missing_ok=True)


def _existing_photo(photo_sha, photo_dh):
    with db.conn() as c:
        rows = c.execute("SELECT DISTINCT source_sha, source_dhash FROM items WHERE source_sha!=''").fetchall()
        for r in rows:
            if r["source_sha"] == photo_sha or hamming(r["source_dhash"], photo_dh) <= 3:
                return [service.row_to_item(x) for x in c.execute(service.ITEM_SELECT + " WHERE i.source_sha=?", (r["source_sha"],))]
    return []


def _view(it, status, reason="", conf=None, notes=()):
    cat = it.get("category", "")
    return {"status": status, "id": it.get("id"), "name": it.get("name", ""), "category": cat, "group": group_of(cat), "group_label": GROUP_LABELS[group_of(cat)],
            "image_url": it.get("image_url"), "confidence": conf if conf is not None else it.get("extraction_confidence"), "uncertain": list(notes), "reason": reason,
            "primary_color": it.get("primary_color") or "", "pattern": it.get("pattern") or ""}


def extract_photo(data: bytes, filename="", stage=False):
    """Process ONE photo. Returns {filename, status: saved|partial|duplicate|failed|nothing, message, stages, items:[...]}.

    stage=True is the review flow: detections are held as UNSAVED drafts (status 'staged', a `stage_token` each) and NO closet row is created until
    `confirm_staged()` is called for them. stage=False saves immediately (kept for existing callers and tests)."""
    res = {"filename": filename, "status": "failed", "message": "", "stages": [], "items": []}
    try:
        probe = Image.open(io.BytesIO(data))
        fmt = probe.format; probe.verify()
        if fmt not in ("JPEG", "PNG"):
            res["message"] = "Only JPG, JPEG or PNG photos are supported."; return res
        ph = ImageOps.exif_transpose(Image.open(io.BytesIO(data))).convert("RGB")
        if min(ph.size) < 128:
            res["message"] = "This photo is too small to analyse (shorter side under 128 px)."; return res
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError, SyntaxError, ValueError):
        res["message"] = "That file is not a valid image."; return res
    if data[4:12] in (b"ftypheic", b"ftypheix", b"ftypmif1"):
        res["message"] = "HEIC photos are not supported; export as JPEG."; return res
    sha = hashlib.sha256(data).hexdigest(); ph.thumbnail((256, 256)); pdh = dhash(ph)
    dup = _existing_photo(sha, pdh)
    if dup:
        res.update(status="duplicate", message=f"This photo was already extracted ({len(dup)} item{'s' if len(dup) != 1 else ''} are in your closet). Nothing was added twice.",
                   items=[_view(i, "duplicate", "Already in your closet") for i in dup])
        return res
    cands, stages, err = analyse(data)
    res["stages"] = stages
    if err:
        res["message"] = err; return res
    if not cands:
        res.update(status="nothing", message="No clothing items were recognised in this photo."); return res
    t0 = time.time(); photo_name = ""
    if stage:
        purge_stale()
    with db.conn() as c:
        known = [(r["category"], r["cut_dhash"]) for r in c.execute("SELECT category,cut_dhash FROM items WHERE cut_dhash!=''")]
        cats = {r["id"] for r in c.execute("SELECT id FROM categories")}
    saved = 0
    for cd in cands:
        if cd.get("rejected"):
            res["items"].append(_view({"name": cd["name"], "category": cd["category"]}, "failed", cd["rejected"], cd["confidence"])); continue
        rgba = cd["rgba"]; bad = validate_rgba(rgba)
        if bad:
            res["items"].append(_view({"name": cd["name"], "category": cd["category"]}, "failed", f"Background removal failed: {bad}.", cd["confidence"])); continue
        cdh = dhash(Image.alpha_composite(Image.new("RGBA", rgba.size, (128, 128, 128, 255)), rgba))
        cat = cd["category"] if cd["category"] in cats else "accessories"
        same = next((x for x in known if x[0] == cat and hamming(x[1], cdh) <= 6), None)
        if same:
            with db.conn() as c:
                row = c.execute(service.ITEM_SELECT + " WHERE i.category=? AND i.cut_dhash=?", (same[0], same[1])).fetchone()
            res["items"].append(_view(service.row_to_item(row), "duplicate", "A matching item is already in your closet", cd["confidence"])); continue
        primary, secondary, share = palette_of(rgba)
        notes = list(cd["uncertain"]) + ["Brand and material could not be identified.", "Pattern is only classed as solid or patterned." if share < 0.75 else ""]
        notes = [n for n in notes if n]
        png = f"{uuid.uuid4().hex}.png"; path = config.media_dir() / png
        if stage:
            try:
                rgba.save(path, "PNG", optimize=True)
                if not photo_name:
                    photo_name = f"{uuid.uuid4().hex}.jpg"
                    big = ImageOps.exif_transpose(Image.open(io.BytesIO(data))).convert("RGB"); big.thumbnail((1600, 1600))
                    big.save(config.private_dir() / photo_name, "JPEG", quality=88)
                name = f"{primary.capitalize()} {cd['name'].lower()}".strip() if primary else cd["name"]
                token = uuid.uuid4().hex
                rec = {"png": png, "photo": photo_name, "sha": sha, "pdh": pdh, "cdh": cdh, "conf": cd["confidence"], "notes": notes, "name": name,
                       "category": cat, "subcategory": cd["name"], "primary": primary, "secondary": secondary,
                       "alternatives": cd.get("alternatives", []), "needs_confirmation": bool(cd.get("needs_confirmation")), "confirm_reason": cd.get("confirm_reason", ""),
                       "pattern": "solid" if share >= 0.75 else "patterned", "created": time.time()}
                (config.private_dir() / f"stage_{token}.json").write_text(json.dumps(rec))
                v = _view({"name": name, "category": cat, "image_url": f"/media/{png}"}, "staged", "", cd["confidence"], notes)
                v["stage_token"] = token; v["primary_color"] = primary; v["box"] = cd.get("box_frac"); v["pattern"] = rec["pattern"]
                v["alternatives"] = rec["alternatives"]; v["needs_confirmation"] = rec["needs_confirmation"]; v["confirm_reason"] = rec["confirm_reason"]
                known.append((cat, cdh)); saved += 1
                res["items"].append(v)
            except Exception as e:
                path.unlink(missing_ok=True)
                res["items"].append(_view({"name": cd["name"], "category": cat}, "failed", f"Could not be prepared ({type(e).__name__}).", cd["confidence"]))
            continue
        try:
            rgba.save(path, "PNG", optimize=True)
            if not photo_name:
                photo_name = f"{uuid.uuid4().hex}.jpg"
                big = ImageOps.exif_transpose(Image.open(io.BytesIO(data))).convert("RGB"); big.thumbnail((1600, 1600))
                big.save(config.private_dir() / photo_name, "JPEG", quality=88)
            name = f"{primary.capitalize()} {cd['name'].lower()}".strip() if primary else cd["name"]
            m = ItemIn(name=name, category=cat, subcategory=cd["name"], image=png, primary_color=primary, secondary_colors=secondary,
                       pattern="solid" if share >= 0.75 else "patterned", notes="Extracted from an outfit photo.")
            with db.conn() as c:
                iid = service.insert_item(c, m)
                c.execute("UPDATE items SET source_image=?, source_sha=?, source_dhash=?, cut_dhash=?, extraction_confidence=?, extraction_notes=? WHERE id=?",
                          (photo_name, sha, pdh, cdh, cd["confidence"], json.dumps(notes), iid))
            problem = _read_back(iid, png)
            if problem:
                with db.conn() as c:
                    c.execute("DELETE FROM items WHERE id=?", (iid,))
                path.unlink(missing_ok=True)
                res["items"].append(_view({"name": name, "category": cat}, "failed", f"Not saved: {problem}", cd["confidence"])); continue
            with db.conn() as c:
                row = c.execute(service.ITEM_SELECT + " WHERE i.id=?", (iid,)).fetchone()
            known.append((cat, cdh)); saved += 1
            res["items"].append(_view(service.row_to_item(row), "saved", "", cd["confidence"], notes))
        except Exception as e:
            path.unlink(missing_ok=True)
            res["items"].append(_view({"name": cd["name"], "category": cat}, "failed", f"Could not be saved ({type(e).__name__}).", cd["confidence"]))
    if photo_name and not saved:
        (config.private_dir() / photo_name).unlink(missing_ok=True)
    if stage:
        bad_n = sum(1 for i in res["items"] if i["status"] == "failed")
        res["stages"] = stages + [{"stage": "Preparing items for review", "ok": saved > 0, "ms": round((time.time() - t0) * 1000), "note": f"{saved} drafts, nothing saved yet"}]
        res["status"] = "staged" if saved else "failed"
        res["outfit"] = outfit_read.read([i for i in res["items"] if i.get("status") == "staged"])   # whole-outfit read (None for fewer than two garments)
        res["message"] = (f"{saved} item{'s' if saved != 1 else ''} found, waiting for your confirmation" + (f", {bad_n} could not be processed" if bad_n else "")) if saved else "Nothing could be prepared from this photo."
        return res
    res["stages"] = stages + [{"stage": "Removing backgrounds", "ok": True, "ms": 0, "note": "done during extraction (transparent cut-outs)"},
                              {"stage": "Saving items to Closet", "ok": saved > 0, "ms": round((time.time() - t0) * 1000), "note": f"{saved} confirmed by the database"}]
    bad_n = sum(1 for i in res["items"] if i["status"] == "failed")
    res["status"] = "saved" if saved and not bad_n else "partial" if saved else "failed"
    res["outfit"] = outfit_read.read([i for i in res["items"] if i.get("status") in ("saved", "duplicate")])   # same whole-outfit read as the staged path
    res["message"] = (f"{saved} item{'s' if saved != 1 else ''} saved" + (f", {bad_n} could not be processed" if bad_n else "")) if saved else "Nothing could be saved from this photo."
    return res


# ------------------------------------------------------------------ review flow: staged drafts -> confirmed closet items
STAGE_MAX_AGE = 24 * 3600
_TOKEN_OK = __import__("re").compile(r"^[0-9a-f]{32}$")


def _sidecar(token):
    if not isinstance(token, str) or not _TOKEN_OK.match(token):
        return None
    return config.private_dir() / f"stage_{token}.json"          # private_dir() is the signed-in account's own folder: tokens cannot cross accounts


def _photo_in_use(c, name, ignore=None):
    if not name:
        return False
    if c.execute("SELECT 1 FROM items WHERE source_image=?", (name,)).fetchone():
        return True
    for f in config.private_dir().glob("stage_*.json"):
        if f == ignore:
            continue
        try:
            if json.loads(f.read_text()).get("photo") == name:
                return True
        except Exception:
            continue
    return False


def discard_staged(tokens):
    """Throw drafts away: their cut-out files, sidecars and (when nothing else needs it) the private original."""
    n = 0
    for t in tokens:
        f = _sidecar(t)
        if not f or not f.exists():
            continue
        try:
            rec = json.loads(f.read_text())
        except Exception:
            rec = {}
        f.unlink(missing_ok=True)
        if rec.get("png") and "/" not in rec["png"]:
            (config.media_dir() / rec["png"]).unlink(missing_ok=True)
        with db.conn() as c:
            if rec.get("photo") and not _photo_in_use(c, rec["photo"]):
                (config.private_dir() / rec["photo"]).unlink(missing_ok=True)
        n += 1
    return n


def purge_stale(max_age=STAGE_MAX_AGE):
    """Drafts nobody confirmed are removed after a day; they were never part of the wardrobe."""
    old = []
    for f in config.private_dir().glob("stage_*.json"):
        try:
            if time.time() - json.loads(f.read_text()).get("created", 0) > max_age:
                old.append(f.stem[len("stage_"):])
        except Exception:
            old.append(f.stem[len("stage_"):])
    return discard_staged(old)


def confirm_staged(entries):
    """entries: [{token, name?, category?, primary_color?}]. Only here does a draft become a closet item (read back like any save).
    Returns [{token, status: saved|failed, item|reason}]."""
    out = []
    with db.conn() as c:
        cats = {r["id"] for r in c.execute("SELECT id FROM categories")}
    for e in entries:
        token = e.get("token"); f = _sidecar(token)
        if not f or not f.exists():
            out.append({"token": token, "status": "failed", "reason": "This item is no longer waiting for confirmation. Please analyse the photo again."}); continue
        try:
            rec = json.loads(f.read_text())
            if rec.get("needs_confirmation") and not e.get("category_confirmed") and not (e.get("category") in cats and e.get("category") != rec.get("category")):
                out.append({"token": token, "status": "failed", "needs_confirmation": True,
                            "reason": "Please confirm this item's category first: " + (rec.get("confirm_reason") or "it was not certain.")}); continue
            png = rec["png"]
            if "/" in png or not (config.media_dir() / png).exists():
                raise ValueError("cut-out missing")
            name = " ".join(str(e.get("name") or rec["name"]).split())[:120] or rec["name"]
            cat = e.get("category") if e.get("category") in cats else rec["category"]
            primary = (e.get("primary_color") if e.get("primary_color") is not None else rec["primary"]) or ""
            m = ItemIn(name=name, category=cat, subcategory=rec["subcategory"], image=png, primary_color=str(primary)[:40], secondary_colors=rec["secondary"],
                       pattern=rec["pattern"], notes="Extracted from an outfit photo and confirmed by you.")
            with db.conn() as c:
                iid = service.insert_item(c, m)
                c.execute("UPDATE items SET source_image=?, source_sha=?, source_dhash=?, cut_dhash=?, extraction_confidence=?, extraction_notes=? WHERE id=?",
                          (rec["photo"], rec["sha"], rec["pdh"], rec["cdh"], rec["conf"], json.dumps(rec["notes"]), iid))
            problem = _read_back(iid, png)
            if problem:
                with db.conn() as c:
                    c.execute("DELETE FROM items WHERE id=?", (iid,))
                out.append({"token": token, "status": "failed", "reason": f"Not saved: {problem}"}); continue
            f.unlink(missing_ok=True)
            with db.conn() as c:
                row = c.execute(service.ITEM_SELECT + " WHERE i.id=?", (iid,)).fetchone()
            out.append({"token": token, "status": "saved", "item": service.row_to_item(row)})
        except Exception as ex:
            out.append({"token": token, "status": "failed", "reason": f"Could not be saved ({type(ex).__name__})."})
    return out
