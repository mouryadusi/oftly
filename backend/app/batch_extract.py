"""Batch outfit recognition: many photos -> ONE background job -> one reviewable set of drafts -> one batch confirmation.

Design (all state lives in the signed-in account's own private folder, so one account can never see another's job, photo or draft):
  create_job()  validates and stores the photos privately, writes `jobs/<id>.json` and queues the work. It returns at once.
  process_job() runs on a small worker pool: photo by photo it calls outfit_extract.extract_photo(stage=True) (drafts only, nothing enters the closet),
                then drops drafts that duplicate a draft from an EARLIER photo in the same job. The job file is updated after every photo, so the app can poll progress.
  status()      progress, counts and the drafts grouped by photo and by outfit.
  confirm()     the only place drafts become closet items. Idempotent per draft (a double tap or a retry never creates a second item), serialised per job,
                re-checks duplicates against the closet, and reports every draft individually so a partial failure can be retried for just the failed ones.
  cancel()      discards the unconfirmed drafts, the stored photos and the job.
Limits: MAX_PHOTOS photos, MAX_TOTAL_BYTES per job, MAX_ACTIVE jobs per account, jobs expire after JOB_MAX_AGE."""
import json
import os
import re
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor

from . import config, db, outfit_extract as ox, service

MAX_PHOTOS = 20
MAX_TOTAL_BYTES = 60 * 1024 * 1024
MAX_ACTIVE = 2
JOB_MAX_AGE = 24 * 3600
_ID = re.compile(r"^[0-9a-f]{32}$")
_POOL = ThreadPoolExecutor(max_workers=int(os.environ.get("OFTLY_BATCH_WORKERS", "2") or 2), thread_name_prefix="oftly-batch")
_locks: dict[str, threading.Lock] = {}
_locks_guard = threading.Lock()


class JobError(Exception):
    def __init__(self, status, message):
        super().__init__(message); self.status, self.message = status, message


def _lock(job_id):
    with _locks_guard:
        return _locks.setdefault(job_id, threading.Lock())


def _jobs_dir():
    d = config.private_dir() / "jobs"; d.mkdir(parents=True, exist_ok=True); return d


def _path(job_id):
    if not isinstance(job_id, str) or not _ID.match(job_id):
        raise JobError(404, "That batch was not found.")
    return _jobs_dir() / f"{job_id}.json"            # the account's own folder: another account's id simply does not exist here


def _load(job_id):
    p = _path(job_id)
    if not p.exists():
        raise JobError(404, "That batch was not found.")
    return json.loads(p.read_text())


def _save(job):
    p = _path(job["id"]); tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(job)); tmp.replace(p)


def _photo_file(job_id, n):
    return _jobs_dir() / f"{job_id}_{n}.bin"


def group_outfits(items):
    """Garments whose horizontal extents overlap belong to one outfit (a worn outfit is a vertical stack); disjoint extents are separate people/outfits.
    Heuristic by design (no person detector): items without a box share one group. Returns a list of lists of indexes."""
    boxed = [(i, it.get("box")) for i, it in enumerate(items) if it.get("box")]
    loose = [i for i, it in enumerate(items) if not it.get("box")]
    boxed.sort(key=lambda t: t[1][0])
    groups, edge = [], None
    for i, b in boxed:
        if groups and b[0] < edge:                      # overlaps the running group
            groups[-1].append(i); edge = max(edge, b[2])
        else:
            groups.append([i]); edge = b[2]
    if loose:
        if groups:
            groups[0].extend(loose)
        else:
            groups.append(loose)
    return groups


def create_job(photos, run_inline=False):
    """photos: [(filename, bytes)]. Returns the job summary immediately; the work runs in the background."""
    if not photos or len(photos) > MAX_PHOTOS:
        raise JobError(422, f"Send between 1 and {MAX_PHOTOS} photos at a time.")
    if sum(len(b) for _, b in photos) > MAX_TOTAL_BYTES:
        raise JobError(413, "That is more than 60 MB of photos in one go. Send fewer photos at a time.")
    st = ox.status()
    if not st["available"]:
        raise JobError(503, st["reason"])
    purge_old()
    active = [j for j in list_jobs() if j["status"] in ("queued", "running")]
    if len(active) >= MAX_ACTIVE:
        raise JobError(429, "Two batches are already being processed. Wait for one to finish.")
    job_id = uuid.uuid4().hex
    job = {"id": job_id, "created": time.time(), "status": "queued", "uid": config.current_uid(), "confirmed": {}, "cancelled": False,
           "photos": [{"index": i, "filename": (fn or "")[:120], "status": "queued", "message": "", "items": [], "stages": []} for i, (fn, _) in enumerate(photos)]}
    for i, (_, data) in enumerate(photos):
        _photo_file(job_id, i).write_bytes(data)
    _save(job)
    if run_inline:
        process_job(config.current_uid(), job_id)
    else:
        uid = config.current_uid()
        _POOL.submit(process_job, uid, job_id)
    return summary(_load(job_id))


