"""Detector/segmenter pipeline, evaluation metrics, claims gate and the Gemini development-only safeguards. Synthetic detector and segmenter: these prove the
plumbing and the maths. They do NOT prove that Grounding DINO or SAM 2 recognise anything; that needs the real weights and scripts/eval_detection.py."""
import io
import json
import re
import sys
import uuid
from pathlib import Path

import numpy as np
import pytest
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).parent))
import handler_harness  # noqa: E402
handler_harness.install()
from app import config, db, detector_models, detector_provider as dp, gemini_dev, outfit_extract as ox, recog_claims, recog_eval, service  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
PROMPTS = {"shirt": {"category": "shirts", "name": "Shirt"}, "trousers": {"category": "pants", "name": "Trousers"}, "blazer": {"category": "jackets", "name": "Blazer"}}


# ---- resolve ----
def test_resolve_threshold_nms_and_cross_prompt_suppression():
    cfg = {**dp.DEFAULTS, "prompts": PROMPTS}
    dets = [{"prompt": "shirt", "score": 0.9, "box": (0, 0, 10, 10)}, {"prompt": "shirt", "score": 0.6, "box": (0, 0, 10, 9)},        # NMS drops the second
            {"prompt": "blazer", "score": 0.5, "box": (0, 0, 10, 10)},                                                               # same region, lower score: dropped
            {"prompt": "trousers", "score": 0.2, "box": (0, 20, 10, 40)},                                                            # below threshold
            {"prompt": "trousers", "score": 0.8, "box": (0, 20, 10, 40)}, {"prompt": "hat", "score": 0.99, "box": (0, 0, 1, 1)}]    # unknown prompt ignored
    out = dp.resolve(dets, cfg)
    assert [(d["prompt"], d["score"]) for d in out] == [("shirt", 0.9), ("trousers", 0.8)]


def test_max_items_cap():
    cfg = {**dp.DEFAULTS, "prompts": PROMPTS, "max_items": 2}
    dets = [{"prompt": "shirt", "score": 0.9 - i * .01, "box": (i * 20, 0, i * 20 + 10, 10)} for i in range(5)]
    assert len(dp.resolve(dets, cfg)) == 2


def test_load_config_rejects_unknown_category(tmp_path):
    f = tmp_path / "l.json"; f.write_text(json.dumps({"prompts": {"x": {"category": "spaceship", "name": "X"}}}))
    with pytest.raises(LookupError):
        dp.load_config(f)
    f.write_text(json.dumps({"prompts": {}}))
    with pytest.raises(LookupError):
        dp.load_config(f)


# ---- end to end through the extractor with synthetic models ----
class FakeDet:
    def detect(self, img, prompts):
        return [{"prompt": "shirt", "score": 0.91, "box": (80, 90, 176, 190)}, {"prompt": "trousers", "score": 0.84, "box": (90, 190, 166, 310)},
                {"prompt": "blazer", "score": 0.1, "box": (0, 0, 5, 5)}]


class FakeSeg:
    def mask(self, img, box):
        m = np.zeros((img.size[1], img.size[0]), bool); x1, y1, x2, y2 = (int(v) for v in box); m[y1:y2, x1:x2] = True; return m


@pytest.fixture
def detector(tmp_path, monkeypatch):
    monkeypatch.setenv("OFTLY_DATA", str(tmp_path)); db._ready.clear()
    monkeypatch.delenv("OFTLY_SEGMENTER_MODEL", raising=False)
    (tmp_path / "l.json").write_text(json.dumps({"prompts": PROMPTS}))
    monkeypatch.setenv("OFTLY_DETECTOR", "fake"); monkeypatch.setenv("OFTLY_DETECTOR_LABELS", str(tmp_path / "l.json"))
    monkeypatch.setattr(detector_models, "build", lambda kind: (FakeDet(), FakeSeg(), "fake-det+fake-seg"))
    dp.reset_cache(); ox.reset_cache()
    tok = config.set_user(uuid.uuid4().hex)
    yield tmp_path
    config._uid.reset(tok); dp.reset_cache(); ox.reset_cache()


def person():
    im = Image.new("RGB", (256, 384), (255, 255, 255)); d = ImageDraw.Draw(im)
    d.rectangle((80, 90, 176, 190), fill=(200, 30, 30)); d.rectangle((90, 190, 166, 310), fill=(20, 30, 120))
    b = io.BytesIO(); im.save(b, "PNG"); return b.getvalue()


