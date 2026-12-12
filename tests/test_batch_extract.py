"""Batch outfit recognition: one job for many photos, grouped drafts, one idempotent batch confirmation, partial failures, cancel, limits and account isolation.
Uses the same SYNTHETIC segmenter as test_outfit_extract.py (it proves the batch plumbing, not real-model accuracy)."""
import io
import sys
import threading
import uuid
from pathlib import Path

import pytest
from PIL import Image

sys.path.insert(0, str(Path(__file__).parent))
from test_outfit_extract import acct, closet, photo  # noqa: E402,F401
from app import batch_extract as B, config, outfit_extract as extract  # noqa: E402


def job(photos, **kw):
    return B.create_job([(f"p{i}.png", b) for i, b in enumerate(photos)], run_inline=True, **kw)


def tokens(summary):
    return [i["stage_token"] for p in summary["photos"] for i in p["items"] if i.get("status") == "staged"]


def test_many_photos_become_one_job_with_drafts_and_nothing_saved(acct):
    s = job([photo(["shirt", "pants", "shoe"]), photo(["shirt", "pants"], shift=30), photo(["watch", "bag"])])
    assert s["status"] == "done" and s["total"] == 3 and s["done"] == 3
    assert s["garments"] >= 5 and s["outfits"] >= 2
    assert all(p["status"] == "done" for p in s["photos"])
    assert closet() == [], "recognition must never save anything by itself"
    assert not list(config.private_dir().glob("jobs/*.bin")), "raw uploads are not kept after analysis"


def test_the_same_garment_in_two_photos_is_a_duplicate_not_two_drafts(acct):
    s = job([photo(["shirt", "pants"]), photo(["shirt", "pants"])])
    second = s["photos"][1]["items"]
    assert second and all(i["status"] == "duplicate" and "photo 1" in i["reason"] for i in second)
    assert len(tokens(s)) == 2
    assert not list(config.private_dir().glob("stage_*.json")) or len(list(config.private_dir().glob("stage_*.json"))) == 2


def test_add_all_saves_once_and_repeating_it_creates_no_duplicates(acct):
    s = job([photo(["shirt", "pants", "shoe"])])
    toks = tokens(s)
    r = B.confirm(s["job_id"], [{"token": t} for t in toks])
    assert r["saved"] == 3 and r["failed"] == 0 and len(closet()) == 3
    again = B.confirm(s["job_id"], [{"token": t} for t in toks])          # double tap / retry after a lost response
    assert again["saved"] == 0 and again["already_saved"] == 3 and len(closet()) == 3
    assert {x["item"]["id"] for x in again["results"]} == {x["item"]["id"] for x in r["results"]}


def test_concurrent_add_all_requests_still_create_each_item_once(acct):
    s = job([photo(["shirt", "pants", "shoe"])])
    toks, uid = tokens(s), config.current_uid()
    out = []

    def go():
        tok = config.set_user(uid)
        try:
            out.append(B.confirm(s["job_id"], [{"token": t} for t in toks]))
        finally:
            config.reset_user(tok)
    ts = [threading.Thread(target=go) for _ in range(4)]
    [t.start() for t in ts]; [t.join() for t in ts]
    assert len(closet()) == 3 and sum(o["saved"] for o in out) == 3


def test_corrections_are_applied_and_only_selected_drafts_are_saved(acct):
    s = job([photo(["shirt", "pants", "shoe"])])
    shirt = next(i for i in s["photos"][0]["items"] if i["category"] == "tshirts")
    pants = next(i for i in s["photos"][0]["items"] if i["category"] == "pants")
    r = B.confirm(s["job_id"], [{"token": shirt["stage_token"], "name": "My linen shirt", "category": "shirts", "primary_color": "olive"}])
    assert r["saved"] == 1
    it = closet()[0]
    assert it["name"] == "My linen shirt" and it["category"] == "shirts" and it["primary_color"] == "olive"
    assert len(closet()) == 1, "unselected drafts must not be saved"
    assert extract._sidecar(pants["stage_token"]).exists(), "the unselected draft is still waiting"


