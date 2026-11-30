"""Smart Outfit Logger (5.2): one photo of what the person is wearing -> garments identified -> matched to the closet or added -> the outfit
recorded as worn.

Recognition is NOT done here. It reuses outfit_extract.analyse(), which needs an operator-supplied segmentation model (see docs/RECOGNITION.md).
With no model configured this module says so and writes nothing. Matching is by cut-out shape/colour fingerprint and colour, not by
brand or fabric, and anything that is not a confident match is put to the person instead of guessed.

Nothing is written to the closet, outfit history or calendar until the plan is committed. A photo is analysed into a stored PLAN (the
private cut-outs sit in the owner's private folder); confident plans commit at once, uncertain ones wait for one confirmation.
"""
import hashlib
import io
import json
import os
import sqlite3
import uuid
from datetime import date, datetime, timedelta, timezone

from PIL import Image, ImageOps, UnidentifiedImageError

from . import config, db, engine, outfit_extract as ox, service
from .models import ItemIn, OutfitIn

MAX_BACK_DAYS = 60
STRONG_HAMMING = 6          # same threshold as the extractor's duplicate check
PENDING_DAYS = 7
CONF_MIN = 0.6              # below this, a recognition is put to the person instead of being used
_hooks = {}


class LogError(Exception):
    def __init__(self, status, msg):
        super().__init__(msg); self.status, self.msg = status, msg


def configure(save_outfit, load_outfit):
    """main.py hands in its outfit helpers so there is exactly one way to save and load an outfit."""
    _hooks.update(save=save_outfit, load=load_outfit)


def now_iso():
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def parse_date(s):
    if not s:
        return date.today()
    try:
        d = date.fromisoformat(s)
    except ValueError:
        raise LogError(422, "date must be YYYY-MM-DD")
    if d > date.today() + timedelta(days=1):                # one day of slack for time zones
        raise LogError(422, "An outfit cannot be logged as worn in the future.")
    if d < date.today() - timedelta(days=MAX_BACK_DAYS):
        raise LogError(422, f"Outfits can be logged up to {MAX_BACK_DAYS} days back.")
    return d


def check_photo(data: bytes):
    """-> error string ('' when fine). JPEG/PNG only, size-capped, decodes cleanly, big enough to analyse."""
    if not data:
        return "No photo was received."
    if len(data) > ox.MAX_PHOTO_BYTES:
        return "Photo is larger than 8 MB."
    if data[4:12] in (b"ftypheic", b"ftypheix", b"ftypmif1"):
        return "HEIC photos are not supported; export as JPEG."
    try:
        probe = Image.open(io.BytesIO(data)); fmt = probe.format; probe.verify()
        if fmt not in ("JPEG", "PNG"):
            return "Only JPG, JPEG or PNG photos are supported."
        ph = ImageOps.exif_transpose(Image.open(io.BytesIO(data)))
        if min(ph.size) < 128:
            return "This photo is too small to analyse (shorter side under 128 px)."
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError, SyntaxError, ValueError):
        return "That file is not a valid image."
    return ""


# ------------------------------------------------------------------ matching
def _closet(c):
    return [dict(r) for r in c.execute("SELECT i.id,i.name,i.category,i.primary_color,i.pattern,i.cut_dhash,i.status,i.image,c.slot FROM items i JOIN categories c ON c.id=i.category")]


def _img(name):
    return f"/media/{name}" if name else None