def test_detector_path_produces_cutouts_and_boxes(detector):
    st = ox.status()
    assert st["available"] and st["engine"] == "detector+segmenter" and st["evaluation"] is None        # no report -> no accuracy claim
    cands, _st, err = ox.analyse(person())
    assert err == "" and sorted(c["category"] for c in cands) == ["pants", "shirts"]
    assert all(c["rgba"].mode == "RGBA" and c["box_frac"] for c in cands)
    s = next(c for c in cands if c["category"] == "shirts"); assert s["confidence"] == 0.91 and 0.28 < s["box_frac"][0] < 0.33


def test_detector_path_stages_drafts_without_saving(detector):
    r = ox.extract_photo(person(), "p.png", stage=True)
    assert r["status"] == "staged" and len(r["items"]) == 2
    with db.conn() as c:
        assert service.load_items(c) == []


def test_detector_misconfiguration_is_reported_not_faked(tmp_path, monkeypatch):
    monkeypatch.setenv("OFTLY_DATA", str(tmp_path)); monkeypatch.setenv("OFTLY_DETECTOR", "grounding_dino_sam2")
    monkeypatch.setenv("OFTLY_DETECTOR_LABELS", str(tmp_path / "missing.json")); monkeypatch.delenv("OFTLY_SEGMENTER_MODEL", raising=False)
    dp.reset_cache(); ox.reset_cache()
    st = ox.status()
    assert st["available"] is False and "OFTLY_DETECTOR_LABELS" in st["reason"] and st["engine"] == "none"
    cands, _s, err = ox.analyse(person())
    assert cands == [] and err
    dp.reset_cache()


def test_real_bindings_refuse_without_local_weights(monkeypatch):
    for k in ("OFTLY_GDINO_DIR", "OFTLY_SAM2_CHECKPOINT", "OFTLY_SAM2_CONFIG"):
        monkeypatch.delenv(k, raising=False)
    with pytest.raises(LookupError):
        detector_models.build("grounding_dino_sam2")
    with pytest.raises(LookupError):
        detector_models.build("something_else")


# ---- metrics (hand-computed) ----
def box(x): return [x, 0.0, x + 0.2, 0.2]


def test_matching_and_prf():
    gt = [{"category": "shirts", "box": box(0.0)}, {"category": "pants", "box": box(0.5)}]
    pred = [{"category": "shirts", "box": box(0.01), "confidence": 0.9}, {"category": "shirts", "box": box(0.6), "confidence": 0.8}]   # 1 TP, 1 FP; pants missed
    res, missed = recog_eval.match_image(gt, pred)
    assert res == [(0, True), (1, False)] and missed == ["pants"]
    rep = recog_eval.evaluate([{"file": "a", "gt": gt, "pred": pred}])
    assert rep["per_category"]["shirts"]["precision"] == 0.5 and rep["per_category"]["shirts"]["recall"] == 1.0
    assert rep["per_category"]["pants"]["recall"] == 0.0 and rep["per_category"]["pants"]["precision"] is None
    assert rep["micro"]["tp"] == 1 and rep["micro"]["fp"] == 1 and rep["micro"]["fn"] == 1 and rep["image_exact_match"] == 0.0


def test_wrong_category_is_not_a_match_even_with_perfect_box():
    res, missed = recog_eval.match_image([{"category": "shirts", "box": box(0)}], [{"category": "jackets", "box": box(0), "confidence": 1}])
    assert res == [(0, False)] and missed == ["shirts"]


def test_calibration_perfect_and_overconfident():
    assert recog_eval.calibration([(0.9, True)] * 9 + [(0.9, False)])["ece"] == 0.0
    assert recog_eval.calibration([(0.95, True), (0.95, False)])["ece"] == 0.45
    assert recog_eval.calibration([])["ece"] is None


# ---- claims gate ----
def write_report(path, n_img=150, n_gt=400, macro=0.85, ece=0.05, support=50, provider="p1"):
    path.write_text(json.dumps({"meta": {"provider": provider, "dataset_sha256": "abc", "date": "2026-12-04"},
                                "report": {"images": n_img, "ground_truth_garments": n_gt, "macro_f1": macro, "calibration": {"ece": ece},
                                           "per_category": {"shirts": {"support": support, "f1": macro}}}}))


