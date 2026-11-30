"""Smart Outfit Logger (5.2) against real per-account SQLite, real Pillow and a real onnxruntime session running a SYNTHETIC colour segmenter.
These prove the logging / matching / dedupe / persistence logic. They do NOT prove that any real model recognises real clothing, and they do not
exercise HTTP (the FastAPI stand-in calls the route functions directly)."""
import asyncio
import io
import json
import sqlite3
import sys
import uuid
from datetime import date, timedelta
from pathlib import Path

import pytest
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).parent))
import handler_harness  # noqa: E402
handler_harness.install()
from test_outfit_extract import CFG, LABELS, PROTO, RGB, acct, closet, photo  # noqa: E402,F401
from app import config, db, outfit_extract as ox, outfit_log as OL, service  # noqa: E402
from app import main as M  # noqa: E402
from app.models import ItemIn  # noqa: E402


class Up:
    def __init__(self, b, name="p.png"): self.b, self.filename = b, name
    async def read(self, n=-1): return self.b if n < 0 else self.b[:n]


def log(b, d=""):
    return asyncio.run(M.log_outfit(Up(b), d))


def err(b, d=""):
    with pytest.raises(handler_harness.HTTPException) as e:
        log(b, d)
    return e.value


def counts():
    with db.conn() as c:
        return {t: c.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in ("items", "outfits", "calendar", "outfit_logs")}


def full(shift=0, fmt="PNG"):
    return photo(["shirt", "pants", "shoe"], shift=shift, fmt=fmt)


def edge_shirt():
    """Shirt running off the photo's left edge: only part of it is visible."""
    im = Image.new("RGB", (256, 384), RGB["background"]); d = ImageDraw.Draw(im)
    d.rectangle((0, 90, 96, 190), fill=RGB["shirt"]); d.rectangle((90, 190, 166, 310), fill=RGB["pants"]); d.rectangle((84, 320, 172, 350), fill=RGB["shoe"])
    b = io.BytesIO(); im.save(b, "PNG"); return b.getvalue()


# ---------------------------------------------------------------- no provider / invalid input
def test_no_model_is_honest_and_writes_nothing(tmp_path, monkeypatch):
    monkeypatch.setenv("OFTLY_DATA", str(tmp_path)); db._ready.clear(); monkeypatch.delenv("OFTLY_SEGMENTER_MODEL", raising=False); ox.reset_cache()
    tok = config.set_user(uuid.uuid4().hex)
    try:
        e = err(full())
        assert e.status_code == 503 and "No outfit-segmentation model" in str(e.detail)
        assert counts() == {"items": 0, "outfits": 0, "calendar": 0, "outfit_logs": 0}
    finally:
        config._uid.reset(tok)


@pytest.mark.parametrize("blob,code", [(b"", 422), (b"not an image at all", 422), (b"GIF89a" + b"\0" * 400, 422), (b"\x89PNG\r\n\x1a\n" + b"\0" * 50, 422),
                                       (b"\0\0\0\x18ftypheic" + b"\0" * 400, 422)])
def test_invalid_uploads_rejected(acct, blob, code):
    assert err(blob).status_code == code and counts()["outfit_logs"] == 0


def test_too_small_oversized_and_bad_dates(acct):
    tiny = io.BytesIO(); Image.new("RGB", (60, 60), "white").save(tiny, "PNG")
    assert err(tiny.getvalue()).status_code == 422
    assert err(b"x" * (ox.MAX_PHOTO_BYTES + 5)).status_code == 422
    gif = io.BytesIO(); Image.new("RGB", (300, 300), "white").save(gif, "GIF")
    assert "Only JPG" in str(err(gif.getvalue()).detail)
    assert err(full(), (date.today() + timedelta(days=5)).isoformat()).status_code == 422
    assert err(full(), (date.today() - timedelta(days=OL.MAX_BACK_DAYS + 2)).isoformat()).status_code == 422
    assert err(full(), "13/11/2026").status_code == 422
    assert counts() == {"items": 0, "outfits": 0, "calendar": 0, "outfit_logs": 0}


