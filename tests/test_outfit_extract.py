"""Outfit Extractor plumbing with a SYNTHETIC segmenter (nearest-prototype-colour 1x1 conv). Real SQLite, real Pillow, real onnxruntime session.
This proves mask -> RGBA cut-out -> validation -> dedupe -> DB persistence. It does NOT prove that any real model recognises real clothing."""
import io
import json
import sys
import uuid
from pathlib import Path

import pytest
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).parent))
import handler_harness  # noqa: E402
handler_harness.install()
import onnx_synth  # noqa: E402
from app import config, db, outfit_extract as extract, service  # noqa: E402

PROTO = {"background": (1, 1, 1), "face": (1, .8, .6), "shirt": (1, 0, 0), "pants": (0, 0, 1), "shoe": (0, 1, 0), "watch": (0, 0, 0), "bag": (1, 1, 0), "glasses": (0, .5, .5)}
LABELS = list(PROTO)
RGB = {k: tuple(round(v * 255) for v in p) for k, p in PROTO.items()}
CFG = {"labels": LABELS, "size": 64, "min_area_frac": 0.002,
       "groups": {"shirt": {"key": "top", "category": "tshirts", "name": "Shirt"}, "pants": {"key": "pants", "category": "pants", "name": "Trousers"},
                  "shoe": {"key": "shoes", "category": "shoes", "name": "Shoes"}, "watch": {"key": "watch", "category": "watches", "name": "Watch"},
                  "bag": {"key": "bag", "category": "bags", "name": "Handbag"}, "glasses": {"key": "glasses", "category": "sunglasses", "name": "Sunglasses"}}}


@pytest.fixture
def acct(tmp_path, monkeypatch):
    monkeypatch.setenv("OFTLY_DATA", str(tmp_path)); db._ready.clear()
    (tmp_path / "m.onnx").write_bytes(onnx_synth.build_seg([PROTO[k] for k in LABELS], size=64))
    (tmp_path / "l.json").write_text(json.dumps(CFG))
    monkeypatch.setenv("OFTLY_SEGMENTER_MODEL", str(tmp_path / "m.onnx")); monkeypatch.setenv("OFTLY_SEGMENTER_LABELS", str(tmp_path / "l.json"))
    extract.reset_cache()
    tok = config.set_user(uuid.uuid4().hex)
    yield tmp_path
    config._uid.reset(tok); extract.reset_cache()


def photo(parts, shift=0, fmt="PNG", size=(256, 384)):
    """A flat-colour 'person': face + the requested garments on a white background. Block colours so the synthetic segmenter is exact."""
    im = Image.new("RGB", size, RGB["background"]); d = ImageDraw.Draw(im); s = shift
    d.ellipse((100 + s, 20, 156 + s, 80), fill=RGB["face"])
    boxes = {"shirt": (80 + s, 90, 176 + s, 190), "pants": (90 + s, 190, 166 + s, 310), "shoe": (84 + s, 320, 172 + s, 350),
             "watch": (46 + s, 140, 78 + s, 184), "bag": (190 + s, 200, 240 + s, 250), "glasses": (104 + s, 40, 152 + s, 52)}
    for p in parts:
        d.rectangle(boxes[p], fill=RGB[p])
    b = io.BytesIO(); im.save(b, fmt, **({"quality": 95} if fmt == "JPEG" else {})); return b.getvalue()


def closet():
    with db.conn() as c:
        return service.load_items(c)


def test_no_model_says_so_and_saves_nothing(tmp_path, monkeypatch):
    monkeypatch.setenv("OFTLY_DATA", str(tmp_path)); db._ready.clear()
    monkeypatch.delenv("OFTLY_SEGMENTER_MODEL", raising=False); extract.reset_cache()
    tok = config.set_user(uuid.uuid4().hex)
    try:
        assert extract.status()["available"] is False and "No outfit-segmentation model" in extract.status()["reason"]
        r = extract.extract_photo(photo(["shirt"]), "a.jpg")
        assert r["status"] == "failed" and "No outfit-segmentation model" in r["message"] and closet() == []
    finally:
        config._uid.reset(tok)


def test_A_shirt_pants_shoes(acct):
    r = extract.extract_photo(photo(["shirt", "pants", "shoe"]), "a.jpg")
    assert r["status"] == "saved", r
    saved = [i for i in r["items"] if i["status"] == "saved"]
    assert sorted(i["category"] for i in saved) == ["pants", "shoes", "tshirts"] and len({i["image_url"] for i in saved}) == 3
    assert {i["group"] for i in saved} == {"top", "pants", "shoes"}
    assert len(closet()) == 3
    for it in closet():
        assert it["image"].endswith(".png")
        with Image.open(config.media_dir() / it["image"]) as im:
            assert im.mode == "RGBA" and extract.validate_rgba(im) == ""
        assert it["source_image"] and (config.private_dir() / it["source_image"]).is_file() and it["extraction_confidence"] > 0.5 and it["created_at"]
        assert not (config.media_dir() / it["source_image"]).exists()            # the original is private, not a product image