def test_partial_failure_is_reported_per_item_and_failed_ones_can_be_retried(acct):
    s = job([photo(["shirt", "pants", "shoe"])])
    toks = tokens(s)
    # break one draft's cut-out so its save fails
    broken = toks[0]
    import json
    f = extract._sidecar(broken); png = json.loads(f.read_text())["png"]
    saved_png = (config.media_dir() / png).read_bytes(); (config.media_dir() / png).unlink()
    r = B.confirm(s["job_id"], [{"token": t} for t in toks])
    by = {x["token"]: x["status"] for x in r["results"]}
    assert by[broken] == "failed" and sorted(v for k, v in by.items() if k != broken) == ["saved", "saved"] and r["saved"] == 2 and r["failed"] == 1
    assert len(closet()) == 2
    (config.media_dir() / png).write_bytes(saved_png)                    # the cause is fixed; retry ONLY the failed draft
    r2 = B.confirm(s["job_id"], [{"token": broken}])
    assert r2["saved"] == 1 and len(closet()) == 3


def test_a_garbage_file_or_empty_photo_fails_alone(acct):
    s = job([photo(["shirt", "pants"]), b"not an image at all", photo([])])
    st = [p["status"] for p in s["photos"]]
    assert st[0] == "done" and st[1] == "failed" and st[2] in ("nothing", "failed")
    assert s["status"] == "done" and len(tokens(s)) == 2


def test_cancel_discards_unconfirmed_drafts_but_keeps_confirmed_items(acct):
    s = job([photo(["shirt", "pants", "shoe"])])
    toks = tokens(s)
    B.confirm(s["job_id"], [{"token": toks[0]}])
    B.cancel(s["job_id"])
    assert len(closet()) == 1
    assert not list(config.private_dir().glob("stage_*.json"))
    with pytest.raises(B.JobError) as e:
        B.status(s["job_id"])
    assert e.value.status == 404


def test_another_account_cannot_see_confirm_or_cancel_a_job(acct):
    s = job([photo(["shirt", "pants"])])
    toks = tokens(s)
    other = config.set_user(uuid.uuid4().hex)
    try:
        for fn, args in ((B.status, (s["job_id"],)), (B.confirm, (s["job_id"], [{"token": toks[0]}])), (B.cancel, (s["job_id"],))):
            with pytest.raises(B.JobError) as e:
                fn(*args)
            assert e.value.status == 404
        mine = job([photo(["shirt"])])                               # a token from account A, offered through account B's own job
        r = B.confirm(mine["job_id"], [{"token": toks[0]}])
        assert r["saved"] == 0 and r["failed"] == 1 and "does not belong" in r["results"][0]["reason"]
    finally:
        config.reset_user(other)
    assert closet() == []


def test_limits(acct):
    with pytest.raises(B.JobError) as e:
        B.create_job([("a.png", b"x")] * (B.MAX_PHOTOS + 1))
    assert e.value.status == 422
    with pytest.raises(B.JobError) as e:
        B.create_job([("a.png", b"x" * (31 * 1024 * 1024)), ("b.png", b"x" * (31 * 1024 * 1024))])
    assert e.value.status == 413
    with pytest.raises(B.JobError) as e:
        B.create_job([])
    assert e.value.status == 422
    for _ in range(B.MAX_ACTIVE):                                    # two unfinished jobs already
        j = {"id": uuid.uuid4().hex, "created": 9e12, "status": "running", "confirmed": {}, "photos": []}
        B._save(j)
    with pytest.raises(B.JobError) as e:
        B.create_job([("a.png", photo(["shirt"]))])
    assert e.value.status == 429


def test_bad_ids_are_rejected_without_touching_the_filesystem(acct):
    for bad in ("../../etc/passwd", "x" * 32, "", "A" * 32):
        with pytest.raises(B.JobError) as e:
            B.status(bad)
        assert e.value.status == 404