# ---------------------------------------------------------------- new garments, outfit, worn, date/time
def test_new_garments_become_individual_items_and_a_worn_outfit(acct):
    v = log(full())
    assert v["status"] == "logged" and v["needs_confirmation"] is False and v["duplicate"] is False
    its = closet()
    assert sorted(i["category"] for i in its) == ["pants", "shoes", "tshirts"]           # individual garments, never the whole photo
    assert len({i["image"] for i in its}) == 3 and all(i["image"].endswith(".png") for i in its)
    assert all(i["pattern"] == "solid" and i["primary_color"] for i in its)
    assert {e["state"] for e in v["entries"]} == {"new"}
    o = v["outfit"]; assert sorted(o["item_ids"]) == sorted(i["id"] for i in its) and o["complete"] is True
    with db.conn() as c:
        cal = c.execute("SELECT * FROM calendar").fetchall(); assert len(cal) == 1
        r = cal[0]; assert r["worn"] == 1 and r["date"] == date.today().isoformat() and r["log_id"] == v["id"]
        assert r["worn_at"].startswith(date.today().isoformat()[:4]) and "T" in r["worn_at"]
        assert c.execute("SELECT COUNT(*) FROM feedback WHERE action='wear'").fetchone()[0] == 1
    h = M.history(60)
    assert any(e["outfit_id"] == o["id"] for e in h["entries"])
    assert M.calendar(date.today(), date.today())[0]["worn"] is True


def test_private_photo_kept_once_and_cutouts_moved_not_copied(acct):
    log(full())
    priv = list(config.private_dir().iterdir()); media = list(config.media_dir().iterdir())
    assert len([p for p in priv if p.suffix == ".jpg"]) == 1                       # one original, shared by the new items
    assert not [p for p in priv if p.suffix == ".png"]                              # pending cut-outs were moved into the closet, not duplicated
    assert len([p for p in media if p.suffix == ".png"]) == 3
    assert not (config.media_dir() / priv[0].name).exists()                         # the original is never publicly served


def test_logged_on_a_past_date(acct):
    d = (date.today() - timedelta(days=3)).isoformat()
    v = log(full(), d); assert v["date"] == d
    with db.conn() as c:
        assert c.execute("SELECT date FROM calendar").fetchone()[0] == d


def test_multiple_garments_including_accessories(acct):
    v = log(photo(["shirt", "pants", "shoe", "watch", "bag"]))
    assert v["status"] == "logged"
    assert sorted(i["category"] for i in closet()) == ["bags", "pants", "shoes", "tshirts", "watches"]
    assert len(v["outfit"]["item_ids"]) == 5


# ---------------------------------------------------------------- matching existing garments / duplicates
def test_existing_garments_are_matched_not_duplicated(acct):
    a = log(full(), (date.today() - timedelta(days=1)).isoformat())
    n0 = counts()["items"]
    b = log(full(shift=14))
    assert b["id"] != a["id"] and b["status"] == "logged" and {e["state"] for e in b["entries"]} == {"matched"}, b["entries"]
    assert counts()["items"] == n0 == 3                                           # nothing new
    assert b["outfit"]["id"] == a["outfit"]["id"]                                 # same garments -> same outfit record, reused
    assert counts()["outfits"] == 1 and counts()["calendar"] == 2
    assert b["new_item_ids"] == []


def test_same_photo_twice_is_idempotent(acct):
    data = full(); a = log(data); c0 = counts()
    b = log(data)
    assert b["duplicate"] is True and b["id"] == a["id"] and counts() == c0
    jpg = io.BytesIO(); Image.open(io.BytesIO(data)).convert("RGB").save(jpg, "JPEG", quality=70)
    c = log(jpg.getvalue())                                                        # re-encoded copy of the same picture
    assert c["duplicate"] is True and c["id"] == a["id"] and counts() == c0


def test_database_itself_refuses_a_second_live_log_of_one_photo(acct):
    log(full())
    with db.conn() as c:
        sha = c.execute("SELECT photo_sha FROM outfit_logs").fetchone()[0]
        with pytest.raises(sqlite3.IntegrityError):
            c.execute("INSERT INTO outfit_logs(photo_sha,status,log_date,logged_at) VALUES(?,?,?,?)", (sha, "pending", "2026-01-01", "x"))


def test_same_outfit_same_day_from_another_photo_adds_no_second_calendar_entry(acct):
    log(full()); v = log(full(shift=14))
    assert counts()["calendar"] == 1 and any("already recorded" in n for n in v["notices"])
    assert M.history(60)["entries"].__len__() == 1


