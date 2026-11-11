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
