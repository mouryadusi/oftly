"""Deployment inputs for recognition: the shipped labels file, the weight manifest and the verify-or-fail-closed download script.
Synthetic detector: proves the mapping and the integrity gate. It does NOT prove that Grounding DINO or SAM 2 recognise anything (no weights were run)."""
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).parent))
import handler_harness  # noqa: E402
handler_harness.install()
from app import detector_provider as dp, recognise  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import fetch_models  # noqa: E402

LABELS = ROOT / "deploy" / "recognition" / "detector_labels.json"


def test_shipped_labels_file_loads_and_every_category_is_valid():
    cfg = dp.load_config(LABELS)
    assert len(cfg["prompts"]) >= 20
    assert all(v["category"] in recognise.VALID for v in cfg["prompts"].values())


def test_labels_cover_the_requested_garment_and_accessory_families():
    cats = {v["category"] for v in dp.load_config(LABELS)["prompts"].values()}
    for need in ("shirts", "tshirts", "pants", "jeans_shorts", "dresses", "jackets", "coats", "skirts", "bags", "watches", "belts", "sunglasses", "accessories", "jewelry"):
        assert need in cats, need
    assert cats & {"sneakers", "boots", "sandals", "heels", "formal_shoes", "shoes"}


def test_a_synthetic_detector_through_the_shipped_labels_gives_one_item_per_region():
    cfg = dp.load_config(LABELS)

    class Det:
        def detect(self, img, prompts):
            assert prompts == list(cfg["prompts"])
            return [{"prompt": "shirt", "score": 0.9, "box": (10, 10, 60, 60)}, {"prompt": "blouse", "score": 0.5, "box": (10, 10, 60, 60)},      # same region: one garment
                    {"prompt": "jeans", "score": 0.8, "box": (10, 70, 60, 120)}, {"prompt": "wristwatch", "score": 0.7, "box": (0, 0, 8, 8)},
                    {"prompt": "unicorn", "score": 0.99, "box": (0, 0, 5, 5)}]                                                                   # not one of ours: ignored

    class Seg:
        def mask(self, img, box):
            m = np.zeros((img.size[1], img.size[0]), bool); m[int(box[1]):int(box[3]), int(box[0]):int(box[2])] = True; return m

    found = dp.Provider(Det(), Seg(), cfg, "synthetic").find(Image.new("RGB", (128, 128), "white"))
    cats = sorted(c["category"] for c, _ in found)
    assert cats == ["pants", "shirts", "watches"], cats
    assert all(0 <= c["confidence"] <= 1 for c, _ in found)


def test_manifest_is_valid_and_names_only_apache_sources():
    m = json.loads((ROOT / "deploy" / "recognition" / "models.json").read_text())
    assert {x["id"] for x in m["models"]} == {"grounding-dino-tiny", "sam2.1-hiera-tiny"}
    assert all(x["licence"] == "Apache-2.0" for x in m["models"])


def _make(tmp_path):
    man = {"models": [{"id": "a", "dest": "a"}], "sha256": {}}
    d = tmp_path / "a"; d.mkdir(); (d / "w.bin").write_bytes(b"weights"); return man


def test_verify_fails_closed_without_a_pin_and_passes_with_the_right_one(tmp_path):
    man = _make(tmp_path)
    assert fetch_models.verify(tmp_path, man)                                     # nothing pinned: NOT verified
    man["sha256"] = {"a/w.bin": fetch_models.sha256_file(tmp_path / "a" / "w.bin")}
    assert fetch_models.verify(tmp_path, man) == []


def test_verify_detects_a_changed_or_missing_file(tmp_path):
    man = _make(tmp_path); man["sha256"] = {"a/w.bin": fetch_models.sha256_file(tmp_path / "a" / "w.bin")}
    (tmp_path / "a" / "w.bin").write_bytes(b"tampered")
    assert any("does not match" in p for p in fetch_models.verify(tmp_path, man))
    (tmp_path / "a" / "w.bin").unlink()
    assert any("no files" in p for p in fetch_models.verify(tmp_path, man))


def test_dockerfile_loads_weights_offline_and_never_bakes_in_keys():
    t = (ROOT / "Dockerfile.recognition").read_text()
    assert "HF_HUB_OFFLINE=1" in t and "fetch_models.py --dest /models --verify" in t
    assert not any(w in t.lower() for w in ("api_key", "secret", "token="))