def test_colour_alone_never_merges_garments(acct):
    with db.conn() as c:                                                           # a manually added red T-shirt with no photo fingerprint
        service.insert_item(c, ItemIn(name="My red tee", category="tshirts", primary_color=ox.images.nearest_name(RGB["shirt"]), image=None))
    v = log(full())
    shirt = next(e for e in v["entries"] if e["group"] == "top")
    assert v["status"] == "pending" and shirt["state"] == "review" and shirt["candidates"] and "similar" in shirt["reason"]
    assert counts()["calendar"] == 0 and counts()["outfits"] == 0 and counts()["items"] == 1          # nothing written while undecided
    # the person says: it IS my tee
    tee = shirt["candidates"][0]["id"]
    out = M.confirm_log(v["id"], M.LogConfirmIn(decisions={shirt["key"]: M.LogDecision(action="match", item_id=tee)}))
    assert out["status"] == "logged" and tee in out["outfit"]["item_ids"] and counts()["items"] == 3         # tee reused + pants + shoes created


def test_person_can_say_it_is_a_new_garment(acct):
    with db.conn() as c:
        service.insert_item(c, ItemIn(name="My red tee", category="tshirts", primary_color=ox.images.nearest_name(RGB["shirt"]), image=None))
    v = log(full()); shirt = next(e for e in v["entries"] if e["group"] == "top")
    out = M.confirm_log(v["id"], M.LogConfirmIn(decisions={shirt["key"]: M.LogDecision(action="new")}))
    assert out["status"] == "logged" and counts()["items"] == 4


# ---------------------------------------------------------------- uncertain / partial / incomplete
def test_partly_visible_garment_is_not_added_until_confirmed(acct):
    v = log(edge_shirt())
    shirt = next(e for e in v["entries"] if e["group"] == "top")
    assert v["status"] == "pending" and shirt["state"] == "review" and any("edge" in n for n in shirt["notes"])
    assert counts() == {"items": 0, "outfits": 0, "calendar": 0, "outfit_logs": 1}
    with pytest.raises(handler_harness.HTTPException) as e:
        M.confirm_log(v["id"], M.LogConfirmIn())                                   # no decision for the uncertain garment
    assert e.value.status_code == 422 and counts()["items"] == 0
    out = M.confirm_log(v["id"], M.LogConfirmIn(decisions={shirt["key"]: M.LogDecision(action="skip")}, allow_partial=True, add_item_ids=[]))
    assert out["status"] == "logged"                                               # pants + shoes only, explicitly allowed
    assert sorted(i["category"] for i in closet()) == ["pants", "shoes"]


def test_skipping_the_unreliable_item_and_incomplete_outfit_needs_consent(acct):
    v = log(edge_shirt()); shirt = next(e for e in v["entries"] if e["group"] == "top")
    with pytest.raises(handler_harness.HTTPException) as e:
        M.confirm_log(v["id"], M.LogConfirmIn(decisions={shirt["key"]: M.LogDecision(action="skip")}))
    assert e.value.status_code == 409 and "missing: top" in str(e.value.detail) and counts()["outfits"] == 0


def test_single_visible_garment_cannot_make_an_outfit(acct):
    v = log(photo(["shirt"]))
    assert v["status"] == "pending" and "at least two" in v["message"] and counts()["outfits"] == 0 and counts()["calendar"] == 0 and counts()["items"] == 0
    with db.conn() as c:                                                           # the person adds the rest from their own closet
        pid = service.insert_item(c, ItemIn(name="Jeans", category="pants", primary_color="blue", image=None))
        sid = service.insert_item(c, ItemIn(name="Sneakers", category="shoes", primary_color="white", image=None))
    out = M.confirm_log(v["id"], M.LogConfirmIn(add_item_ids=[pid, sid]))
    assert out["status"] == "logged" and len(out["outfit"]["item_ids"]) == 3


def test_nothing_recognised_makes_no_outfit(acct):
    im = Image.new("RGB", (256, 384), RGB["background"]); b = io.BytesIO(); im.save(b, "PNG")
    v = log(b.getvalue())
    assert v["status"] == "pending" and v["entries"] == [] and counts()["outfits"] == 0 and counts()["items"] == 0
    with pytest.raises(handler_harness.HTTPException) as e:
        M.confirm_log(v["id"], M.LogConfirmIn())
    assert e.value.status_code == 422