def match_entry(entry, closet):
    """Decide one recognised garment's fate. -> (state, item_id|None, candidates, reason). States: matched | new | review.
    A confident match needs a same-group closet item whose cut-out fingerprint is close. Colour alone never merges two garments."""
    grp = ox.group_of(entry["category"])
    same = [i for i in closet if ox.group_of(i["category"]) == grp]
    strong = sorted(((ox.hamming(i["cut_dhash"], entry["cdh"]), i) for i in same if i["cut_dhash"]), key=lambda t: t[0])
    strong = [t for t in strong if t[0] <= STRONG_HAMMING]
    cands = [{"id": i["id"], "name": i["name"], "image_url": _img(i["image"])} for i in same if i["primary_color"] and i["primary_color"] == entry["primary"]][:6]
    if entry["confidence"] < CONF_MIN:
        return "review", None, cands, f"Low recognition confidence ({round(entry['confidence'] * 100)}%). Please confirm what this is."
    if strong:
        if len(strong) > 1 and strong[0][0] == strong[1][0] and strong[0][1]["primary_color"] != strong[1][1]["primary_color"]:
            return "review", None, cands, "This matches more than one of your pieces equally well."
        return "matched", strong[0][1]["id"], cands, ""
    if entry["uncertain"]:
        return "review", None, cands, " ".join(entry["uncertain"]) + " It is only added if you confirm it."
    if cands:
        return "review", None, cands, "Looks similar to a piece you already own. Is it the same one, or a new garment?"
    return "new", None, [], ""


# ------------------------------------------------------------------ plan
def _live_log(c, sha, dh):
    for r in c.execute("SELECT * FROM outfit_logs WHERE status!='cancelled'"):
        if r["photo_sha"] == sha or (r["photo_dhash"] and ox.hamming(r["photo_dhash"], dh) <= 3):
            return r
    return None


def _drop_files(plan, photo, keep_photo=False):
    for e in plan.get("entries", []):
        if e.get("cut"):
            (config.private_dir() / e["cut"]).unlink(missing_ok=True)
    if photo and not keep_photo:
        (config.private_dir() / photo).unlink(missing_ok=True)


def expire_pending(c):
    cut = (datetime.now(timezone.utc) - timedelta(days=PENDING_DAYS)).replace(microsecond=0).isoformat()
    for r in c.execute("SELECT * FROM outfit_logs WHERE status='pending' AND logged_at<?", (cut,)).fetchall():
        _drop_files(json.loads(r["plan"]), r["photo"]); c.execute("UPDATE outfit_logs SET status='cancelled' WHERE id=?", (r["id"],))


def create_log(data: bytes, log_date: date, filename=""):
    """Analyse one photo and store the plan. Returns (log_id, duplicate_flag). Raises LogError. The same photo never makes a second log."""
    bad = check_photo(data)
    if bad:
        raise LogError(422, bad)
    st = ox.status()
    if not st["available"]:
        raise LogError(503, st["reason"])
    sha = hashlib.sha256(data).hexdigest()
    ph = ImageOps.exif_transpose(Image.open(io.BytesIO(data))).convert("RGB"); ph.thumbnail((256, 256)); pdh = ox.dhash(ph)
    with db.conn() as c:
        expire_pending(c)
        old = _live_log(c, sha, pdh)
        if old:
            return old["id"], True
        if c.execute("SELECT COUNT(*) FROM outfit_logs WHERE status!='cancelled'").fetchone()[0] >= int(config.env("MAX_OUTFIT_LOGS", 5000)):
            raise LogError(413, "Outfit log limit reached.")
        closet = _closet(c)
    cands, stages, err = ox.analyse(data)
    if err:
        raise LogError(502 if "failed" in err else 503, err)
    entries, tmp = [], []
    try:
        for cd in cands:
            ent = {"key": cd["key"], "name": cd["name"], "category": cd["category"], "group": ox.group_of(cd["category"]), "confidence": cd["confidence"],
                   "uncertain": cd["uncertain"], "cut": "", "cdh": "", "primary": "", "secondary": [], "pattern": "solid", "share": 0.0}
            if cd.get("rejected"):
                ent.update(state="unusable", reason=cd["rejected"], candidates=[]); entries.append(ent); continue
            rgba = cd["rgba"]; badc = ox.validate_rgba(rgba)
            if badc:
                ent.update(state="unusable", reason=f"Background removal failed: {badc}.", candidates=[]); entries.append(ent); continue
            ent["cdh"] = ox.dhash(Image.alpha_composite(Image.new("RGBA", rgba.size, (128, 128, 128, 255)), rgba))
            ent["primary"], ent["secondary"], ent["share"] = ox.palette_of(rgba)
            ent["pattern"] = "solid" if ent["share"] >= 0.75 else "patterned"
            ent["cut"] = f"log_{uuid.uuid4().hex}.png"; tmp.append(ent["cut"])
            rgba.save(config.private_dir() / ent["cut"], "PNG", optimize=True)
            ent["state"], ent["item_id"], ent["candidates"], ent["reason"] = match_entry(ent, closet)
            entries.append(ent)
        photo = f"log_{uuid.uuid4().hex}.jpg"; tmp.append(photo)
        big = ImageOps.exif_transpose(Image.open(io.BytesIO(data))).convert("RGB"); big.thumbnail((1600, 1600))
        big.save(config.private_dir() / photo, "JPEG", quality=88)
        plan = {"entries": entries, "stages": stages, "filename": os.path.basename(filename or "")[:120]}
        try:
            with db.conn() as c:
                cur = c.execute("INSERT INTO outfit_logs(photo_sha,photo_dhash,photo,status,log_date,logged_at,plan) VALUES(?,?,?,?,?,?,?)",
                                (sha, pdh, photo, "pending", log_date.isoformat(), now_iso(), json.dumps(plan)))
                return cur.lastrowid, False
        except sqlite3.IntegrityError:                       # a concurrent submission of the same photo won: use its log
            with db.conn() as c:
                old = _live_log(c, sha, pdh)
            for f in tmp:
                (config.private_dir() / f).unlink(missing_ok=True)
            tmp = []
            if old:
                return old["id"], True
            raise
    except Exception:
        for f in tmp:
            (config.private_dir() / f).unlink(missing_ok=True)
        raise