def process_job(uid, job_id):
    """Worker entry. Sets the account context for this thread, so everything it touches is that account's own."""
    tok = config.set_user(uid)
    try:
        job = _load(job_id)
        job["status"] = "running"; _save(job)
        seen = []      # (category, cut_dhash, photo_number) of drafts kept so far in this job
        for ph in job["photos"]:
            job = _load(job_id)
            if job.get("cancelled"):
                break
            ph = job["photos"][ph["index"]]; ph["status"] = "processing"; _save(job)
            f = _photo_file(job_id, ph["index"])
            try:
                res = ox.extract_photo(f.read_bytes(), ph["filename"], stage=True)
            except Exception as e:                                  # one bad photo never stops the others
                res = {"status": "failed", "message": f"This photo could not be processed ({type(e).__name__}).", "stages": [], "items": []}
            finally:
                f.unlink(missing_ok=True)                           # the raw upload is not kept once it has been analysed
            kept = []
            for it in res["items"]:
                if it["status"] == "staged":
                    rec = _rec(it["stage_token"])
                    match = next((s for s in seen if rec and s[0] == rec["category"] and ox.hamming(s[1], rec["cdh"]) <= 6), None)
                    if match:
                        ox.discard_staged([it["stage_token"]])
                        it = {**it, "status": "duplicate", "stage_token": None, "reason": f"Same piece as one from photo {match[2] + 1}"}
                    elif rec:
                        seen.append((rec["category"], rec["cdh"], ph["index"]))
                kept.append(it)
            job = _load(job_id)
            if job.get("cancelled"):
                ox.discard_staged([i["stage_token"] for i in kept if i.get("stage_token")])
                break
            ph = job["photos"][ph["index"]]
            ph.update(status="done" if res["status"] in ("staged", "duplicate", "nothing") else "failed", message=res.get("message", ""), items=kept, stages=res.get("stages", []), outfit=res.get("outfit"))
            if res["status"] == "nothing":
                ph["status"] = "nothing"
            if res["status"] == "failed" and not kept:
                ph["status"] = "failed"
            _save(job)
        job = _load(job_id)
        job["status"] = "cancelled" if job.get("cancelled") else "done"; _save(job)
        if job["status"] == "done" and auto_add_enabled():
            _auto_add(job_id)
    except JobError:
        pass
    finally:
        config.reset_user(tok)


AUTO_MIN_CONFIDENCE = 0.85


def auto_add_enabled():
    """Confident items are added without a tap ONLY when a measured evaluation of the running model has passed the claims gate. Until then
    (no labelled evaluation exists yet) every draft waits for the person: an unmeasured model's confidence is not a fact."""
    try:
        ev = ox.status().get("evaluation")
    except Exception:
        return False
    return bool(ev and ev.get("claims_allowed"))


def _auto_add(job_id):
    job = _load(job_id)
    eligible = [i["stage_token"] for p in job["photos"] for i in p["items"]
                if i.get("status") == "staged" and not i.get("needs_confirmation") and float(i.get("confidence") or 0) >= AUTO_MIN_CONFIDENCE
                and i["stage_token"] not in job["confirmed"]]
    if not eligible:
        return
    confirm(job_id, [{"token": t} for t in eligible])
    job = _load(job_id)
    job["auto_added"] = [job["confirmed"][t] for t in eligible if t in job["confirmed"]]; _save(job)


def _rec(token):
    f = ox._sidecar(token)
    try:
        return json.loads(f.read_text()) if f and f.exists() else None
    except Exception:
        return None