def test_laundry_item_worn_is_made_available_and_reported(acct):
    a = log(full()); tee = next(i for i in closet() if i["category"] == "tshirts")
    with db.conn() as c:
        c.execute("UPDATE items SET status='laundry' WHERE id=?", (tee["id"],))
    b = log(full(shift=14), (date.today() - timedelta(days=1)).isoformat())
    assert b["status"] == "logged" and any("laundry" in n for n in b["notices"])
    assert next(i for i in closet() if i["id"] == tee["id"])["status"] == "available"


# ---------------------------------------------------------------- corrections / undo
def test_correction_replaces_wrongly_recognised_garment(acct):
    a = log(full()); ids = a["outfit"]["item_ids"]
    with db.conn() as c:
        good = service.insert_item(c, ItemIn(name="Chinos", category="pants", primary_color="beige", image=None))
    wrong = next(i for i in closet() if i["category"] == "pants" and i["id"] in ids)
    new_ids = [i for i in ids if i != wrong["id"]] + [good]
    r = M.correct_log(a["id"], M.LogCorrectIn(item_ids=new_ids))
    assert good in r["outfit"]["item_ids"] and wrong["id"] not in r["outfit"]["item_ids"]
    assert wrong["id"] in r["removed_items"] and all(i["id"] != wrong["id"] for i in closet())     # the mis-created garment is gone
    assert counts()["calendar"] == 1 and counts()["outfits"] == 1
    assert not (config.media_dir() / wrong["image"]).exists()


def test_correction_validates_and_keeps_everything_on_failure(acct):
    a = log(full()); before = counts()
    with pytest.raises(handler_harness.HTTPException) as e:
        M.correct_log(a["id"], M.LogCorrectIn(item_ids=[a["outfit"]["item_ids"][0], 9999]))
    assert e.value.status_code == 422 and counts() == before


def test_undo_removes_only_what_the_log_created(acct):
    a = log(full(), (date.today() - timedelta(days=2)).isoformat())
    b = log(photo(["shirt", "pants", "shoe", "bag"], shift=8), (date.today() - timedelta(days=1)).isoformat())     # reuses 3 items, adds a bag
    assert b["new_item_ids"] and counts()["items"] == 4
    r = M.delete_log(b["id"])
    assert r["removed_items"] == b["new_item_ids"] and counts()["items"] == 3 and counts()["calendar"] == 1 and counts()["outfits"] == 1
    r2 = M.delete_log(a["id"])
    assert counts()["items"] == 0 and counts()["outfits"] == 0 and counts()["calendar"] == 0
    assert not list(config.private_dir().iterdir()) and not list(config.media_dir().glob("*.png"))
    again = log(full()); assert again["status"] == "logged" and again["duplicate"] is False         # an undone photo can be logged again


def test_cancelling_a_pending_log_removes_its_files(acct):
    v = log(edge_shirt()); assert list(config.private_dir().iterdir())
    M.delete_log(v["id"])
    assert not list(config.private_dir().iterdir()) and counts()["items"] == 0 and counts()["calendar"] == 0


def test_unknown_log_ids_are_404(acct):
    for fn in (lambda: M.get_log(99), lambda: M.delete_log(99), lambda: M.confirm_log(99, M.LogConfirmIn()), lambda: M.log_photo(99), lambda: M.log_cut(99, 0)):
        with pytest.raises(handler_harness.HTTPException) as e:
            fn()
        assert e.value.status_code == 404


# ---------------------------------------------------------------- weekly tracker
def test_weekly_history_frequency_repeats_and_missing_days(acct):
    today = date.today(); mon = today - timedelta(days=today.weekday())
    d = lambda k: (mon + timedelta(days=k)).isoformat()
    past = [k for k in range(7) if mon + timedelta(days=k) <= today]
    if len(past) < 3:                                                              # early in the week: log into the previous week instead
        mon -= timedelta(days=7); past = list(range(7))
    days = past[:3]
    log(full(), d(days[0])); log(full(shift=14), d(days[1]))
    log(photo(["shirt", "pants", "shoe", "bag"], shift=4), d(days[2]))
    w = M.history_week(mon)
    assert w["start"] == mon.isoformat() and len(w["days"]) == 7 and w["totals"]["days_logged"] == 3 and w["totals"]["photo_logs"] == 3
    assert [x["date"] for x in w["days"] if x["entries"]] == [d(k) for k in days]
    first = w["days"][days[0]]["entries"][0]; assert first["from_photo"] and first["worn_at"] and len(first["items"]) == 3
    missing = [x["date"] for x in w["days"] if x["missing"]]
    assert set(missing) == {x["date"] for x in w["days"] if not x["entries"] and x["date"] <= today.isoformat()}
    assert all(not x["missing"] for x in w["days"] if x["date"] > today.isoformat())
    f = {x["name"]: x for x in w["garment_frequency"]}
    assert max(x["this_week"] for x in w["garment_frequency"]) == 3 and min(x["this_week"] for x in w["garment_frequency"]) == 1
    assert w["repeated_outfits"] and w["repeated_outfits"][0]["times"] == 2 and len(w["repeated_outfits"][0]["dates"]) == 2
    assert M.history_week(mon + timedelta(days=3))["start"] == mon.isoformat()      # any date in the week gives that week