def auto_ready(plan):
    """True when nothing needs the person: every usable garment is matched or confidently new, and the outfit is complete."""
    ents = plan["entries"]
    if any(e["state"] == "review" for e in ents):
        return False
    return any(e["state"] in ("matched", "new") for e in ents)


# ------------------------------------------------------------------ commit
def _slot_of(c, category):
    r = c.execute("SELECT slot FROM categories WHERE id=?", (category,)).fetchone()
    return r["slot"] if r else ""


def commit(log_id, decisions=None, add_item_ids=None, allow_partial=False):
    """Turn a pending plan into closet entries (new garments only), one outfit, one worn calendar entry. All-or-nothing."""
    decisions, add_item_ids = decisions or {}, add_item_ids or []
    with db.conn() as c:
        log = c.execute("SELECT * FROM outfit_logs WHERE id=?", (log_id,)).fetchone()
        if not log or log["status"] == "cancelled":
            raise LogError(404, "Log not found")
        if log["status"] == "logged":
            return log_id, True
        plan = json.loads(log["plan"]); ents = {e["key"]: e for e in plan["entries"]}
        for k in decisions:
            if k not in ents:
                raise LogError(422, f"Unknown garment '{k}'")
        have = {r["id"]: dict(r) for r in c.execute("SELECT i.id,i.status,i.name,i.category,c.slot FROM items i JOIN categories c ON c.id=i.category")}
        ids, create, notices = [], [], []
        for k, e in ents.items():
            d = decisions.get(k) or {}
            act = d.get("action") or {"matched": "match", "new": "new"}.get(e["state"], "")
            if e["state"] == "unusable":
                continue
            if not act:
                raise LogError(422, f"Please choose what to do with the {e['name'].lower()} (match, new or skip).")
            if act == "skip":
                continue
            if act == "match":
                iid = d.get("item_id", e.get("item_id"))
                if iid not in have:
                    raise LogError(422, f"Choose one of your own items for the {e['name'].lower()}.")
                ids.append(iid)
            elif act == "new":
                if not e["cut"] or not (config.private_dir() / e["cut"]).exists():
                    raise LogError(422, f"The {e['name'].lower()} cannot be added: its cut-out is not available.")
                cat = d.get("category") or e["category"]
                if c.execute("SELECT 1 FROM categories WHERE id=?", (cat,)).fetchone() is None:
                    raise LogError(422, "Unknown category")
                create.append((e, cat))
            else:
                raise LogError(422, "action must be match, new or skip")
        for iid in add_item_ids:
            if iid not in have:
                raise LogError(422, "One of the chosen items does not exist.")
            ids.append(iid)
        ids = list(dict.fromkeys(ids))
        slots = [have[i]["slot"] for i in ids] + [_slot_of(c, cat) for _, cat in create]
        complete, missing = engine.completeness([{"slot": s} for s in slots])
        if len(ids) + len(create) < 2:
            raise LogError(422, "An outfit needs at least two garments. Add the missing pieces from your closet or retake the photo.")
        if not complete and not allow_partial:
            raise LogError(409, "The outfit looks incomplete (missing: " + ", ".join(missing) + "). Add those pieces or confirm to save it anyway.")
        # --- write phase (one transaction; files moved first and put back on failure) ---
        moved = []
        try:
            created_items = []
            for e, cat in create:
                png = f"{uuid.uuid4().hex}.png"
                os.replace(config.private_dir() / e["cut"], config.media_dir() / png); moved.append((config.media_dir() / png, config.private_dir() / e["cut"]))
                name = f"{e['primary'].capitalize()} {e['name'].lower()}".strip() if e["primary"] else e["name"]
                m = ItemIn(name=name, category=cat, subcategory=e["name"], image=png, primary_color=e["primary"], secondary_colors=e["secondary"],
                           pattern=e["pattern"], notes="Added from an outfit photo.")
                iid = service.insert_item(c, m)
                c.execute("UPDATE items SET source_image=?, source_sha=?, source_dhash=?, cut_dhash=?, extraction_confidence=?, extraction_notes=? WHERE id=?",
                          (log["photo"], log["photo_sha"], log["photo_dhash"], e["cdh"], e["confidence"],
                           json.dumps(list(e["uncertain"]) + ["Brand and material could not be identified."]), iid))
                created_items.append(iid); ids.append(iid)
            for iid in ids:
                if iid in have and have[iid]["status"] != "available":
                    c.execute("UPDATE items SET status='available' WHERE id=?", (iid,))
                    notices.append(f"{have[iid]['name']} was marked {have[iid]['status']} but you wore it, so it is available again.")
            before = c.execute("SELECT COUNT(*) FROM outfits").fetchone()[0]
            when = datetime.fromisoformat(log["logged_at"])
            oid = _hooks["save"](c, OutfitIn(item_ids=ids, name="Worn " + date.fromisoformat(log["log_date"]).strftime("%d %b"), notes="Logged from a photo."))
            outfit_created = c.execute("SELECT COUNT(*) FROM outfits").fetchone()[0] > before
            cal = c.execute("SELECT id FROM calendar WHERE date=? AND outfit_id=? AND worn=1", (log["log_date"], oid)).fetchone()
            if cal:
                cid, notices = cal["id"], notices + ["This outfit was already recorded as worn that day, so no second entry was added."]
                c.execute("UPDATE calendar SET log_id=COALESCE(log_id,?) WHERE id=?", (log_id, cid))
            else:
                cid = c.execute("INSERT INTO calendar(date,outfit_id,worn,notes,worn_at,log_id) VALUES(?,?,1,?,?,?)",
                                (log["log_date"], oid, "Logged from a photo", when.isoformat(), log_id)).lastrowid
                c.execute("INSERT INTO feedback(signature,action) VALUES(?, 'wear')", (engine.signature(ids),))
            plan["notices"] = notices
            c.execute("UPDATE outfit_logs SET status='logged', outfit_id=?, calendar_id=?, created=?, plan=? WHERE id=?",
                      (oid, cid, json.dumps({"items": created_items, "outfit": outfit_created, "calendar": not cal}), json.dumps(plan), log_id))
        except Exception:
            for new, old in moved:
                try: os.replace(new, old)
                except OSError: pass
            raise
        for e in plan["entries"]:                                  # cut-outs that did not become closet images are no longer needed
            if e.get("cut") and (config.private_dir() / e["cut"]).exists():
                (config.private_dir() / e["cut"]).unlink(missing_ok=True)
        return log_id, False