def summary(job):
    photos = job["photos"]
    done = sum(1 for p in photos if p["status"] in ("done", "failed", "nothing"))
    out_photos = []
    outfits = garments = 0
    for p in photos:
        staged = [i for i in p["items"] if i.get("status") == "staged" and i["stage_token"] not in job["confirmed"]]
        groups = group_outfits(p["items"]) if p["items"] else []
        n_out = len({gi for gi, g in enumerate(groups) if any(p["items"][k].get("status") in ("staged", "saved") for k in g)})
        outfits += n_out; garments += sum(1 for i in p["items"] if i.get("status") == "staged")
        out_photos.append({**p, "outfits": [{"index": gi, "items": g} for gi, g in enumerate(groups)], "remaining": len(staged)})
    return {"job_id": job["id"], "status": job["status"], "total": len(photos), "done": done, "outfits": outfits, "garments": garments,
            "confirmed": len(job["confirmed"]), "photos": out_photos,
            "auto_add_enabled": auto_add_enabled(), "auto_added": job.get("auto_added", [])}


def status(job_id):
    return summary(_load(job_id))


def list_jobs():
    out = []
    for f in _jobs_dir().glob("*.json"):
        try:
            j = json.loads(f.read_text()); out.append({"id": j["id"], "status": j["status"], "created": j["created"]})
        except Exception:
            continue
    return out


def confirm(job_id, entries, allow_duplicates=False):
    """entries: [{token, name?, category?, primary_color?}]. Every entry gets its own result:
       saved | already_saved (a repeat of an earlier confirm: same item returned, nothing created) | duplicate | failed (stays a draft: retry just those)."""
    job = _load(job_id)
    tokens_in_job = {i["stage_token"] for p in job["photos"] for i in p["items"] if i.get("stage_token")}
    results = []
    with _lock(job_id):
        job = _load(job_id)
        todo = []
        for e in entries:
            t = e.get("token")
            if t not in tokens_in_job:
                results.append({"token": t, "status": "failed", "reason": "That item does not belong to this batch."}); continue
            if t in job["confirmed"]:
                with db.conn() as c:
                    row = c.execute(service.ITEM_SELECT + " WHERE i.id=?", (job["confirmed"][t],)).fetchone()
                results.append({"token": t, "status": "already_saved", "item": service.row_to_item(row) if row else None}); continue
            todo.append(e)
        with db.conn() as c:
            known = [(r["category"], r["cut_dhash"], r["id"]) for r in c.execute("SELECT category,cut_dhash,id FROM items WHERE cut_dhash!=''")]
        ready = []
        for e in todo:
            rec = _rec(e["token"])
            if rec and not allow_duplicates:
                cat = e.get("category") or rec["category"]
                same = next((k for k in known if k[0] == cat and ox.hamming(k[1], rec["cdh"]) <= 6), None)
                if same:
                    with db.conn() as c:
                        row = c.execute(service.ITEM_SELECT + " WHERE i.id=?", (same[2],)).fetchone()
                    results.append({"token": e["token"], "status": "duplicate", "reason": "A matching item is already in your closet.", "item": service.row_to_item(row) if row else None})
                    continue
            ready.append(e)
        for r in ox.confirm_staged(ready):
            results.append(r)
            if r["status"] == "saved":
                job["confirmed"][r["token"]] = r["item"]["id"]
        _save(job)
    order = {e.get("token"): n for n, e in enumerate(entries)}
    results.sort(key=lambda r: order.get(r["token"], 0))
    return {"results": results, "saved": sum(r["status"] == "saved" for r in results), "already_saved": sum(r["status"] == "already_saved" for r in results),
            "duplicates": sum(r["status"] == "duplicate" for r in results), "failed": sum(r["status"] == "failed" for r in results)}


def cancel(job_id):
    """Discards every unconfirmed draft, any stored photos and the job record. Items already confirmed stay in the closet."""
    job = _load(job_id)
    job["cancelled"] = True; _save(job)
    ox.discard_staged([i["stage_token"] for p in job["photos"] for i in p["items"] if i.get("stage_token") and i["stage_token"] not in job["confirmed"]])
    for p in job["photos"]:
        _photo_file(job_id, p["index"]).unlink(missing_ok=True)
    if job["status"] not in ("queued", "running"):
        _path(job_id).unlink(missing_ok=True)
    return {"cancelled": True}


def purge_old(max_age=JOB_MAX_AGE):
    n = 0
    for f in _jobs_dir().glob("*.json"):
        try:
            j = json.loads(f.read_text())
            if time.time() - j["created"] > max_age and j["status"] not in ("queued", "running"):
                ox.discard_staged([i["stage_token"] for p in j["photos"] for i in p["items"] if i.get("stage_token") and i["stage_token"] not in j["confirmed"]])
                f.unlink(missing_ok=True); n += 1
        except Exception:
            continue
    for f in _jobs_dir().glob("*.bin"):
        if time.time() - f.stat().st_mtime > max_age:
            f.unlink(missing_ok=True)
    return n