def test_face_and_background_never_extracted(acct):
    r = extract.extract_photo(photo(["shirt"]), "a.jpg")
    assert [i["name"] for i in r["items"]] == ["Red shirt"] and len(closet()) == 1


def test_B_six_items_with_correct_categories_and_pixels(acct):
    r = extract.extract_photo(photo(["shirt", "pants", "shoe", "watch", "bag", "glasses"]), "b.jpg")
    assert sorted(i["category"] for i in r["items"] if i["status"] == "saved") == sorted(["tshirts", "pants", "shoes", "watches", "bags", "sunglasses"]), r["items"]
    cols = {it["category"]: it["primary_color"] for it in closet()}
    assert cols["tshirts"] == "red" and cols["pants"] == "blue" and cols["shoes"] == "green" and cols["bags"] == "yellow"
    for it in closet():
        with Image.open(config.media_dir() / it["image"]) as im:
            px = [p for p in im.getdata() if p[3] > 250]
            assert px and not any(p[:3] == RGB["background"] for p in px[:50])     # no white background pixels in the opaque area
            # not magenta/orange chroma backgrounds either
            assert not any(p[3] > 250 and p[:3] in ((255, 0, 255), (255, 122, 0)) for p in px[:200])


def test_C_three_photos_each_individual_no_combined_images(acct):
    results = [extract.extract_photo(photo(parts, shift=sh), f"{n}.jpg") for n, (parts, sh) in enumerate([(["shirt", "pants", "shoe"], 0), (["shirt", "bag"], 5), (["pants", "watch", "glasses"], 9)])]
    sizes = [len(r["items"]) for r in results]
    assert sizes == [3, 2, 3]
    for it in closet():
        with Image.open(config.media_dir() / it["image"]) as im:
            assert im.size[0] == im.size[1] and im.size[0] <= 800 and extract.validate_rgba(im) == ""
    assert len({it["image"] for it in closet()}) == len(closet())


def test_D_same_photo_twice_is_not_duplicated(acct):
    data = photo(["shirt", "pants", "shoe"])
    extract.extract_photo(data, "a.jpg"); n = len(closet())
    again = extract.extract_photo(data, "a.jpg")
    assert again["status"] == "duplicate" and len(closet()) == n == 3 and all(i["status"] == "duplicate" for i in again["items"])
    reencoded = photo(["shirt", "pants", "shoe"], fmt="JPEG")                       # same picture, different file bytes
    assert extract.extract_photo(reencoded, "b.png")["status"] == "duplicate" and len(closet()) == 3


def test_same_garment_in_a_different_photo_is_not_duplicated(acct):
    extract.extract_photo(photo(["shirt", "pants"]), "a.jpg")
    r = extract.extract_photo(photo(["shirt", "pants", "shoe"], shift=0, size=(256, 384)), "b.jpg")
    # different photo (extra shoes) but identical shirt/pants cut-outs: only the shoes are new
    assert [i["status"] for i in r["items"] if i["category"] != "shoes"] == ["duplicate", "duplicate"] and len(closet()) == 3


def test_E_persistence_across_a_fresh_connection(acct):
    extract.extract_photo(photo(["shirt", "pants", "shoe"]), "a.jpg")
    db._ready.clear()
    assert len(closet()) == 3 and all((config.media_dir() / i["image"]).is_file() for i in closet())


def test_extracted_items_feed_the_engine_and_filters(acct):
    extract.extract_photo(photo(["shirt", "pants", "shoe"]), "a.jpg")
    with db.conn() as c:
        out = service.style_me(c, "casual", count=3)
    assert out.get("outfits"), out


def test_unsupported_and_corrupt_files_fail_cleanly(acct):
    assert "not a valid image" in extract.extract_photo(b"not an image", "x.jpg")["message"]
    buf = io.BytesIO(); Image.new("RGB", (300, 300), "white").save(buf, "WEBP")
    assert "JPG, JPEG or PNG" in extract.extract_photo(buf.getvalue(), "x.webp")["message"]
    assert "too small" in extract.extract_photo(photo(["shirt"], size=(100, 100)), "s.jpg")["message"]
    assert closet() == []


def test_photo_with_no_clothes_reports_nothing(acct):
    buf = io.BytesIO(); Image.new("RGB", (256, 384), RGB["background"]).save(buf, "JPEG")
    assert extract.extract_photo(buf.getvalue(), "w.jpg")["status"] == "nothing" and closet() == []


def test_tiny_detected_item_is_reported_failed_not_dropped(acct):
    (acct / "l.json").write_text(json.dumps({**CFG, "min_area_frac": 0.02})); extract.reset_cache()
    im = Image.new("RGB", (256, 384), RGB["background"]); ImageDraw.Draw(im).rectangle((10, 10, 41, 41), fill=RGB["watch"])
    ImageDraw.Draw(im).rectangle((80, 90, 176, 190), fill=RGB["shirt"])
    b = io.BytesIO(); im.save(b, "PNG")
    r = extract.extract_photo(b.getvalue(), "t.png")
    assert any(i["status"] == "failed" and "too small" in i["reason"] for i in r["items"]) and r["status"] == "partial" and len(closet()) == 1