# ------------------------------------------------------------------ undo / correct
def _unused_item(c, iid, ignore_outfit=None):
    q = "SELECT 1 FROM outfit_items WHERE item_id=?" + (" AND outfit_id!=?" if ignore_outfit else "")
    return c.execute(q, (iid, ignore_outfit) if ignore_outfit else (iid,)).fetchone() is None


def _delete_item(c, iid):
    r = c.execute("SELECT image,source_image FROM items WHERE id=?", (iid,)).fetchone()
    c.execute("DELETE FROM items WHERE id=?", (iid,))
    if r and r["image"]:
        (config.media_dir() / r["image"]).unlink(missing_ok=True)


def cancel(log_id):
    """Discard a pending log, or undo a logged one: removes what this log created and nothing else."""
    with db.conn() as c:
        log = c.execute("SELECT * FROM outfit_logs WHERE id=?", (log_id,)).fetchone()
        if not log or log["status"] == "cancelled":
            raise LogError(404, "Log not found")
        plan, made, removed = json.loads(log["plan"]), json.loads(log["created"] or "{}"), []
        if log["status"] == "logged":
            if made.get("calendar", True) and log["calendar_id"]:
                c.execute("DELETE FROM calendar WHERE id=?", (log["calendar_id"],))
            oid = log["outfit_id"]
            if made.get("outfit") and oid and c.execute("SELECT 1 FROM calendar WHERE outfit_id=?", (oid,)).fetchone() is None:
                c.execute("DELETE FROM outfits WHERE id=?", (oid,))
            for iid in made.get("items", []):
                if _unused_item(c, iid) and c.execute("SELECT 1 FROM items WHERE id=?", (iid,)).fetchone():
                    _delete_item(c, iid); removed.append(iid)
        c.execute("UPDATE outfit_logs SET status='cancelled' WHERE id=?", (log_id,))
        keep = c.execute("SELECT 1 FROM items WHERE source_image=?", (log["photo"],)).fetchone() is not None
        _drop_files(plan, log["photo"], keep_photo=keep)
    return {"ok": True, "removed_items": removed}