def test_empty_week_lists_every_past_day_as_missing(acct):
    w = M.history_week(date.today() - timedelta(days=60))
    assert w["totals"]["days_missing"] == 7 and w["totals"]["outfits"] == 0 and w["garment_frequency"] == []


def test_open_a_historical_outfit_and_inspect_garments(acct):
    v = log(full()); o = M.get_outfit(v["outfit"]["id"]) if hasattr(M, "get_outfit") else v["outfit"]
    assert len(o["items"]) == 3 and all(i["image_url"] for i in o["items"]) and o["wear_count"] == 1


# ---------------------------------------------------------------- isolation
def test_each_account_sees_only_its_own_logs(acct):
    a = log(full()); b_uid = uuid.uuid4().hex; tok = config.set_user(b_uid)
    try:
        assert counts()["outfit_logs"] == 0 and closet() == []
        for fn in (lambda: M.get_log(a["id"]), lambda: M.delete_log(a["id"]), lambda: M.log_photo(a["id"])):
            with pytest.raises(handler_harness.HTTPException) as e:
                fn()
            assert e.value.status_code == 404
        assert M.history_week(date.today())["totals"]["outfits"] == 0
        bb = log(full()); assert bb["status"] == "logged" and bb["duplicate"] is False       # same photo is independent per account
        assert counts()["items"] == 3
    finally:
        config._uid.reset(tok)
    assert counts()["outfit_logs"] == 1 and counts()["items"] == 3


# ---------------------------------------------------------------- regression
def test_style_me_still_works_after_logging(acct):
    log(full())
    with db.conn() as c:
        service.insert_item(c, ItemIn(name="Navy tee", category="tshirts", primary_color="navy", image=None))
        r = service.looks(c, None, 3, 0, [], 1)
    assert isinstance(r, dict) and r.get("looks") is not None, r.keys() if isinstance(r, dict) else r


def test_manual_wear_is_idempotent_per_day_bounded_and_timestamped(acct):
    v = log(full()); oid = v["outfit"]["id"]
    same = M.wear(oid, M.WearIn())                                   # already worn today by the logger: still one record (changed in the final-mission build)
    assert counts()["calendar"] == 1 and same["worn"] is True
    other = M.wear(oid, M.WearIn(date=date.today() - timedelta(days=3)))
    assert counts()["calendar"] == 2 and other["worn"] is True
    with db.conn() as c:
        assert c.execute("SELECT worn_at FROM calendar WHERE id=?", (other["id"],)).fetchone()[0]
    with pytest.raises(handler_harness.HTTPException) as e:
        M.wear(oid, M.WearIn(date=date.today() + timedelta(days=5)))
    assert e.value.status_code == 422 and counts()["calendar"] == 2


def test_diary_month_shows_every_day_and_entries(acct):
    log(full(), (date.today() - timedelta(days=1)).isoformat()); log(full(shift=14))
    d = M.diary(date.today().strftime("%Y-%m"))
    assert d["month"] == date.today().strftime("%Y-%m") and len(d["days"]) >= 28 and d["totals"]["outfits_worn"] >= 1
    todays = next(x for x in d["days"] if x["date"] == date.today().isoformat())
    assert todays["entries"] and todays["entries"][0]["worn"] and len(todays["entries"][0]["items"]) == 3 and todays["entries"][0]["from_photo"]
    for bad in ("2026-13", "abcd", "1999-01", "2099-01"):
        with pytest.raises(handler_harness.HTTPException):
            M.diary(bad)
    assert M.diary("2026-02")["days"].__len__() == 28
