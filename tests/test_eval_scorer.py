"""Checks the ARITHMETIC and the provenance rules of scripts/eval_real_photos.py with hand-built predictions. This is NOT a recognition test."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import eval_real_photos as E  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
GOOD = {"id": "a1", "file": "a1.jpg", "kind": "upload", "source_url": "https://example.org/p/1", "attribution": "Someone, CC BY 4.0", "licence": "cc-by",
        "garments": [{"category": "shirts", "colour": "white", "pattern": "solid"}, {"category": "pants", "colour": "navy"}], "not_visible": ["shoes"]}


def test_shipped_manifest_is_empty_not_invented():
    m = json.loads((ROOT / "evaluation" / "manifest.json").read_text())
    assert m["images"] == [] and E.validate_manifest(m) == []


def test_manifest_rejects_unlicensed_or_unattributed_images():
    assert E.validate_manifest({"images": [GOOD]}) == []
    bad = dict(GOOD, licence="all-rights-reserved"); assert any("licence" in e for e in E.validate_manifest({"images": [bad]}))
    assert any("source_url" in e for e in E.validate_manifest({"images": [dict(GOOD, source_url="http://x")]}))
    assert any("consent" in e for e in E.validate_manifest({"images": [dict(GOOD, people_visible=True)]}))
    assert any("duplicate" in e for e in E.validate_manifest({"images": [GOOD, GOOD]}))
    assert any("kind" in e for e in E.validate_manifest({"images": [dict(GOOD, kind="mock")]}))


def test_scoring_counts_hits_misses_false_positives_and_invented_shoes():
    s = E.score_photo(GOOD, [{"category": "shirts", "primary_color": "white", "pattern": "solid", "confidence": .9}, {"category": "sneakers", "primary_color": "black", "confidence": .5}])
    assert (s["tp"], s["fp"], s["fn"]) == (1, 1, 1)
    assert s["missed_categories"] == ["pants"] and s["false_positive_categories"] == ["sneakers"] and s["invented_not_visible"] == ["sneakers"]
    assert s["pairs"][0]["colour_ok"] is True and s["pairs"][0]["pattern_ok"] is True


def test_aggregate_reports_precision_recall_percentiles_and_failures():
    a = E.score_photo(GOOD, [{"category": "shirts", "primary_color": "grey", "pattern": "solid", "confidence": .8}, {"category": "pants", "primary_color": "navy", "confidence": .7}])
    r = E.aggregate([a], [1000, 2000, 3000, 9000], failures=1, total=5)
    assert r["garment_precision_pct"] == 100.0 and r["garment_recall_pct"] == 100.0 and r["colour_accuracy_pct"] == 50.0
    assert r["processing_failure_rate_pct"] == 20.0 and r["latency_ms"]["p50"] == 3000 and r["latency_ms"]["p95"] == 9000


def test_run_refuses_without_the_real_model():
    import subprocess
    p = ROOT / "evaluation" / "_tmp_manifest_test.json"
    p.write_text(json.dumps({"images": [GOOD]}))
    try:
        r = subprocess.run([sys.executable, str(ROOT / "scripts" / "eval_real_photos.py"), "run", str(p), "--images", "/nonexistent", "--out", "/tmp/oftly_eval_refuse"], capture_output=True, text=True, env={"PYTHONPATH": "/tmp/stubs2", "PATH": "/usr/bin:/bin"})
    finally:
        p.unlink(missing_ok=True)
    assert r.returncode != 0 and "REFUSING TO RUN" in (r.stderr + r.stdout)


def test_unannotated_entry_is_reported_not_crashed():
    errs = E.validate_manifest({"images": [dict(GOOD, garments=None)]})
    assert any("garments annotation missing" in e for e in errs)


def test_photo_page_image_address_is_read_from_the_page_itself():
    import fetch_eval_photos as F
    html = '<head><meta property="og:image" content="https://images.pexels.com/photos/1/pexels-photo-1.jpeg?auto=compress&amp;w=1200"></head>'
    assert F.image_url(html) == "https://images.pexels.com/photos/1/pexels-photo-1.jpeg"
    assert F.image_url('<meta property="og:image" content="https://evil.example/x.jpg">') is None and F.image_url("<html></html>") is None


def test_draft_manifest_has_hashes_but_invents_nothing(tmp_path):
    from PIL import Image
    import build_eval_manifest as B
    Image.new("RGB", (30, 20), (200, 10, 10)).save(tmp_path / "b.jpg"); Image.new("RGB", (8, 9)).save(tmp_path / "a.png")
    m = B.build(tmp_path)
    assert [i["id"] for i in m["images"]] == ["p01", "p02"] and [i["file"] for i in m["images"]] == ["a.png", "b.jpg"]
    i = m["images"][1]
    assert len(i["sha256"]) == 64 and (i["width"], i["height"]) == (30, 20)
    assert i["source_url"] is None and i["downloaded_on"] is None and i["garments"] is None and i["licence"] is None
    assert E.validate_manifest(m)                      # a draft can never pass validation


def test_manifest_skeleton_matches_by_photo_number_and_never_invents(tmp_path):
    import build_pexels_manifest as B
    prov = {"images": [{"id": "pexels-7841687", "source_url": "https://www.pexels.com/photo/x-7841687/", "photographer": "P", "licence_url": "u", "licence_evidence": "e"}, {"id": "pexels-1234567", "source_url": "https://www.pexels.com/photo/y-1234567/", "photographer": "Q", "licence_url": "u", "licence_evidence": "e"}]}
    (tmp_path / "pexels-p-7841687.jpg").write_bytes(b"abc"); (tmp_path / "random.jpg").write_bytes(b"x")
    m, un, miss = B.build(tmp_path, prov)
    e = m["images"][0]
    assert e["id"] == "pexels-7841687" and len(e["sha256"]) == 64 and e["garments"] is None and e["consent_documented"] is False
    assert un == ["random.jpg"] and miss == ["1234567"] and e["downloaded_on_basis"].startswith("file modification time")


def test_draft_annotations_use_valid_categories_and_flag_the_duplicate():
    import sys as _s
    _s.path.insert(0, str(ROOT / "backend"))
    from app import recognise
    d = json.loads((ROOT / "evaluation" / "annotations_draft.json").read_text())["images"]
    assert len(d) == 19 and sum(1 for a in d if a.get("garments")) == 18
    assert [a["annotation_id"] for a in d if a.get("duplicate_of")] == ["a10"]
    for a in d:
        for g in a.get("garments") or []:
            assert g["category"] in recognise.VALID and g["confidence"] in ("high", "medium", "low")
        assert set(a.get("not_visible") or []) <= {"top", "bottom", "shoes", "outer", "accessory"}


def test_photo_matches_its_annotation_after_resizing_but_not_a_different_photo():
    from PIL import Image, ImageDraw
    import build_pexels_manifest as B
    im = Image.new("RGB", (400, 600), (230, 230, 230)); d = ImageDraw.Draw(im); d.rectangle((50, 80, 200, 400), fill=(10, 10, 10)); d.ellipse((220, 300, 380, 560), fill=(200, 40, 40))
    other = Image.new("RGB", (400, 600), (20, 20, 20)); ImageDraw.Draw(other).rectangle((300, 10, 390, 200), fill=(240, 240, 240))
    ann = [{"annotation_id": "x", "dhash": B.dhash(im.resize((200, 300))), "garments": [{"category": "pants"}]}]
    assert B.match_annotation(B.dhash(im), ann)[1]["annotation_id"] == "x"
    assert B.match_annotation(B.dhash(other), ann) is None