def test_claims_gate(tmp_path, monkeypatch):
    f = tmp_path / "r.json"; monkeypatch.setenv("OFTLY_RECOGNITION_EVAL_REPORT", str(f))
    assert recog_claims.summary() is None                                              # no file
    write_report(f); s = recog_claims.summary("p1"); assert s["claims_allowed"] is True
    assert recog_claims.summary("another-model") is None                               # measured a different model
    for kw in ({"n_img": 20}, {"n_gt": 50}, {"macro": 0.6}, {"ece": 0.4}, {"support": 5}):
        write_report(f, **kw); r = recog_claims.summary("p1"); assert r["measured"] and r["claims_allowed"] is False, kw
    f.write_text("{not json"); assert recog_claims.summary() is None
    f.write_text(json.dumps({"meta": {}, "report": {}})); assert recog_claims.summary() is None


# ---- Gemini safeguards ----
OK_ENV = {"OFTLY_ALLOW_THIRD_PARTY_AI_DEV": "1", "GEMINI_API_KEY": "k", "OFTLY_GEMINI_MODEL": "m"}


def test_gemini_refusals():
    gemini_dev.check_allowed(OK_ENV)
    for bad in ({**OK_ENV, "RENDER": "true"}, {**OK_ENV, "OFTLY_ALLOW_THIRD_PARTY_AI_DEV": "0"}, {k: v for k, v in OK_ENV.items() if k != "GEMINI_API_KEY"},
                {k: v for k, v in OK_ENV.items() if k != "OFTLY_GEMINI_MODEL"}):
        with pytest.raises(gemini_dev.GeminiDevRefused):
            gemini_dev.check_allowed(bad)


def test_gemini_sanitise_strips_metadata_and_caps_size():
    im = Image.new("RGB", (3000, 2000), (10, 20, 30)); ex = Image.Exif(); ex[0x010F] = "Cam"; ex[0x8825] = {1: "N"}
    b = io.BytesIO(); im.save(b, "JPEG", exif=ex); assert b"Cam" in b.getvalue()
    out = gemini_dev.sanitise(b.getvalue()); o = Image.open(io.BytesIO(out))
    assert max(o.size) == 1024 and not o.getexif() and b"Cam" not in out and b"Exif" not in out


def test_gemini_describe_sends_key_in_header_only_and_refuses_without_flags(monkeypatch):
    for k, v in OK_ENV.items():
        monkeypatch.setenv(k, v)
    for m in config.HOSTED_ENV_MARKERS:
        monkeypatch.delenv(m, raising=False)
    seen = {}

    class R:
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def read(self): return json.dumps({"candidates": [{"content": {"parts": [{"text": '[{"name":"shirt"}]'}]}}]}).encode()

    def opener(req, timeout):
        seen["h"] = dict(req.header_items()); seen["body"] = req.data; seen["url"] = req.full_url; return R()
    b = io.BytesIO(); Image.new("RGB", (64, 64)).save(b, "PNG")
    assert gemini_dev.describe(b.getvalue(), opener=opener) == [{"name": "shirt"}]
    assert seen["h"]["X-goog-api-key"] == "k" and b"k" != seen["body"] and b'"k"' not in seen["body"] and "key=" not in seen["url"] and "/models/m:generateContent" in seen["url"]
    monkeypatch.delenv("OFTLY_ALLOW_THIRD_PARTY_AI_DEV")
    with pytest.raises(gemini_dev.GeminiDevRefused):
        gemini_dev.describe(b.getvalue(), opener=opener)


def test_gemini_is_not_reachable_from_the_product_or_the_app():
    for p in (ROOT / "backend" / "app").glob("*.py"):
        if p.name != "gemini_dev.py":
            assert "gemini" not in p.read_text().lower(), f"{p.name} must not reference Gemini"
    ios = "\n".join(p.read_text() for p in (ROOT / "ios").rglob("*") if p.suffix in {".swift", ".yml", ".plist", ".xcconfig"})
    assert not re.search(r"gemini|generativelanguage|GEMINI_API_KEY|AIza[0-9A-Za-z_-]{20,}", ios, re.I)
    assert not re.search(r"AIza[0-9A-Za-z_-]{30,}", "\n".join(p.read_text() for p in (ROOT / "frontend").glob("*.js")))


def test_macro_f1_counts_a_category_that_was_never_detected():
    gt = [{"category": "shirts", "box": box(0.0)}, {"category": "pants", "box": box(0.5)}]
    rep = recog_eval.evaluate([{"file": "a", "gt": gt, "pred": [{"category": "shirts", "box": box(0.0), "confidence": .9}]}])
    assert rep["per_category"]["pants"]["f1"] == 0.0 and rep["macro_f1"] == 0.5          # not 1.0: the missed category drags it down
