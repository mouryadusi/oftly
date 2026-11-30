"""Recognition PLUMBING tests. They use a synthetic ONNX model (tests/onnx_synth.py) that classifies by colour, so they prove preprocessing (EXIF, crop,
normalisation), ONNX inference, softmax, label mapping, confidence threshold, failure handling and the upload hand-off. They do NOT measure clothing-recognition
accuracy: OFTLY ships no clothing model and none was evaluated."""
import io
import json
import sys
from pathlib import Path

import pytest
from PIL import Image

sys.path.insert(0, str(Path(__file__).parent))
import handler_harness  # noqa: E402
handler_harness.install()
pytest.importorskip("onnxruntime")
pytest.importorskip("numpy")
import onnx_synth  # noqa: E402
from app import images, recognise  # noqa: E402

LABELS = {"labels": ["t-shirt", "trouser", "watch", "unknown"], "map": {"t-shirt": "tshirts", "trouser": "pants", "watch": "watches"},
          "size": 8, "mean": [0.5, 0.5, 0.5], "std": [0.5, 0.5, 0.5], "min_confidence": 0.6}


def jpg(rgb, size=(40, 30)):
    b = io.BytesIO(); Image.new("RGB", size, rgb).save(b, "JPEG"); return b.getvalue()


@pytest.fixture
def model(tmp_path, monkeypatch):
    (tmp_path / "m.onnx").write_bytes(onnx_synth.build()); (tmp_path / "l.json").write_text(json.dumps(LABELS))
    monkeypatch.setenv("OFTLY_RECOGNISER_MODEL", str(tmp_path / "m.onnx")); monkeypatch.setenv("OFTLY_RECOGNISER_LABELS", str(tmp_path / "l.json"))
    recognise.reset_cache(); yield tmp_path; recognise.reset_cache()


def test_unconfigured_is_honest_and_harmless(monkeypatch):
    monkeypatch.delenv("OFTLY_RECOGNISER_MODEL", raising=False); monkeypatch.delenv("OFTLY_RECOGNISER_LABELS", raising=False); recognise.reset_cache()
    s = recognise.status()
    assert s["available"] is False and "No recognition model" in s["reason"]
    r = recognise.classify(jpg((200, 10, 10)))
    assert r["available"] is False and r["suggestion"] is None and r["candidates"] == []


def test_inference_maps_labels_to_categories(model):
    assert recognise.status()["available"] is True
    for rgb, cat in (((220, 20, 20), "tshirts"), ((20, 20, 220), "pants"), ((20, 220, 20), "watches")):
        r = recognise.classify(jpg(rgb))
        assert r["suggestion"]["category"] == cat and r["suggestion"]["confidence"] > .9, r
        assert abs(sum(c["confidence"] for c in recognise.classify(jpg(rgb), top=4)["candidates"]) - 1) < .01


def test_uncertain_photos_give_candidates_but_no_suggestion(model):
    r = recognise.classify(jpg((128, 128, 128)))
    assert r["available"] and r["suggestion"] is None and len(r["candidates"]) == 3        # grey: all labels equally likely, below the threshold


def test_preprocess_respects_exif_orientation(model):
    im = Image.new("RGB", (20, 10)); im.paste((255, 0, 0), (0, 0, 10, 10)); im.paste((0, 0, 255), (10, 0, 20, 10))   # left red, right blue
    ex = Image.Exif(); ex[274] = 6                                                                                  # "rotate 90 clockwise to display"
    b = io.BytesIO(); im.save(b, "JPEG", quality=100, exif=ex)
    a = recognise.preprocess(b.getvalue(), size=8, mean=(0, 0, 0), std=(1, 1, 1))
    assert a.shape == (1, 3, 8, 8)
    top, bottom = a[0, :, 1, 4], a[0, :, 6, 4]                       # after the transpose, red is on the right... check the two halves differ in the vertical direction
    assert abs(top[0] - bottom[0]) > .5 and abs(top[2] - bottom[2]) > .5