def correct(log_id, item_ids):
    """Fix a logged outfit: replace its garments with exactly `item_ids` (existing closet items). Garments this log created and that are no
    longer used are removed."""
    with db.conn() as c:
        log = c.execute("SELECT * FROM outfit_logs WHERE id=?", (log_id,)).fetchone()
        if not log or log["status"] != "logged":
            raise LogError(404, "Only a recorded outfit can be corrected.")
        ids = list(dict.fromkeys(item_ids))
        rows = {r["id"]: dict(r) for r in c.execute(f"SELECT i.id,i.status,i.name,c.slot FROM items i JOIN categories c ON c.id=i.category WHERE i.id IN ({','.join('?' * len(ids))})", ids)} if ids else {}
        if len(ids) < 2 or set(rows) != set(ids):
            raise LogError(422, "Choose at least two garments that exist in your closet.")
        complete, missing = engine.completeness([{"slot": rows[i]["slot"]} for i in ids])
        old_oid, made = log["outfit_id"], json.loads(log["created"] or "{}")
        for iid in ids:
            if rows[iid]["status"] != "available":
                c.execute("UPDATE items SET status='available' WHERE id=?", (iid,))
        oid = _hooks["save"](c, OutfitIn(item_ids=ids, name="Worn " + date.fromisoformat(log["log_date"]).strftime("%d %b"), notes="Logged from a photo (corrected)."))
        created_now = oid != old_oid and c.execute("SELECT 1 FROM outfit_logs WHERE outfit_id=? AND id!=?", (oid, log_id)).fetchone() is None
        clash = c.execute("SELECT id FROM calendar WHERE date=? AND outfit_id=? AND worn=1 AND id!=?", (log["log_date"], oid, log["calendar_id"])).fetchone()
        if clash:
            raise LogError(409, "That outfit is already recorded as worn on this day.")
        c.execute("UPDATE calendar SET outfit_id=? WHERE id=?", (oid, log["calendar_id"]))
        c.execute("INSERT INTO feedback(signature,action) VALUES(?, 'wear')", (engine.signature(ids),))
        if oid != old_oid and made.get("outfit") and c.execute("SELECT 1 FROM calendar WHERE outfit_id=?", (old_oid,)).fetchone() is None:
            c.execute("DELETE FROM outfits WHERE id=?", (old_oid,))
        removed = []
        for iid in list(made.get("items", [])):
            if iid not in ids and c.execute("SELECT 1 FROM items WHERE id=?", (iid,)).fetchone() and _unused_item(c, iid):
                _delete_item(c, iid); removed.append(iid)
        made["items"] = [i for i in made.get("items", []) if i not in removed]; made["outfit"] = bool(created_now) or (made.get("outfit") and oid == old_oid)
        c.execute("UPDATE outfit_logs SET outfit_id=?, created=? WHERE id=?", (oid, json.dumps(made), log_id))
    return {"complete": complete, "missing": missing, "removed_items": removed}


