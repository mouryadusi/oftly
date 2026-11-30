"""Photo -> category suggestions, using a classifier model THE OPERATOR SUPPLIES.

OFTLY ships no clothing-recognition model (none could be licensed or bundled), so by default this reports `available: false` and the app asks the
person to choose the category by swiping. To enable recognition, install `onnxruntime` and set:
    OFTLY_RECOGNISER_MODEL   path to an image-classification ONNX model (one image input, one logits/probabilities output)
    OFTLY_RECOGNISER_LABELS  path to a JSON file, see docs/RECOGNITION.md:
        {"labels": ["t-shirt", "trouser", ...], "map": {"t-shirt": "tshirts", "trouser": "pants", ...},
         "size": 224, "mean": [0.485, 0.456, 0.406], "std": [0.229, 0.224, 0.225], "min_confidence": 0.5}
Accuracy is entirely the model's: OFTLY does not claim any figure. Suggestions are shown to the person, who can change them; they are never silent."""
import io
import json
import os
import threading
from pathlib import Path

from PIL import Image, ImageOps

_lock = threading.Lock()
_cache = {"key": None, "sess": None, "cfg": None, "err": ""}
VALID = {"shirts", "tshirts", "tops_blouses", "pants", "jeans_shorts", "skirts", "dresses", "jackets", "coats", "traditional", "other_clothing", "shoes", "sneakers", "formal_shoes", "boots",
         "sandals", "heels", "flats", "other_shoes", "bags", "accessories", "watches", "sunglasses", "jewelry", "belts"}      # = the default category ids the server seeds


def _load():
    model, labels = os.environ.get("OFTLY_RECOGNISER_MODEL", ""), os.environ.get("OFTLY_RECOGNISER_LABELS", "")
    key = (model, labels)
    with _lock:
        if _cache["key"] == key:
            return _cache["sess"], _cache["cfg"], _cache["err"]
        sess = cfg = None; err = ""
        if not model or not labels:
            err = "No recognition model is configured on this server."
        elif not Path(model).is_file() or not Path(labels).is_file():
            err = "The configured recognition model or labels file was not found."
        else:
            try:
                import onnxruntime as ort
                cfg = json.loads(Path(labels).read_text(encoding="utf-8"))
                bad = {v for v in cfg.get("map", {}).values() if v not in VALID}
                if cfg.get("mode") == "zero_shot":
                    cfg["_text"] = _load_text(Path(labels).parent, cfg)
                if not cfg.get("labels") or bad:
                    raise LookupError(f"The labels file is invalid ({'unknown categories: ' + ', '.join(sorted(bad)) if bad else 'no labels'}).")
                sess = ort.InferenceSession(model, providers=["CPUExecutionProvider"])
            except ImportError:
                err = "onnxruntime is not installed."
            except LookupError as e:
                sess = cfg = None; err = str(e)
            except Exception as e:  # a broken model must never break uploads
                sess = cfg = None; err = f"The recognition model could not be loaded: {type(e).__name__}"
        _cache.update(key=key, sess=sess, cfg=cfg, err=err)
        return sess, cfg, err


def _load_text(base, cfg):
    """Zero-shot (CLIP / SigLIP style) models: the image encoder is the ONNX file; the text side is precomputed OFFLINE (scripts/export_fashion_siglip.py)
    into a JSON file {"category": {label: [floats]}, "<attribute group>": {label: [floats]}}. Vectors are L2-normalised here."""
    import numpy as np
    f = Path(cfg.get("text_embeddings", ""))
    f = f if f.is_absolute() else base / f
    if not f.is_file():
        raise LookupError("The text-embedding file for the zero-shot model was not found.")
    raw = json.loads(f.read_text(encoding="utf-8"))
    out = {}
    for group, table in raw.items():
        names = list(table)
        m = np.asarray([table[n] for n in names], dtype=np.float64)
        if m.ndim != 2 or not np.isfinite(m).all() or (np.linalg.norm(m, axis=1) == 0).any():
            raise LookupError(f"The text embeddings for '{group}' are invalid.")
        out[group] = (names, m / np.linalg.norm(m, axis=1, keepdims=True))
    cats = out.get("category")
    if not cats or set(cats[0]) != set(cfg["labels"]):
        raise LookupError("The zero-shot category labels and text embeddings do not match.")
    return out


