"""A confirmed outfit photo becomes ONE saved outfit and today's wear, with no manual entry. Runs the route helper under the handler harness (real per-account SQLite, no HTTP)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import handler_harness  # noqa: E402
handler_harness.install()
from test_outfit_extract import acct, closet, photo  # noqa: E402,F401
from app import batch_extract as B, db, main as M  # noqa: E402


def _job(parts, shift=0):
    return B.create_job([("p.png", photo(parts, shift=shift))], run_inline=True)


def _toks(s):
    return [i["stage_token"] for p in s["photos"] for i in p["items"] if i.get("status") == "staged"]


def test_confirmed_photo_becomes_an_outfit_and_todays_wear(acct):
    s = _job(["shirt", "pants", "shoe"])
    B.confirm(s["job_id"], [{"token": t} for t in _toks(s)])
    out = M.auto_outfits(s["job_id"])
    assert len(out) == 1 and out[0]["wear_logged"] and out[0]["source"] == "photo"
    with db.conn() as c:
        assert c.execute("SELECT COUNT(*) FROM outfits").fetchone()[0] == 1
        assert c.execute("SELECT COUNT(*) FROM calendar WHERE worn=1").fetchone()[0] == 1
    with db.conn() as c:                                       # the stylist learns from it: one 'save' and one 'wear' signal for this combination
        assert c.execute("SELECT COUNT(*) FROM feedback WHERE action='save'").fetchone()[0] == 1 and c.execute("SELECT COUNT(*) FROM feedback WHERE action='wear'").fetchone()[0] == 1
    again = M.auto_outfits(s["job_id"])                        # repeat: same outfit, one wear for the day
    assert again[0]["outfit_id"] == out[0]["outfit_id"]
    with db.conn() as c:
        assert c.execute("SELECT COUNT(*) FROM outfits").fetchone()[0] == 1 and c.execute("SELECT COUNT(*) FROM calendar WHERE worn=1").fetchone()[0] == 1


def test_wear_can_be_switched_off_and_a_single_garment_makes_no_outfit(acct):
    s = _job(["shirt", "pants"])
    B.confirm(s["job_id"], [{"token": t} for t in _toks(s)])
    out = M.auto_outfits(s["job_id"], log_wear=False)
    assert out and not out[0]["wear_logged"]
    with db.conn() as c:
        assert c.execute("SELECT COUNT(*) FROM calendar").fetchone()[0] == 0
    one = _job(["shirt"], shift=50)
    B.confirm(one["job_id"], [{"token": t} for t in _toks(one)])
    assert M.auto_outfits(one["job_id"]) == []


def test_unconfirmed_drafts_never_create_an_outfit(acct):
    s = _job(["shirt", "pants", "shoe"])
    assert M.auto_outfits(s["job_id"]) == []