# ------------------------------------------------------------------ views
def view(log_id):
    with db.conn() as c:
        r = c.execute("SELECT * FROM outfit_logs WHERE id=?", (log_id,)).fetchone()
        if not r:
            raise LogError(404, "Log not found")
        plan = json.loads(r["plan"]); out = {"id": r["id"], "status": r["status"], "date": r["log_date"], "logged_at": r["logged_at"],
                                             "photo_url": f"/api/log-outfit/{r['id']}/photo" if r["photo"] else None, "stages": plan.get("stages", []),
                                             "notices": plan.get("notices", []), "entries": [], "outfit": None, "calendar_id": r["calendar_id"]}
        names = {i["id"]: i for i in _closet(c)}
        for n, e in enumerate(plan["entries"]):
            m = names.get(e.get("item_id"))
            out["entries"].append({"key": e["key"], "name": e["name"], "category": e["category"], "group": e["group"], "group_label": ox.GROUP_LABELS[e["group"]],
                                   "state": e["state"], "confidence": e["confidence"], "colour": e["primary"], "pattern": e["pattern"], "reason": e.get("reason", ""),
                                   "notes": e["uncertain"], "candidates": e.get("candidates", []),
                                   "match": {"id": m["id"], "name": m["name"], "image_url": _img(m["image"])} if m else None,
                                   "cut_url": f"/api/log-outfit/{r['id']}/cut/{n}" if e.get("cut") and r["status"] == "pending" else None})
        if r["status"] == "logged":
            out["outfit"] = _hooks["load"](c, r["outfit_id"])
            made = json.loads(r["created"] or "{}"); out["new_item_ids"] = made.get("items", [])
        out["needs_confirmation"] = r["status"] == "pending"
        return out


def cut_path(log_id, n):
    with db.conn() as c:
        r = c.execute("SELECT plan,status FROM outfit_logs WHERE id=?", (log_id,)).fetchone()
    if not r or r["status"] != "pending":
        return None
    ents = json.loads(r["plan"])["entries"]
    if not (0 <= n < len(ents)) or not ents[n].get("cut"):
        return None
    p = config.private_dir() / ents[n]["cut"]
    return p if p.exists() else None


def photo_path(log_id):
    with db.conn() as c:
        r = c.execute("SELECT photo,status FROM outfit_logs WHERE id=?", (log_id,)).fetchone()
    if not r or r["status"] == "cancelled" or not r["photo"]:
        return None
    p = config.private_dir() / r["photo"]
    return p if p.exists() else None


