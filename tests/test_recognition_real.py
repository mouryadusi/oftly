"""REAL-MODEL integration: loads the actual Grounding DINO + SAM 2 weights and runs real photographs through the full extraction pipeline.
Skipped (with the reason shown) unless OFTLY_REAL_MODEL_DIR points at weights fetched by scripts/fetch_models.py and tests/fixtures/real_photos has photos +
expected.json. A skip is NOT a pass: nothing here has executed in the build sandbox (no torch, no weights, no photographs)."""
import json
import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
import handler_harness  # noqa: E402
handler_harness.install()

ROOT = Path(__file__).resolve().parent.parent
PHOTOS = Path(__file__).parent / "fixtures" / "real_photos"
MODELS = os.environ.get("OFTLY_REAL_MODEL_DIR", "")


def _why():
    if not MODELS or not Path(MODELS).is_dir(): return "OFTLY_REAL_MODEL_DIR is not set to a directory of fetched weights"
    try:
        import torch, transformers  # noqa: F401
    except ImportError as e: return f"{e.name} is not installed"
    if not (PHOTOS / "expected.json").is_file(): return "no labelled real photographs in tests/fixtures/real_photos"
    return ""


pytestmark = pytest.mark.skipif(bool(_why()), reason=_why() or "ready")


@pytest.fixture(scope="module")
def pipeline():
    sys.path.insert(0, str(ROOT / "scripts"))
    import fetch_models
    man = json.loads(fetch_models.MANIFEST.read_text())
    assert fetch_models.verify(MODELS, man) == [], "weights are not the pinned, verified files"
    os.environ.update(OFTLY_DETECTOR="grounding_dino_sam2", OFTLY_DETECTOR_LABELS=str(ROOT / "deploy/recognition/detector_labels.json"),
                      OFTLY_GDINO_DIR=f"{MODELS}/grounding-dino-tiny", OFTLY_SAM2_CHECKPOINT=f"{MODELS}/sam2.1-hiera-tiny/sam2.1_hiera_tiny.pt",
                      OFTLY_SAM2_CONFIG="configs/sam2.1/sam2.1_hiera_t.yaml", HF_HUB_OFFLINE="1")
    from app import detector_provider, outfit_extract
    detector_provider.reset_cache(); outfit_extract.reset_cache()
    assert detector_provider.configured(), detector_provider.error()
    return outfit_extract


def _cases():
    return list(json.loads((PHOTOS / "expected.json").read_text()).items()) if (PHOTOS / "expected.json").is_file() else []


@pytest.mark.parametrize("name,want", _cases())
def test_real_photo_yields_expected_categories_with_attributes(pipeline, name, want):
    cands, stages, err = pipeline.analyse((PHOTOS / name).read_bytes())
    assert not err, err
    got = {c["category"] for c in cands if not c.get("rejected")}
    missing = set(want["categories"]) - got
    assert not missing, f"{name}: not found {sorted(missing)}; got {sorted(got)}"
    for c in cands:
        if c.get("rejected"): continue
        assert 0 <= c["confidence"] <= 1 and c["box_frac"] and "rgba" in c
        assert "brand" not in c and "material" not in c                    # never invented