def test_failures_never_raise(model, tmp_path, monkeypatch):
    r = recognise.classify(b"not an image")
    assert r["available"] and r["suggestion"] is None and "failed" in r["reason"].lower()
    bad = dict(LABELS, map={"t-shirt": "spaceship"}); (tmp_path / "l.json").write_text(json.dumps(bad)); recognise.reset_cache()
    s = recognise.status(); assert not s["available"] and "invalid" in s["reason"].lower()
    (tmp_path / "l.json").write_text(json.dumps(LABELS)); (tmp_path / "m.onnx").write_bytes(b"garbage"); recognise.reset_cache()
    s = recognise.status(); assert not s["available"] and "could not be loaded" in s["reason"]


def test_heic_is_rejected_with_a_helpful_message():
    with pytest.raises(images.UploadError) as e:
        images.save_upload(b"\x00\x00\x00\x18ftypheic" + b"\x00" * 64)
    assert e.value.status == 415 and "JPEG" in str(e.value)


def test_eval_tool_reports_accuracy_abstention_and_confusions(model, tmp_path, capsys):
    """The evaluation script's arithmetic, on the synthetic colour model. It proves the tool, not any real model's accuracy."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("eval_recognition", Path(__file__).resolve().parent.parent / "scripts" / "eval_recognition.py")
    ev = importlib.util.module_from_spec(spec); spec.loader.exec_module(ev)
    root = tmp_path / "photos"
    for cat, rgb, n in (("tshirts", (230, 20, 20), 3), ("pants", (20, 20, 230), 3), ("watches", (20, 230, 20), 2)):    # red -> t-shirt, blue -> trouser, green -> watch
        (root / cat).mkdir(parents=True)
        for k in range(n):
            (root / cat / f"{k}.jpg").write_bytes(jpg(rgb))
    (root / "pants" / "wrong.jpg").write_bytes(jpg((230, 20, 20)))                  # a red photo labelled pants: a deliberate confusion
    (root / "shirts").mkdir(); (root / "shirts" / "grey.jpg").write_bytes(jpg((120, 120, 120)))    # neutral: the model abstains
    s = ev.summarise(ev.evaluate(root))
    assert s["photos"] == 10 and s["abstained"] == 1 and s["answered"] == 9
    assert s["top1_of_answered"] == round(8 / 9, 3)
    assert s["top_confusions"] == [{"true": "pants", "predicted": "tshirts", "count": 1}]
    assert s["per_category"]["tshirts"]["precision"] == round(3 / 4, 3) and s["per_category"]["tshirts"]["recall"] == 1.0
    assert ev.main([str(root), "--min-top1", "0.95"]) == 1                          # below a strict bar: refuses to approve
    assert ev.main([str(root), "--min-top1", "0.5", "--max-abstain", "0.5"]) == 0
    assert ev.main([str(tmp_path / "missing")]) == 2


# ---- zero-shot (CLIP / SigLIP style) mode: image encoder ONNX + precomputed text embeddings -------------------------------------------------------
# The synthetic "encoder" is the colour model above, read as a 4-number embedding; the text embeddings are one-hot. This proves the zero-shot MATH
# (normalise, cosine, scaled softmax, margin, attribute groups, validation). It says nothing about how well any real fashion model recognises clothing.
ZS = {"mode": "zero_shot", "text_embeddings": "t.json", "labels": ["t-shirt", "trouser", "watch", "unknown"], "map": {"t-shirt": "tshirts", "trouser": "pants", "watch": "watches"},
      "size": 8, "mean": [0.5, 0.5, 0.5], "std": [0.5, 0.5, 0.5], "logit_scale": 100, "min_confidence": 0.6, "min_margin": 0.2,
      "attributes": {"sleeve": {"min_confidence": 0.7}}}
TXT = {"category": {"t-shirt": [1, 0, 0, 0], "trouser": [0, 1, 0, 0], "watch": [0, 0, 1, 0], "unknown": [0, 0, 0, 1]},
       "sleeve": {"short": [1, 0, 0, 0], "long": [0, 1, 0, 0]}}


@pytest.fixture
def zs(tmp_path, monkeypatch):
    (tmp_path / "m.onnx").write_bytes(onnx_synth.build()); (tmp_path / "l.json").write_text(json.dumps(ZS)); (tmp_path / "t.json").write_text(json.dumps(TXT))
    monkeypatch.setenv("OFTLY_RECOGNISER_MODEL", str(tmp_path / "m.onnx")); monkeypatch.setenv("OFTLY_RECOGNISER_LABELS", str(tmp_path / "l.json"))
    recognise.reset_cache(); yield tmp_path; recognise.reset_cache()


def test_zero_shot_ranks_by_cosine_and_returns_attributes(zs):
    assert recognise.status()["available"] is True
    for rgb, cat in (((220, 20, 20), "tshirts"), ((20, 20, 220), "pants"), ((20, 220, 20), "watches")):
        r = recognise.classify(jpg(rgb))
        assert r["suggestion"]["category"] == cat and r["suggestion"]["confidence"] > .9, r
    red = recognise.classify(jpg((220, 20, 20)))
    assert red["attributes"] == [{"name": "sleeve", "label": "short", "confidence": red["attributes"][0]["confidence"]}] and red["attributes"][0]["confidence"] > .9
    assert recognise.classify(jpg((20, 20, 220)))["attributes"][0]["label"] == "long"


def test_zero_shot_uncertain_gives_no_suggestion_and_no_attributes(zs):
    r = recognise.classify(jpg((128, 128, 128)))                    # zero embedding: every label equally likely
    assert r["available"] and r["suggestion"] is None and r["attributes"] == []


def test_zero_shot_margin_rule_blocks_close_calls(zs, monkeypatch):
    cfg = dict(ZS, min_confidence=0.0, min_margin=0.99)
    (zs / "l.json").write_text(json.dumps(cfg)); recognise.reset_cache()
    r = recognise.classify(jpg((220, 20, 20)))
    assert r["suggestion"] is None or r["candidates"][0]["confidence"] - r["candidates"][1]["confidence"] >= 0.99


@pytest.mark.parametrize("bad", ["missing", "mismatch", "zero"])
def test_zero_shot_bad_text_files_disable_recognition_safely(zs, bad):
    if bad == "missing": (zs / "t.json").unlink()
    elif bad == "mismatch": (zs / "t.json").write_text(json.dumps({"category": {"t-shirt": [1, 0, 0, 0]}}))
    else: (zs / "t.json").write_text(json.dumps({"category": {k: [0, 0, 0, 0] for k in ZS["labels"]}}))
    recognise.reset_cache()
    s = recognise.status()
    assert s["available"] is False and s["reason"]
    assert recognise.classify(jpg((220, 20, 20)))["suggestion"] is None          # uploads keep working


def test_squash_resize_keeps_the_whole_image_unlike_centre_crop():
    im = Image.new("RGB", (30, 10), (0, 0, 255)); im.paste((255, 0, 0), (0, 0, 5, 10))   # a red strip at the far left edge
    b = io.BytesIO(); im.save(b, "PNG")
    crop = recognise.preprocess(b.getvalue(), size=10, mean=(0, 0, 0), std=(1, 1, 1))
    squash = recognise.preprocess(b.getvalue(), size=10, mean=(0, 0, 0), std=(1, 1, 1), resize="squash")
    assert crop[0, 0].max() < 0.01                   # centre crop lost the red edge entirely
    assert squash[0, 0].max() > 0.5                  # squash kept it


def test_recogniser_categories_match_the_server_and_the_export_tool():
    import importlib.util
    from app import db
    seeded = {c[0] if isinstance(c, (tuple, list)) else c["id"] for c in db.DEFAULT_CATEGORIES}
    assert recognise.VALID <= seeded, recognise.VALID - seeded           # a suggestion can never name a category that does not exist
    spec = importlib.util.spec_from_file_location("export_tool", Path(__file__).parent.parent / "scripts" / "export_fashion_siglip.py")
    mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
    assert set(mod.CATEGORIES) <= recognise.VALID, set(mod.CATEGORIES) - recognise.VALID
    assert set(mod.NON_GARMENT).isdisjoint(mod.CATEGORIES) and all(k.startswith("not_clothing") for k in mod.NON_GARMENT)   # abstention labels can never become a category


def test_label_that_maps_to_nothing_can_never_become_a_suggestion(zs):
    cfg = dict(ZS, labels=ZS["labels"], map={"t-shirt": "tshirts"})        # trouser and watch now name no OFTLY category
    (zs / "l.json").write_text(json.dumps(cfg)); recognise.reset_cache()
    r = recognise.classify(jpg((20, 20, 220)))                              # the trouser colour wins, but it maps to nothing
    assert r["suggestion"] is None and r["candidates"][0]["category"] is None