# ------------------------------------------------------------------ weekly tracker
def week(start: date, today: date | None = None):
    today = today or date.today()
    end = start + timedelta(days=6)
    with db.conn() as c:
        rows = c.execute("SELECT * FROM calendar WHERE worn=1 AND date BETWEEN ? AND ? ORDER BY date,COALESCE(NULLIF(worn_at,''),'') ,id", (start.isoformat(), end.isoformat())).fetchall()
        days = []
        for k in range(7):
            d = start + timedelta(days=k); es = []
            for r in rows:
                if r["date"] != d.isoformat():
                    continue
                o = _hooks["load"](c, r["outfit_id"])
                es.append({"calendar_id": r["id"], "outfit_id": o["id"], "name": o.get("name") or f"Outfit {o['id']}", "worn_at": r["worn_at"] or None,
                           "from_photo": bool(r["log_id"]), "log_id": r["log_id"], "wear_count": o["wear_count"], "items": [
                               {"id": i["id"], "name": i["name"], "category": i["category"], "image_url": i.get("image_url")} for i in o["items"]]})
            days.append({"date": d.isoformat(), "entries": es, "missing": d <= today and not es, "future": d > today})
        since = (today - timedelta(days=29)).isoformat()
        freq = []
        for r in c.execute("""SELECT i.id,i.name,i.category,i.image,i.status,
                SUM(cal.date BETWEEN ? AND ?) AS wk, COUNT(*) AS n30, MAX(cal.date) AS last
              FROM calendar cal JOIN outfit_items oi ON oi.outfit_id=cal.outfit_id JOIN items i ON i.id=oi.item_id
              WHERE cal.worn=1 AND cal.date BETWEEN ? AND ? GROUP BY i.id ORDER BY n30 DESC, last DESC, i.id""",
                           (start.isoformat(), end.isoformat(), since, max(today, end).isoformat())):
            freq.append({"item_id": r["id"], "name": r["name"], "category": r["category"], "image_url": _img(r["image"]), "this_week": r["wk"] or 0, "last_30_days": r["n30"], "last_worn": r["last"]})
        reps = []
        for r in c.execute("""SELECT outfit_id, COUNT(*) n, GROUP_CONCAT(date) ds FROM calendar WHERE worn=1 AND date BETWEEN ? AND ?
                              GROUP BY outfit_id HAVING n>1 ORDER BY n DESC""", (since, max(today, end).isoformat())):
            o = _hooks["load"](c, r["outfit_id"])
            reps.append({"outfit_id": r["outfit_id"], "name": o.get("name") or f"Outfit {r['outfit_id']}", "times": r["n"], "dates": sorted(r["ds"].split(","))})
        worn_days = sum(1 for d in days if d["entries"])
    return {"start": start.isoformat(), "end": end.isoformat(), "days": days, "garment_frequency": freq, "repeated_outfits": reps,
            "totals": {"days_logged": worn_days, "days_missing": sum(1 for d in days if d["missing"]), "outfits": sum(len(d["entries"]) for d in days),
                       "photo_logs": sum(1 for d in days for e in d["entries"] if e["from_photo"])}}


def diary(month: date, today: date | None = None):
    """One calendar month of the outfit diary: every day with what was worn (or planned), straight from the calendar and outfit records."""
    today = today or date.today()
    first = month.replace(day=1)
    nxt = (first + timedelta(days=32)).replace(day=1)
    last = nxt - timedelta(days=1)
    with db.conn() as c:
        by = {}
        for r in c.execute("SELECT * FROM calendar WHERE date BETWEEN ? AND ? ORDER BY date, id", (first.isoformat(), last.isoformat())):
            o = _hooks["load"](c, r["outfit_id"])
            by.setdefault(r["date"], []).append({
                "calendar_id": r["id"], "outfit_id": o["id"], "name": o.get("name") or f"Outfit {o['id']}", "worn": bool(r["worn"]), "worn_at": r["worn_at"] or None,
                "from_photo": bool(r["log_id"]), "log_id": r["log_id"], "notes": r["notes"] or "",
                "items": [{"id": i["id"], "name": i["name"], "category": i["category"], "image_url": i.get("image_url")} for i in o["items"]]})
    days = [{"date": (first + timedelta(days=k)).isoformat(), "entries": by.get((first + timedelta(days=k)).isoformat(), [])} for k in range((last - first).days + 1)]
    worn = [d for d in days if any(e["worn"] for e in d["entries"])]
    return {"month": first.strftime("%Y-%m"), "today": today.isoformat(), "days": days, "weekday_of_first": first.weekday(),
            "totals": {"days_worn": len(worn), "outfits_worn": sum(1 for d in days for e in d["entries"] if e["worn"]),
                       "days_missing": sum(1 for d in days if d["date"] <= today.isoformat() and not any(e["worn"] for e in d["entries"]))}}