def _zero_shot(emb, cfg, group, top):
    """Cosine similarity of one image embedding with every label of a group -> scaled softmax (relative confidence among THESE labels only)."""
    import numpy as np
    names, m = cfg["_text"][group]
    sims = m @ (emb / (np.linalg.norm(emb) or 1.0))
    z = float(cfg.get("logit_scale", 100.0)) * sims
    e = np.exp(z - z.max()); p = e / e.sum()
    order = np.argsort(-p)[:top]
    return [(names[i], float(p[i])) for i in order]


def status():
    sess, cfg, err = _load()
    return {"available": sess is not None, "reason": "" if sess else err, "min_confidence": (cfg or {}).get("min_confidence", .5)}


def preprocess(data: bytes, size=224, mean=(0.485, 0.456, 0.406), std=(0.229, 0.224, 0.225), resize="crop"):
    """Upright (EXIF), RGB, shorter side to `size`, centre crop, normalised NCHW float32 list-of-lists (numpy imported lazily)."""
    import numpy as np
    img = ImageOps.exif_transpose(Image.open(io.BytesIO(data))).convert("RGB")
    w, h = img.size
    if resize == "squash":              # SigLIP-family models are trained on the whole image squashed to a square; cropping would cut off garments
        img = img.resize((size, size), Image.BICUBIC); l = t = 0
    else:
        s = size / min(w, h)
        img = img.resize((max(size, round(w * s)), max(size, round(h * s))), Image.BILINEAR)
        w, h = img.size; l, t = (w - size) // 2, (h - size) // 2
    a = np.asarray(img.crop((l, t, l + size, t + size)), dtype=np.float32) / 255.0
    a = (a - np.array(mean, dtype=np.float32)) / np.array(std, dtype=np.float32)
    return a.transpose(2, 0, 1)[None].astype(np.float32)


def classify(data: bytes, top=3):
    """Returns {"available", "candidates": [{label, category, confidence}], "suggestion": candidate|None}. Never raises."""
    sess, cfg, err = _load()
    if not sess:
        return {"available": False, "reason": err, "candidates": [], "suggestion": None}
    try:
        import numpy as np
        x = preprocess(data, cfg.get("size", 224), cfg.get("mean", (0.485, 0.456, 0.406)), cfg.get("std", (0.229, 0.224, 0.225)), cfg.get("resize", "crop"))
        out = np.asarray(sess.run(None, {sess.get_inputs()[0].name: x})[0], dtype=np.float64).reshape(-1)
        if cfg.get("mode") == "zero_shot":
            return _classify_zero_shot(out, cfg, top)
        if out.min() < 0 or out.max() > 1 or abs(out.sum() - 1) > 1e-3:      # logits -> probabilities
            e = np.exp(out - out.max()); out = e / e.sum()
        labels, mp = cfg["labels"], cfg.get("map", {})
        cands = []
        for i in np.argsort(-out)[:top]:
            if i < len(labels):
                cands.append({"label": labels[i], "category": mp.get(labels[i]), "confidence": round(float(out[i]), 3)})
        best = next((c for c in cands if c["category"]), None)
        ok = best is not None and best is cands[0] and best["confidence"] >= cfg.get("min_confidence", .5)
        return {"available": True, "reason": "", "candidates": cands, "suggestion": best if ok else None}
    except Exception as e:
        return {"available": True, "reason": f"Recognition failed: {type(e).__name__}", "candidates": [], "suggestion": None}


def _classify_zero_shot(emb, cfg, top):
    mp = cfg.get("map", {})
    ranked = _zero_shot(emb, cfg, "category", top)
    cands = [{"label": n, "category": mp.get(n), "confidence": round(p, 3)} for n, p in ranked]
    best = next((c for c in cands if c["category"]), None)
    margin = (ranked[0][1] - ranked[1][1]) if len(ranked) > 1 else 1.0
    ok = best is not None and best is cands[0] and best["confidence"] >= cfg.get("min_confidence", .5) and margin >= cfg.get("min_margin", 0.0)
    attrs = []
    for group, rule in (cfg.get("attributes") or {}).items():          # pattern, sleeve, neckline, length ... only what the model/export provides, each with its own threshold
        if group in cfg["_text"]:
            n, p = _zero_shot(emb, cfg, group, 1)[0]
            if p >= rule.get("min_confidence", .6):
                attrs.append({"name": group, "label": n, "confidence": round(p, 3)})
    return {"available": True, "reason": "", "candidates": cands, "suggestion": best if ok else None, "attributes": attrs if ok else []}


def reset_cache():
    with _lock:
        _cache.update(key=None, sess=None, cfg=None, err="")