def test_outfit_grouping_by_horizontal_overlap():
    side_by_side = [{"box": [0.05, 0.1, 0.4, 0.9]}, {"box": [0.1, 0.5, 0.35, 0.9]}, {"box": [0.55, 0.1, 0.95, 0.9]}, {"box": [0.6, 0.6, 0.9, 0.95]}]
    assert B.group_outfits(side_by_side) == [[0, 1], [2, 3]]
    stacked = [{"box": [0.3, 0.1, 0.7, 0.5]}, {"box": [0.32, 0.5, 0.68, 0.8]}, {"box": [0.35, 0.8, 0.65, 0.95]}]
    assert B.group_outfits(stacked) == [[0, 1, 2]]
    assert B.group_outfits([{"name": "x"}, {"name": "y"}]) == [[0, 1]] and B.group_outfits([]) == []


def test_deleting_the_account_erases_batch_jobs_drafts_and_cut_outs(acct):
    s = job([photo(["shirt", "pants", "shoe"])])
    uid = config.current_uid()
    folder = config.data_dir() / "users" / uid
    assert tokens(s) and any(folder.rglob("*")), "the job left drafts on disk"
    assert config.purge_user_dir(uid) is True
    assert not folder.exists(), "no job file, draft, cut-out or original may survive account deletion"


def test_without_a_passed_evaluation_nothing_is_added_automatically(acct):
    assert B.auto_add_enabled() is False
    s = job([photo(["shirt", "pants", "shoe"])])
    assert closet() == [] and s["auto_added"] == [] and s["auto_add_enabled"] is False


def test_with_a_passed_evaluation_only_confident_certain_items_are_added_and_can_be_undone(acct, monkeypatch):
    monkeypatch.setattr(B, "auto_add_enabled", lambda: True)
    s = job([photo(["shirt", "pants", "shoe"])])
    added = s["auto_added"]
    assert added and sorted(i["id"] for i in closet()) == sorted(added)
    flagged = [i for p in s["photos"] for i in p["items"] if i.get("status") == "staged" and (i.get("needs_confirmation") or float(i.get("confidence") or 0) < B.AUTO_MIN_CONFIDENCE)]
    assert all(i["stage_token"] not in B._load(s["job_id"])["confirmed"] for i in flagged), "uncertain items stay drafts"


def test_stored_upload_has_no_exif_or_gps_and_is_oriented(acct):
    """Runs against the real storage function (no web stack needed): camera make, GPS and the orientation tag must not survive."""
    from app import config, images
    exif = Image.Exif(); exif[0x010F] = "SecretCam"; exif[0x0112] = 6; exif[0x8825] = {1: "N", 2: (16.0, 30.0, 0.0), 3: "E", 4: (80.0, 37.0, 0.0)}
    src = Image.new("RGB", (80, 40), (200, 100, 50)); buf = io.BytesIO(); src.save(buf, "JPEG", exif=exif)
    assert b"SecretCam" in buf.getvalue()
    name, _ = images.save_upload(buf.getvalue())
    raw = (config.media_dir() / name).read_bytes()
    out = Image.open(io.BytesIO(raw))
    assert b"SecretCam" not in raw and b"Exif" not in raw and not out.getexif()
    assert out.size == (40, 80), "orientation 6 must have been applied (rotated), not just dropped"


def test_each_photo_carries_a_whole_outfit_read_when_two_or_more_garments_are_found(acct):
    s = job([photo(["shirt", "pants", "shoe"]), photo(["shirt"], shift=30)])
    full, single = s["photos"][0], s["photos"][1]
    assert full["outfit"] and len(full["outfit"]["pieces"]) >= 2 and full["outfit"]["basis"].startswith("Read from the")
    assert "brand" not in full["outfit"] and "material" not in full["outfit"]
    assert single["outfit"] is None
    assert closet() == [], "reading an outfit saves nothing"