def test_db_failure_is_not_reported_as_saved(acct, monkeypatch):
    monkeypatch.setattr(extract, "_read_back", lambda *a: "The database did not confirm the item.")
    r = extract.extract_photo(photo(["shirt"]), "a.jpg")
    assert r["items"][0]["status"] == "failed" and r["status"] == "failed" and closet() == [] and not list(config.media_dir().glob("*.png"))
    assert not list(config.private_dir().glob("*.jpg"))


def test_deleting_all_items_removes_private_original(acct):
    extract.extract_photo(photo(["shirt"]), "a.jpg")
    it = closet()[0]
    with db.conn() as c:
        c.execute("DELETE FROM items WHERE id=?", (it["id"],)); extract.drop_source_if_unused(c, it["source_image"])
    assert not list(config.private_dir().glob("*.jpg"))


# ---- review flow: nothing is saved until the person confirms ----
def test_staged_detections_are_not_in_the_closet_until_confirmed(acct):
    r = extract.extract_photo(photo(["shirt", "pants", "shoe"]), "a.jpg", stage=True)
    assert r["status"] == "staged" and [i["status"] for i in r["items"]] == ["staged"] * 3
    assert closet() == []                                              # no wardrobe rows at all
    assert all(i["stage_token"] and i["image_url"].startswith("/media/") for i in r["items"])
    assert all((config.media_dir() / i["image_url"].split("/")[-1]).exists() for i in r["items"])


def test_confirm_saves_only_chosen_items_with_corrections(acct):
    r = extract.extract_photo(photo(["shirt", "pants", "shoe"]), "a.jpg", stage=True)
    shirt, pants, shoe = r["items"]
    out = extract.confirm_staged([{"token": shirt["stage_token"], "name": "Navy oxford shirt", "primary_color": "navy"},
                                  {"token": pants["stage_token"], "category": "jeans_shorts"}])
    assert [o["status"] for o in out] == ["saved", "saved"]
    got = {i["name"]: i for i in closet()}
    assert len(got) == 2 and got["Navy oxford shirt"]["primary_color"] == "navy"
    assert any(i["category"] == "jeans_shorts" for i in got.values())
    extract.discard_staged([shoe["stage_token"]])                      # the unconfirmed one disappears completely
    assert len(closet()) == 2 and not any(config.private_dir().glob("stage_*.json"))
    assert not (config.media_dir() / shoe["image_url"].split("/")[-1]).exists()


def test_confirm_twice_or_with_garbage_token_fails_cleanly(acct):
    r = extract.extract_photo(photo(["shirt"]), "a.jpg", stage=True); t = r["items"][0]["stage_token"]
    assert extract.confirm_staged([{"token": t}])[0]["status"] == "saved"
    again = extract.confirm_staged([{"token": t}, {"token": "../../etc/passwd"}, {"token": "x" * 32}, {"token": None}])
    assert [a["status"] for a in again] == ["failed"] * 4 and len(closet()) == 1


def test_a_draft_cannot_be_confirmed_from_another_account(acct):
    r = extract.extract_photo(photo(["shirt"]), "a.jpg", stage=True); t = r["items"][0]["stage_token"]
    tok = config.set_user(uuid.uuid4().hex)
    try:
        assert extract.confirm_staged([{"token": t}])[0]["status"] == "failed" and closet() == []
    finally:
        config._uid.reset(tok)
    assert extract.confirm_staged([{"token": t}])[0]["status"] == "saved"


def test_stale_drafts_are_purged_and_private_original_removed(acct):
    r = extract.extract_photo(photo(["shirt"]), "a.jpg", stage=True)
    assert extract.purge_stale(max_age=3600) == 0 and len(list(config.private_dir().glob("stage_*.json"))) == 1
    assert extract.purge_stale(max_age=-1) == 1
    assert not list(config.private_dir().iterdir()) and closet() == []


def test_staging_the_same_photo_twice_then_confirming_creates_no_duplicates_in_closet(acct):
    data = photo(["shirt", "pants"])
    a = extract.extract_photo(data, "a.jpg", stage=True); extract.confirm_staged([{"token": i["stage_token"]} for i in a["items"]])
    b = extract.extract_photo(data, "a.jpg", stage=True)
    assert b["status"] == "duplicate" and len(closet()) == 2


def test_saved_path_also_carries_the_whole_outfit_read(acct):
    r = extract.extract_photo(photo(["shirt", "pants", "shoe"]), "a.jpg")
    assert r["outfit"] is not None and r["outfit"]["basis"]
    assert {p["category"] for p in r["outfit"]["pieces"]} >= {"shirts", "pants"} or len(r["outfit"]["pieces"]) >= 2
    one = extract.extract_photo(photo(["shirt"], shift=40), "b.jpg")
    assert one["outfit"] is None            # fewer than two garments: no read is invented
