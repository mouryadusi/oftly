"""OFTLY API (FastAPI). Local single-user app; also serves the frontend and uploaded media."""
import io
import json
import sqlite3
import tempfile
import zipfile
from contextlib import asynccontextmanager
from datetime import date, timedelta
from pathlib import Path
from typing import Optional

from fastapi import Body, FastAPI, File, Form, Header, HTTPException, Query, Request, UploadFile
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, ValidationError

import mimetypes
mimetypes.add_type("application/manifest+json", ".webmanifest")
from starlette.concurrency import run_in_threadpool
from . import batch_extract, verdict, apple_signin, google_signin, idempotency, outfit_extract, outfit_log, seclog, recognise, auth, config, db, demo, editorial, engine, faceoff, request as stylist_request, images, importer, inspiration, intelligence, security, styling, weather, wardrobe_insights
from .service import FIELDS, LIST_F, PREF_DEFAULTS, build_ctx, insert_item, load_items, load_prefs, public, style_me
from . import service
from .config import ROOT, media_dir
from .models import (SAFE_IMG, CalendarIn, CategoryIn, FeedbackIn, ItemIn, OutfitCtx, OutfitIn, UrlIn, WearIn)

@asynccontextmanager
async def lifespan(_):
    import logging
    log = logging.getLogger("oftly")
    with auth.acct() as c:          # create the accounts database on first start
        n = c.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    st = config.storage_status()
    log.warning("startup: storage=%s accounts=%d", st["state"], n)       # a sudden drop to 0 after a deploy means the data folder was not durable
    if st["state"] == "unverified":
        log.warning("The data folder %s is on a hosted platform but is not a mounted persistent disk or volume. Accounts and wardrobes WILL BE LOST "
                    "on the next deploy or restart. Attach a persistent disk at that path (see docs/PRODUCTION_DEPLOYMENT.md), or set "
                    "OFTLY_STORAGE_PERSISTENT=1 if it already is durable.", config.data_dir())
    yield

DEBUG = config.flag("DEBUG")
app = FastAPI(title="OFTLY API", version="2.0.0", lifespan=lifespan,
              docs_url="/docs" if DEBUG else None, redoc_url=None, openapi_url="/openapi.json" if DEBUG else None,
              description="OFTLY wardrobe and outfit API. Every route except /api/auth/*, /api/health requires a signed-in session.")
app.include_router(auth.router)
app.include_router(apple_signin.router)
app.include_router(google_signin.router)
# order matters: the last middleware added is the outermost. LocalGuard (host/origin/headers) -> BodyLimit -> AuthGuard -> app
app.add_middleware(auth.AuthGuard)
app.add_middleware(security.BodyLimit)
app.add_middleware(security.LocalGuard)
seclog.setup()


@app.exception_handler(Exception)
async def unhandled(request, exc):
    import logging
    logging.getLogger("oftly").exception("Unhandled error on %s %s", request.method, request.url.path)     # details stay in the server log
    from starlette.responses import JSONResponse
    return JSONResponse({"detail": "Something went wrong on our side. Please try again."}, status_code=500)

# ---------- helpers ----------
def get_item(c, iid):
    rows = load_items(c, " WHERE i.id=?", (iid,))
    if not rows:
        raise HTTPException(404, "Item not found")
    return rows[0]

def check_item(c, m: ItemIn):
    if not c.execute("SELECT 1 FROM categories WHERE id=?", (m.category,)).fetchone():
        raise HTTPException(422, f"Unknown category '{m.category}'")
    if m.image and not (media_dir() / m.image).is_file():
        raise HTTPException(422, "Image not found; upload it first")

def validation_error(e: ValidationError):
    return HTTPException(422, json.loads(e.json()))

def drop_image_if_unused(c, name):
    if name and not c.execute("SELECT 1 FROM items WHERE image=?", (name,)).fetchone():
        images.remove_image(name)

def cleanup_outfits(c):
    """Remove outfits that no longer have at least two items (e.g. after deleting an item)."""
    c.execute("""DELETE FROM outfits WHERE id NOT IN (SELECT outfit_id FROM outfit_items GROUP BY outfit_id HAVING COUNT(*)>=2)""")

def check_ids(c, ids, need_available=True):
    if len(set(ids)) != len(ids):
        raise HTTPException(422, "An outfit cannot contain the same item twice")
    items = load_items(c, f" WHERE i.id IN ({','.join('?' * len(ids))})", ids)
    if len(items) != len(ids):
        raise HTTPException(422, "One or more items do not exist")
    if need_available and any(i["status"] != "available" for i in items):
        raise HTTPException(422, "Unavailable items (laundry/retired) cannot be used")
    return items

def load_outfit(c, oid):
    r = c.execute("SELECT * FROM outfits WHERE id=?", (oid,)).fetchone()
    if not r:
        raise HTTPException(404, "Outfit not found")
    ids = [x[0] for x in c.execute("SELECT item_id FROM outfit_items WHERE outfit_id=?", (oid,))]
    items = engine.sort_items(load_items(c, f" WHERE i.id IN ({','.join('?' * len(ids))})", ids)) if ids else []
    d = dict(r)
    complete, missing = engine.completeness(items)
    d.update(favorite=bool(d["favorite"]), items=items, item_ids=[i["id"] for i in items],
             signature=engine.signature(ids), all_available=all(i["status"] == "available" for i in items), complete=complete, missing=missing,
             wear_count=c.execute("SELECT COUNT(*) FROM calendar WHERE outfit_id=? AND worn=1", (oid,)).fetchone()[0])
    return d

def save_outfit(c, m: OutfitIn):
    items = check_ids(c, m.item_ids)
    sig = engine.signature(m.item_ids)
    for r in c.execute("SELECT id FROM outfits"):          # same combination already saved -> reuse it
        if engine.signature([x[0] for x in c.execute("SELECT item_id FROM outfit_items WHERE outfit_id=?", (r["id"],))]) == sig:
            return r["id"]
    cur = c.execute("INSERT INTO outfits(name,notes,score,reason) VALUES(?,?,?,?)", (m.name, m.notes, m.score, m.reason))
    c.executemany("INSERT INTO outfit_items VALUES(?,?)", [(cur.lastrowid, i["id"]) for i in items])
    c.execute("INSERT INTO feedback(signature,action) VALUES(?, 'save')", (sig,))
    return cur.lastrowid

def cal_entry(c, r):
    d = dict(r)
    d["worn"] = bool(d["worn"])
    d["outfit"] = load_outfit(c, r["outfit_id"])
    return d

async def read_upload(file: UploadFile):
    data = await file.read(images.MAX_BYTES + 1)
    try:
        return images.save_upload(data)
    except images.UploadError as e:
        raise HTTPException(e.status, str(e))

# ---------- meta ----------
@app.get("/api/health")
def health():
    return {"status": "ok", "app": "OFTLY", "version": app.version}

@app.get("/api/ready")
def ready():
    """Readiness for load balancers: the accounts database and the data folder are usable. Public, and reveals nothing about any account."""
    try:
        with auth.acct() as c:
            c.execute("SELECT 1").fetchone()
        probe = config.data_dir() / ".ready"
        probe.write_text("ok")
    except Exception:
        raise HTTPException(503, "Not ready")
    if not config.storage_ok():
        raise HTTPException(503, "Storage is not durable")      # only when OFTLY_REQUIRE_PERSISTENT_STORAGE=1 and the folder is not a mount or confirmed
    return {"status": "ready"}

@app.get("/api/categories")
def categories():
    with db.conn() as c:
        return [dict(r) for r in c.execute("SELECT id,label,slot,parent FROM categories ORDER BY sort,label")]

# Categories a person with this profile sees first. Never a restriction: everything stays available and can be restored in Settings.
DEFAULT_HIDDEN = {"male": ["skirts", "dresses"], "female": [], "other": []}

@app.get("/api/categories/personalise")
def categories_personalise(gender: str = Query("", max_length=20)):
    return {"gender": gender, "hidden_categories": DEFAULT_HIDDEN.get(gender, [])}

@app.post("/api/categories", status_code=201)
def add_category(m: CategoryIn):
    with db.conn() as c:
        if c.execute("SELECT 1 FROM categories WHERE id=?", (m.id,)).fetchone():
            raise HTTPException(409, "Category already exists")
        c.execute("INSERT INTO categories(id,label,slot,sort) VALUES(?,?,?,(SELECT COALESCE(MAX(sort),0)+1 FROM categories))", (m.id, m.label, m.slot))
    return m

@app.get("/api/summary")
def summary():
    with db.conn() as c:
        one = lambda q: c.execute(q).fetchone()[0]
        return {"total": one("SELECT COUNT(*) FROM items"), "available": one("SELECT COUNT(*) FROM items WHERE status='available'"),
                "laundry": one("SELECT COUNT(*) FROM items WHERE status='laundry'"), "favorites": one("SELECT COUNT(*) FROM items WHERE favorite=1"),
                "demo": one("SELECT COUNT(*) FROM items WHERE is_demo=1"), "saved_outfits": one("SELECT COUNT(*) FROM outfits"),
                "by_category": {r["category"]: r["n"] for r in c.execute("SELECT category, COUNT(*) n FROM items GROUP BY category")}}

@app.get("/api/facets")
def facets():
    with db.conn() as c:
        col = lambda f: [r[0] for r in c.execute(f"SELECT DISTINCT {f} FROM items WHERE {f}!='' ORDER BY {f}")]
        return {"colors": col("primary_color"), "brands": col("brand"), "styles": col("style")}

# ---------- items ----------
SORTS = {"recent": "i.id DESC", "name": "i.name COLLATE NOCASE", "most_worn": "wear_count DESC, i.id DESC", "least_worn": "wear_count ASC, i.id DESC"}

def like_escape(v: str) -> str:
    """Treat %, _ and \\ in a search box as plain characters, not SQL wildcards."""
    return v.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")

@app.get("/api/items")
def list_items(q: str = "", category: str = "", color: str = "", brand: str = "", style: str = "", occasion: str = "",
               season: str = "", favorite: Optional[bool] = None, status: str = "", sort: str = "recent",
               unworn_days: int = Query(0, ge=0, le=3650), palette: str = Query("", pattern="^(neutral|colour)?$"),
               min_formality: int = Query(0, ge=0, le=5), section: str = Query("", pattern="^(clothes|shoes|accessories)?$"),
               page: int = Query(1, ge=1, le=100_000), page_size: int = Query(24, ge=1, le=100)):
    if status and status not in ("available", "laundry", "retired"):
        raise HTTPException(422, "status must be available, laundry or retired")
    if sort not in SORTS:
        raise HTTPException(422, "sort must be one of: " + ", ".join(SORTS))
    w, p = [], []
    if q:
        w.append("(i.name LIKE ? ESCAPE '\\' OR i.brand LIKE ? ESCAPE '\\' OR i.description LIKE ? ESCAPE '\\' OR i.subcategory LIKE ? ESCAPE '\\')")
        p += [f"%{like_escape(q)}%"] * 4
    if category:
        with db.conn() as c0:                                   # a parent category (Accessories) also covers its children; "a,b,c" selects a group (Tops, Bottoms)
            ids = []
            for cat in [x.strip() for x in category.split(",") if x.strip()][:12]:
                ids += [cat] + [r["id"] for r in c0.execute("SELECT id FROM categories WHERE parent=?", (cat,))]
        w.append(f"i.category IN ({','.join('?' * len(ids))})")
        p += ids
    if section:                                                 # clothes | shoes | accessories, decided by each category's slot
        slots = service.SLOTS_OF_SECTION[section]
        w.append(f"i.category IN (SELECT id FROM categories WHERE slot IN ({','.join('?' * len(slots))}))")
        p += slots
    for col, val in (("i.style", style.lower()), ("i.status", status)):
        if val:
            w.append(f"{col}=?")
            p.append(val)
    if color:
        w.append("(i.primary_color=? OR i.secondary_colors LIKE ? ESCAPE '\\')")
        p += [color.lower(), f'%"{like_escape(color.lower())}"%']
    if brand:
        w.append("i.brand LIKE ? ESCAPE '\\'")
        p.append(f"%{like_escape(brand)}%")
    for col, val in (("i.occasions", occasion), ("i.seasons", season)):
        if val:
            w.append(f"{col} LIKE ? ESCAPE '\\'")
            p.append(f'%"{like_escape(val.lower())}"%')
    if favorite is not None:
        w.append("i.favorite=?")
        p.append(int(favorite))
    if unworn_days:        # not worn in the last N days (including never worn)
        w.append("NOT EXISTS (SELECT 1 FROM calendar cal JOIN outfit_items oi ON oi.outfit_id=cal.outfit_id WHERE oi.item_id=i.id AND cal.worn=1 AND cal.date>=?)")
        p.append((date.today() - timedelta(days=unworn_days)).isoformat())
    if palette:
        marks = ",".join("?" * len(engine.NEUTRAL))
        w.append(f"i.primary_color {'IN' if palette == 'neutral' else 'NOT IN'} ({marks}) AND i.primary_color!=''")
        p += sorted(engine.NEUTRAL)
    if min_formality:
        w.append("i.formality>=?")
        p.append(min_formality)
    where = " WHERE " + " AND ".join(w) if w else ""
    order = SORTS[sort]
    with db.conn() as c:
        total = c.execute(f"SELECT COUNT(*) FROM items i{where}", p).fetchone()[0]
        items = load_items(c, f"{where} ORDER BY {order} LIMIT ? OFFSET ?", p + [page_size, (page - 1) * page_size])
    return {"items": items, "total": total, "page": page, "pages": max(1, -(-total // page_size))}

@app.post("/api/items", status_code=201)
def create_item(m: ItemIn, idempotency_key: Optional[str] = Header(None, alias="Idempotency-Key")):
    def go():
        with db.conn() as c:
            check_item(c, m)
            return get_item(c, insert_item(c, m))
    return idempotency.once(idempotency_key, "POST /api/items", m.model_dump(mode="json"), go)

@app.get("/api/items/{iid}")
def read_item(iid: int):
    with db.conn() as c:
        return get_item(c, iid)

@app.get("/api/items/{iid}/usage")
def item_usage(iid: int):
    """Where a garment is used: the saved outfits that contain it and the days it was worn (newest first, at most 60)."""
    with db.conn() as c:
        get_item(c, iid)
        outfits = [dict(r) for r in c.execute("SELECT o.id, o.name, o.favorite, (SELECT COUNT(*) FROM outfit_items x WHERE x.outfit_id=o.id) AS pieces FROM outfits o JOIN outfit_items oi ON oi.outfit_id=o.id WHERE oi.item_id=? ORDER BY o.id DESC LIMIT 60", (iid,))]
        wears = [dict(r) for r in c.execute("SELECT cal.date, cal.outfit_id, cal.id AS calendar_id FROM calendar cal JOIN outfit_items oi ON oi.outfit_id=cal.outfit_id WHERE oi.item_id=? AND cal.worn=1 ORDER BY cal.date DESC, cal.id DESC LIMIT 60", (iid,))]
    return {"outfits": [{"id": o["id"], "name": o["name"] or f"Outfit {o['id']}", "favorite": bool(o["favorite"]), "pieces": o["pieces"]} for o in outfits], "wears": wears}

@app.patch("/api/items/{iid}")
def update_item(iid: int, patch: dict = Body(...)):
    with db.conn() as c:
        cur = get_item(c, iid)
        unknown = set(patch) - set(FIELDS)
        if unknown:
            raise HTTPException(422, f"Unknown fields: {sorted(unknown)}")
        try:
            m = ItemIn(**{**{f: cur[f] for f in FIELDS}, **patch})
        except ValidationError as e:
            raise validation_error(e)
        check_item(c, m)
        d = m.model_dump()
        c.execute(f"UPDATE items SET {','.join(f + '=?' for f in FIELDS)} WHERE id=?",
                  [json.dumps(d[f]) if f in LIST_F else d[f] for f in FIELDS] + [iid])
        if cur["image"] != m.image:
            drop_image_if_unused(c, cur["image"])
        return get_item(c, iid)

@app.delete("/api/items/{iid}", status_code=204)
def delete_item(iid: int):
    with db.conn() as c:
        cur = get_item(c, iid)
        c.execute("DELETE FROM items WHERE id=?", (iid,))
        cleanup_outfits(c)
        drop_image_if_unused(c, cur["image"])
        outfit_extract.drop_source_if_unused(c, cur.get("source_image"))

@app.post("/api/uploads", status_code=201)
async def upload(file: UploadFile = File(...)):
    auth.throttle(f"upload:{config.current_uid()}", 60, 60)                                   # 60 uploads/minute/user
    if sum(1 for _ in media_dir().glob("*.jpg")) >= int(config.env("MAX_PHOTOS", 1000)):
        raise HTTPException(413, "Photo limit reached. Delete some photos first.")
    name, color = await read_upload(file)
    rec = recognise.classify((media_dir() / name).read_bytes())          # {"available": false, ...} when no model is configured; a suggestion only, never applied silently
    from . import colour
    from PIL import Image
    with Image.open(media_dir() / name) as im:
        report = colour.analyse(im)                      # confidence + alternatives: the app asks the person when this says uncertain
    return {"image": name, "image_url": f"/media/{name}", "suggested_color": report["name"] or color, "colour": report, "recognition": rec}

@app.get("/api/extract/status")
def extract_status():
    return outfit_extract.status()

@app.post("/api/extract")
async def extract_outfits(files: list[UploadFile] = File(...), stage: bool = Query(False)):
    """One or more outfit photos -> each analysed on its own -> every identified item saved to the closet (see outfit_extract.py)."""
    auth.throttle(f"extract:{config.current_uid()}", 12, 60)
    if not files or len(files) > 6:
        raise HTTPException(422, "Send between 1 and 6 photos at a time.")
    st = outfit_extract.status()
    if not st["available"]:
        raise HTTPException(503, st["reason"])
    photos = []
    for f in files:
        data = await f.read(outfit_extract.MAX_PHOTO_BYTES + 1)
        if len(data) > outfit_extract.MAX_PHOTO_BYTES:
            photos.append({"filename": f.filename or "", "status": "failed", "message": "Photo is larger than 8 MB.", "stages": [], "items": []})
        else:
            photos.append(await run_in_threadpool(outfit_extract.extract_photo, data, f.filename or "", stage))
    items = [i for p in photos for i in p["items"]]
    return {"photos": photos, "staged": sum(i["status"] == "staged" for i in items), "saved": sum(i["status"] == "saved" for i in items), "duplicates": sum(i["status"] == "duplicate" for i in items),
            "failed": sum(i["status"] == "failed" for i in items) + sum(1 for p in photos if p["status"] in ("failed", "nothing") and not p["items"])}

class StagedEntry(BaseModel):
    token: str = Field(max_length=64)
    name: Optional[str] = Field(None, max_length=120)
    category: Optional[str] = Field(None, max_length=40)
    primary_color: Optional[str] = Field(None, max_length=40)
    category_confirmed: bool = False       # the person looked at an uncertain category and accepted or chose it


class ConfirmIn(BaseModel):
    items: list[StagedEntry] = Field(max_length=40)


class DiscardIn(BaseModel):
    tokens: list[str] = Field(max_length=40)


@app.post("/api/extract/confirm")
def extract_confirm(body: ConfirmIn):
    """Review flow: only the drafts the person confirmed (with any corrections) become closet items."""
    auth.throttle(f"extract-confirm:{config.current_uid()}", 30, 60)
    res = outfit_extract.confirm_staged([e.model_dump() for e in body.items])
    return {"results": res, "saved": sum(r["status"] == "saved" for r in res), "failed": sum(r["status"] == "failed" for r in res)}


@app.post("/api/extract/discard")
def extract_discard(body: DiscardIn):
    return {"discarded": outfit_extract.discard_staged(body.tokens)}


def _batch(fn, *a, **k):
    try:
        return fn(*a, **k)
    except batch_extract.JobError as e:
        raise HTTPException(e.status, e.message)


class BatchConfirmIn(BaseModel):
    items: list[StagedEntry] = Field(max_length=120)
    allow_duplicates: bool = False
    log_wear: bool = True                   # a photo of someone wearing an outfit is recorded as worn today; the response says so and the wear can be removed


@app.post("/api/extract/jobs", status_code=202)
async def extract_job_create(files: list[UploadFile] = File(...)):
    """Batch recognition: up to 20 photos in ONE request become one background job. Returns at once; poll GET /api/extract/jobs/{id}. Nothing is saved to the closet."""
    auth.throttle(f"extract-job:{config.current_uid()}", 6, 600)
    photos = []
    for f in files[:batch_extract.MAX_PHOTOS + 1]:
        data = await f.read(outfit_extract.MAX_PHOTO_BYTES + 1)
        if len(data) > outfit_extract.MAX_PHOTO_BYTES:
            raise HTTPException(413, f"{(f.filename or 'A photo')[:60]} is larger than 8 MB.")
        photos.append((f.filename or "", data))
    return await run_in_threadpool(_batch, batch_extract.create_job, photos)


@app.get("/api/extract/jobs/{job_id}")
def extract_job_status(job_id: str):
    return _batch(batch_extract.status, job_id)


@app.post("/api/extract/jobs/{job_id}/confirm")
def extract_job_confirm(job_id: str, body: BatchConfirmIn):
    """ADD ALL TO CLOSET: the confirmed drafts (with any corrections) become closet items in one call. Safe to repeat: nothing is created twice."""
    auth.throttle(f"extract-job-confirm:{config.current_uid()}", 30, 60)
    res = _batch(batch_extract.confirm, job_id, [e.model_dump() for e in body.items], body.allow_duplicates)
    res["outfits"] = auto_outfits(job_id, body.log_wear)
    return res


def auto_outfits(job_id, log_wear=True):
    """Each photographed outfit whose garments are now in the closet becomes ONE saved outfit (named automatically) and, unless switched off, today's wear.
    Safe to repeat: the same combination reuses the same outfit and a day's wear is recorded once. Needs at least two closet items from the same photo."""
    try:
        job = batch_extract._load(job_id)
    except Exception:
        return []
    out = []
    for n, p in enumerate(job.get("photos", [])):
        ids = [job["confirmed"][i["stage_token"]] for i in p.get("items", []) if i.get("stage_token") in job.get("confirmed", {})]
        ids = list(dict.fromkeys(ids))
        if len(ids) < 2:
            continue
        rd = p.get("outfit") or {}
        label = ((rd.get("formality") or {}).get("label") or "").strip()
        name = f"{label.capitalize() + ' outfit' if label else 'Outfit'}, {date.today().day} {date.today().strftime('%b')}"
        try:
            with db.conn() as c:
                oid = save_outfit(c, OutfitIn(name=name, notes="Created automatically from an outfit photo.", item_ids=ids[:12], score=rd.get("score"), reason="; ".join((rd.get("reasons") or [])[:3])))
                o = load_outfit(c, oid)
            worn = False
            if log_wear and o["all_available"]:
                wear(oid)
                worn = True
            out.append({"photo": n, "outfit_id": oid, "name": o.get("name") or name, "wear_logged": worn, "wear_date": date.today().isoformat() if worn else None,
                        "source": "photo", "note": "Created from your photo. You can rename it, or remove the wear entry from the diary."})
        except Exception:
            continue                      # an outfit that cannot be built never blocks the items that were saved
    return out


@app.delete("/api/extract/jobs/{job_id}")
def extract_job_cancel(job_id: str):
    return _batch(batch_extract.cancel, job_id)


@app.get("/api/recognition/status")
def recognition_status():
    """Whether automatic clothing recognition is configured. OFTLY ships no model; see docs/RECOGNITION.md."""
    return recognise.status()

@app.post("/api/import-url")
def import_url(body: UrlIn):
    auth.throttle(f"import:{config.current_uid()}", 30, 600)       # each import makes outbound requests on the person's behalf: cap them
    r = importer.import_product(body.url.strip())
    if r.get("ok"):                       # tell the person if they may already own this (their own wardrobe only)
        with db.conn() as c:
            r["possible_duplicates"] = wardrobe_insights.duplicates_of(r["fields"], load_items(c))
    return r

# ---------- outfits ----------
@app.get("/api/looks")
def get_looks(occasion: Optional[str] = Query(None, max_length=40), direction: int = Query(0, ge=-1, le=1), avoid: str = Query("", max_length=120),
              count: int = Query(6, ge=1, le=8), seed: Optional[int] = None):
    """Style Me result screen: up to six distinct looks for an occasion from the person's own wardrobe."""
    with db.conn() as c:
        return service.looks(c, (occasion or "").strip().lower() or None, count, direction, [x.strip() for x in avoid.split(",") if x.strip()], seed)


@app.get("/api/outfits/generate")
def generate(occasion: Optional[str] = None, season: Optional[str] = None, destination: str = Query("", max_length=80),
             day: int = Query(0, ge=0, le=weather.MAX_DAY), count: int = Query(3, ge=1, le=8),
             seed: Optional[int] = None, exclude: str = "", anchor: Optional[int] = Query(None, ge=1),
             colour: str = Query("", max_length=30), style: str = Query("", max_length=30)):
    """anchor = one owned garment every outfit must contain (reverse styling). colour = every outfit must include an owned core piece of that colour.
    style = favour pieces tagged with that style for this request only."""
    with db.conn() as c:
        if anchor is not None and not c.execute("SELECT 1 FROM items WHERE id=?", (anchor,)).fetchone():
            raise HTTPException(404, "Garment not found")
        return style_me(c, occasion, season, destination, day, count, seed, set(filter(None, exclude.split(";"))), anchor, colour.strip(), style.strip())

@app.post("/api/outfits/alternatives")
def outfit_alternatives(m: OutfitCtx):
    if m.replace_id is None:
        raise HTTPException(422, "replace_id is required")
    with db.conn() as c:
        check_ids(c, m.item_ids, need_available=False)
        try:
            alts = engine.alternatives(load_items(c), set(m.item_ids), m.replace_id, build_ctx(c, m.occasion, m.season, m.destination, m.day), m.limit)
        except KeyError:
            raise HTTPException(422, "replace_id is not part of this outfit")
    return {"alternatives": alts}

@app.post("/api/outfits/evaluate")
def evaluate(m: OutfitCtx):
    with db.conn() as c:
        items = check_ids(c, m.item_ids, need_available=False)
        ctx = build_ctx(c, m.occasion, m.season, m.destination, m.day)
        o = engine.build(items, ctx, describe=True)
        verdict.attach([o], load_items(c), ctx)           # same stylist verdict as the generated looks, so a swapped outfit is judged again
        return public(o)

@app.post("/api/outfits", status_code=201)
def create_outfit(m: OutfitIn, idempotency_key: Optional[str] = Header(None, alias="Idempotency-Key")):
    def go():
        with db.conn() as c:
            return load_outfit(c, save_outfit(c, m))
    return idempotency.once(idempotency_key, "POST /api/outfits", m.model_dump(mode="json"), go)

@app.get("/api/outfits")
def list_outfits():
    with db.conn() as c:
        return [load_outfit(c, r[0]) for r in c.execute("SELECT id FROM outfits ORDER BY id DESC")]

@app.get("/api/outfits/{oid}")
def read_outfit(oid: int):
    with db.conn() as c:
        return load_outfit(c, oid)

@app.patch("/api/outfits/{oid}")
def update_outfit(oid: int, patch: dict = Body(...)):
    with db.conn() as c:
        load_outfit(c, oid)
        if "name" in patch:
            c.execute("UPDATE outfits SET name=? WHERE id=?", (str(patch["name"])[:120], oid))
        if "notes" in patch:
            c.execute("UPDATE outfits SET notes=? WHERE id=?", (str(patch["notes"])[:2000], oid))
        if "favorite" in patch:
            c.execute("UPDATE outfits SET favorite=? WHERE id=?", (int(bool(patch["favorite"])), oid))
        if "item_ids" in patch:
            ids = patch["item_ids"]
            if not isinstance(ids, list) or len(ids) < 2 or not all(isinstance(i, int) for i in ids):
                raise HTTPException(422, "item_ids must be a list of at least two item ids")
            check_ids(c, ids)
            c.execute("DELETE FROM outfit_items WHERE outfit_id=?", (oid,))
            c.executemany("INSERT INTO outfit_items VALUES(?,?)", [(oid, i) for i in ids])
        return load_outfit(c, oid)

@app.delete("/api/outfits/{oid}", status_code=204)
def delete_outfit(oid: int):
    with db.conn() as c:
        load_outfit(c, oid)
        c.execute("DELETE FROM outfits WHERE id=?", (oid,))

@app.post("/api/outfits/{oid}/wear", status_code=201)
def wear(oid: int, body: WearIn = WearIn()):
    with db.conn() as c:
        o = load_outfit(c, oid)
        if not o["all_available"]:
            raise HTTPException(422, "This outfit includes pieces marked laundry or retired, so it cannot be recorded as worn.")
        when = body.date or date.today()
        if when > date.today() + timedelta(days=1):
            raise HTTPException(422, "An outfit cannot be recorded as worn in the future.")
        dup = c.execute("SELECT * FROM calendar WHERE date=? AND outfit_id=? AND worn=1", (when.isoformat(), oid)).fetchone()
        if dup:                                                    # recording the same outfit for the same day twice is one record
            return cal_entry(c, dup)
        cur = c.execute("INSERT INTO calendar(date,outfit_id,worn,worn_at) VALUES(?,?,1,?)", (when.isoformat(), oid, outfit_log.now_iso()))
        ids = [x[0] for x in c.execute("SELECT item_id FROM outfit_items WHERE outfit_id=?", (oid,))]
        c.execute("INSERT INTO feedback(signature,action) VALUES(?,?)", (engine.signature(ids), "wear"))
        return cal_entry(c, c.execute("SELECT * FROM calendar WHERE id=?", (cur.lastrowid,)).fetchone())

@app.post("/api/feedback", status_code=201)
def feedback(m: FeedbackIn):
    if len(set(m.item_ids)) != len(m.item_ids):
        raise HTTPException(422, "An outfit cannot contain the same item twice")
    with db.conn() as c:
        have = {r[0] for r in c.execute(f"SELECT id FROM items WHERE id IN ({','.join('?' * len(m.item_ids))})", m.item_ids)}
        if have != set(m.item_ids):                       # feedback about garments that do not exist would silently skew what is learned
            raise HTTPException(422, "One or more items do not exist")
        c.execute("INSERT INTO feedback(signature,action) VALUES(?,?)", (engine.signature(m.item_ids), m.action))
    return {"ok": True}

# ---------- calendar & history ----------
@app.get("/api/calendar")
def calendar(start: date, end: date):
    with db.conn() as c:
        return [cal_entry(c, r) for r in c.execute("SELECT * FROM calendar WHERE date BETWEEN ? AND ? ORDER BY date,id", (start.isoformat(), end.isoformat()))]

@app.post("/api/calendar", status_code=201)
def plan(m: CalendarIn):
    with db.conn() as c:
        o = load_outfit(c, m.outfit_id)
        if m.worn and not o["all_available"]:
            raise HTTPException(422, "This outfit includes pieces marked laundry or retired, so it cannot be recorded as worn.")
        cur = c.execute("INSERT INTO calendar(date,outfit_id,worn,notes) VALUES(?,?,?,?)", (m.date.isoformat(), m.outfit_id, int(m.worn), m.notes))
        return cal_entry(c, c.execute("SELECT * FROM calendar WHERE id=?", (cur.lastrowid,)).fetchone())

@app.patch("/api/calendar/{cid}")
def update_calendar(cid: int, patch: dict = Body(...)):
    with db.conn() as c:
        if not c.execute("SELECT 1 FROM calendar WHERE id=?", (cid,)).fetchone():
            raise HTTPException(404, "Calendar entry not found")
        unknown = set(patch) - {"worn", "notes", "date"}
        if unknown:
            raise HTTPException(422, f"Unknown fields: {sorted(unknown)}")
        if "worn" in patch:
            if not isinstance(patch["worn"], bool):          # bool("false") is True: refuse anything that is not a real boolean
                raise HTTPException(422, "worn must be true or false")
            was = c.execute("SELECT worn, outfit_id FROM calendar WHERE id=?", (cid,)).fetchone()
            if patch["worn"] and not was["worn"]:
                if not load_outfit(c, was["outfit_id"])["all_available"]:
                    raise HTTPException(422, "This outfit includes pieces marked laundry or retired, so it cannot be recorded as worn.")
                ids = [x[0] for x in c.execute("SELECT item_id FROM outfit_items WHERE outfit_id=?", (was["outfit_id"],))]
                c.execute("INSERT INTO feedback(signature,action) VALUES(?,?)", (engine.signature(ids), "wear"))     # same learning signal as POST /wear
            c.execute("UPDATE calendar SET worn=? WHERE id=?", (int(patch["worn"]), cid))
        if "notes" in patch:
            c.execute("UPDATE calendar SET notes=? WHERE id=?", (str(patch["notes"])[:1000], cid))
        if "date" in patch:
            try:
                c.execute("UPDATE calendar SET date=? WHERE id=?", (date.fromisoformat(str(patch["date"])).isoformat(), cid))
            except ValueError:
                raise HTTPException(422, "date must be YYYY-MM-DD")
        return cal_entry(c, c.execute("SELECT * FROM calendar WHERE id=?", (cid,)).fetchone())

@app.delete("/api/calendar/{cid}", status_code=204)
def delete_calendar(cid: int):
    with db.conn() as c:
        c.execute("DELETE FROM calendar WHERE id=?", (cid,))

@app.get("/api/history")
def history(days: int = Query(60, ge=1, le=730)):
    """Worn outfits (newest first) with repeat warnings, plus basic rotation suggestions."""
    today = date.today()
    with db.conn() as c:
        rows = c.execute("SELECT * FROM calendar WHERE worn=1 AND date>=? AND date<=? ORDER BY date,id", ((today - timedelta(days=days)).isoformat(), today.isoformat())).fetchall()
        entries, seen = [], []
        for r in rows:
            e = cal_entry(c, r)
            d = date.fromisoformat(e["date"])
            ids = set(e["outfit"]["item_ids"])
            e["repeat_of"] = next((p["date"] for p in reversed(seen) if p["sig"] == e["outfit"]["signature"] and (d - p["d"]).days <= 14), None)
            shared = ids & {i for p in seen if 0 <= (d - p["d"]).days <= 7 for i in p["ids"]}
            e["recent_items"] = [i["name"] for i in e["outfit"]["items"] if i["id"] in shared]
            seen.append({"d": d, "sig": e["outfit"]["signature"], "ids": ids, "date": e["date"]})
            entries.append(e)
        cutoff = (today - timedelta(days=30)).isoformat()
        avail = [i for i in load_items(c, " WHERE i.status='available'") if i["slot"] in engine.CORE or i["slot"] == "shoes"]
        stale = sorted((i for i in avail if not i["last_worn"] or i["last_worn"] < cutoff), key=lambda i: i["last_worn"] or "")[:12]
    return {"entries": entries[::-1], "rotation": {"not_worn_recently": stale}}

# ---------- preferences, data, demo ----------
@app.get("/api/preferences")
def get_prefs():
    with db.conn() as c:
        return load_prefs(c)

@app.get("/api/weather")
def get_weather(destination: str = Query("", max_length=80), day: int = Query(0, ge=0, le=weather.MAX_DAY)):
    """Forecast for a destination (default: home city), only if the user opted in. Never fabricated."""
    with db.conn() as c:
        p = load_prefs(c)
    place = destination.strip() or p["city"]
    if not p["use_weather"]:
        return {"available": False, "off": True, "reason": "Weather is off. Turn it on in Settings to use destination forecasts."}
    if not place:
        return {"available": False, "reason": "Add a destination or a home city to see a forecast."}
    return weather.lookup(place, day)

@app.get("/api/intelligence/status")
def intelligence_status():
    return intelligence.get_provider().status()

@app.get("/api/items/{iid}/suggestions")
def item_suggestions(iid: int):
    """Model *suggestions* for an item's photo. Empty unless an intelligence provider is configured. Never auto-applied."""
    with db.conn() as c:
        it = get_item(c, iid)
    if not it.get("image"):
        return {"suggestions": [], "note": "This item has no photo."}
    path = media_dir() / it["image"]
    if not path.is_file():
        return {"suggestions": [], "note": "Photo file is missing."}
    sug = intelligence.get_provider().suggest_attributes(path.read_bytes(), "image/jpeg")
    return {"suggestions": [s.model_dump() for s in sug], "confirmed": False}

@app.get("/api/insights")
def insights():
    """Wardrobe insights computed only from real records (no estimates)."""
    today = date.today()
    with db.conn() as c:
        items = load_items(c)
        weeks = [0] * 8
        for r in c.execute("SELECT date d, COUNT(*) n FROM calendar WHERE worn=1 GROUP BY date"):
            ago = (today - date.fromisoformat(r["d"])).days
            if 0 <= ago < 56:
                weeks[7 - ago // 7] += r["n"]
    live = [i for i in items if i["status"] != "retired"]
    cutoff = (today - timedelta(days=30)).isoformat()
    coloured = [i for i in live if i.get("primary_color")]
    colours = {}
    for i in coloured:
        colours[i["primary_color"]] = colours.get(i["primary_color"], 0) + 1
    cpw = sorted(({"id": i["id"], "name": i["name"], "per_wear": round(i["price"] / i["wear_count"], 2), "wears": i["wear_count"], "price": i["price"]}
                  for i in live if i.get("price") and i["wear_count"]), key=lambda x: x["per_wear"])
    return {"total": len(live), "worn_30d": sum(1 for i in live if i["last_worn"] and i["last_worn"] >= cutoff),
            "never_worn": sum(1 for i in live if not i["wear_count"]),
            "dormant_60d": sum(1 for i in live if not i["last_worn"] or i["last_worn"] < (today - timedelta(days=60)).isoformat()),
            "colours": sorted(colours.items(), key=lambda kv: -kv[1])[:10],
            "neutral_share": round(sum(1 for i in coloured if i["primary_color"] in engine.NEUTRAL) / len(coloured), 2) if coloured else None,
            "most_worn": [{"id": i["id"], "name": i["name"], "wears": i["wear_count"], "image_url": i.get("image_url")}
                          for i in sorted(live, key=lambda i: -i["wear_count"])[:5] if i["wear_count"]],
            "cost_per_wear": cpw[:3], "wears_by_week": weeks,
            "dormant_90d": sum(1 for i in live if i["status"] == "available" and (not i["last_worn"] or i["last_worn"] < (today - timedelta(days=90)).isoformat())),
            "unlock": wardrobe_insights.unlock(items),
            "gaps": wardrobe_insights.gaps(items), "duplicates": wardrobe_insights.duplicates(items),
            "sites": [{"id": i["id"], "name": i["name"], "colour": i.get("primary_color") or "", "formality": i.get("formality") or 3,
                       "category": i["category"], "slot": i["slot"], "wears": i["wear_count"]} for i in live][:200]}

@app.get("/api/engine")
def engine_info():
    return {"weights": engine.WEIGHTS}

@app.put("/api/preferences")
def put_prefs(body: dict = Body(...)):
    unknown = set(body) - set(PREF_DEFAULTS)
    if unknown:
        raise HTTPException(422, f"Unknown preferences: {sorted(unknown)}")
    with db.conn() as c:
        for k, v in body.items():
            if not isinstance(v, type(PREF_DEFAULTS[k])):
                raise HTTPException(422, f"'{k}' has the wrong type")
            if isinstance(v, str) and len(v) > 80 or isinstance(v, list) and (len(v) > 30 or any(not isinstance(x, str) or len(x) > 40 for x in v)):
                raise HTTPException(422, f"'{k}' is too long")
            if k == "gender" and v not in ("", "male", "female", "other", "woman", "man", "non-binary", "self-describe", "prefer-not-to-say"):
                raise HTTPException(422, "Unknown gender option")
            if k == "hidden_categories":
                top = {r["id"] for r in c.execute("SELECT id FROM categories WHERE parent=''")}
                if any(x not in top for x in v):
                    raise HTTPException(422, "Only main categories can be hidden")
                if top and not (top - set(v)):
                    raise HTTPException(422, "Keep at least one category visible")
            c.execute("INSERT INTO preferences VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (k, json.dumps(v)))
        return load_prefs(c)

@app.post("/api/demo", status_code=201)
def load_demo():
    if not config.demo_enabled():
        raise HTTPException(404, "Not found")
    with db.conn() as c:
        if c.execute("SELECT 1 FROM items WHERE is_demo=1").fetchone():
            raise HTTPException(409, "Demo items are already loaded")
        for d in demo.build_items():
            insert_item(c, ItemIn(**d), 1)
    return {"added": len(demo.DEMO)}

@app.delete("/api/demo")
def remove_demo():
    if not config.demo_enabled():
        raise HTTPException(404, "Not found")
    with db.conn() as c:
        names = [r[0] for r in c.execute("SELECT image FROM items WHERE is_demo=1")]
        n = c.execute("DELETE FROM items WHERE is_demo=1").rowcount
        cleanup_outfits(c)
        for name in names:
            drop_image_if_unused(c, name)
    return {"removed": n}

@app.get("/api/export")
def export_json(request: Request):
    """Everything OFTLY holds about the signed-in person, as JSON: account details (never the password hash), wardrobe, outfits, diary, photo logs, preferences."""
    u = auth.need_user(request)
    with db.conn() as c:
        data = {t: [dict(r) for r in c.execute(f"SELECT * FROM {t}")] for t in
                ("categories", "items", "outfits", "outfit_items", "calendar", "feedback", "preferences", "collections", "collection_looks", "faceoffs", "outfit_logs")}
    data["account"] = {"email": u["email"], "display_name": u["display_name"] or "", "age_band": u["age_band"] if "age_band" in u else None}
    return Response(json.dumps(data, indent=1), media_type="application/json",
                    headers={"Content-Disposition": 'attachment; filename="oftly-export.json"'})

@app.get("/api/export/backup")
def backup_zip():
    """ZIP with a consistent copy of the database and all photos."""
    buf = io.BytesIO()
    with tempfile.TemporaryDirectory() as td, zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        src, dst = db.connect(), sqlite3.connect(Path(td) / "oftly.db")
        src.backup(dst)
        src.close(); dst.close()
        z.write(Path(td) / "oftly.db", "oftly.db")
        for f in [*media_dir().glob("*.jpg"), *media_dir().glob("*.png")]:
            z.write(f, f"media/{f.name}")
        for f in [*config.private_dir().glob("*.jpg"), *config.private_dir().glob("*.png")]:         # your original outfit photos
            z.write(f, f"private/{f.name}")
    return Response(buf.getvalue(), media_type="application/zip", headers={"Content-Disposition": 'attachment; filename="oftly-backup.zip"'})

@app.delete("/api/data")
def delete_all(confirm: bool = False):
    if not confirm:
        raise HTTPException(400, "Pass confirm=true to delete all wardrobe data")
    with db.conn() as c:
        for t in ("calendar", "outfit_logs", "idempotency", "outfit_items", "outfits", "feedback", "items", "preferences", "collection_looks", "collections", "faceoffs"):
            c.execute(f"DELETE FROM {t}")
    for f in [*media_dir().glob("*.jpg"), *media_dir().glob("*.png"), *config.private_dir().glob("*.jpg"), *config.private_dir().glob("*.png")]:
        f.unlink()
    return {"deleted": True}

# ---------- static ----------

@app.get("/media/{name}")
def media(name: str):
    """Serve a photo by validated name only (blocks path traversal)."""
    f = media_dir() / name
    if not SAFE_IMG.match(name) or not f.is_file():
        raise HTTPException(404, "Image not found")
    return FileResponse(f, media_type="image/png" if name.endswith(".png") else "image/jpeg", headers={"Cache-Control": "private, max-age=3600"})

# NOTE: the static mount at "/" is registered at the very END of this file. Starlette matches in order and a root mount matches every path, so any
# @app route declared after it is unreachable (404 "Not Found"). tests/test_route_order.py guards this.


# ---------------------------------------------------------------- v2: item styling, inspiration, collections
@app.get("/api/items/{iid}/styling")
def item_styling(iid: int):
    """Ways to wear this piece and best partners, from the signed-in account's own available garments only."""
    with db.conn() as c:
        item = get_item(c, iid)
        return styling.style_item(item, load_items(c), build_ctx(c, None, None, "", 0))

@app.get("/api/editorial")
def editorial_modules():
    """Today's inspiration modules, computed from the signed-in account's own garments only."""
    with db.conn() as c:
        return editorial.editorial(load_items(c), build_ctx(c, None, None, "", 0))

@app.get("/api/inspiration/search")
def inspiration_search(q: str = Query("", max_length=120)):
    """Keyword search over the written looks. Reports plainly that it matches words, not pictures."""
    with db.conn() as c:
        saved = {}
        for r in c.execute("SELECT look_id, collection_id FROM collection_looks"):
            saved.setdefault(r["look_id"], []).append(r["collection_id"])
    return {"query": q, "kind": "keyword", "looks": [{**l, "saved_in": saved.get(l["id"], [])} for l in inspiration.search(q)]}

class StylistIn(BaseModel):
    text: str = Field(min_length=1, max_length=300)

@app.post("/api/stylist")
def stylist_ask(m: StylistIn):
    """Rule-based request (not a language model): occasion, direction and one owned item are read from the sentence; the outfits come from the same engine as Style Me."""
    auth.throttle(f"stylist:{config.current_uid()}", 60, 600)
    with db.conn() as c:
        items = load_items(c)
        r = stylist_request.run(items, build_ctx(c, None, None, "", 0), m.text)
    r["outfits"] = [public(o) for o in r["outfits"]]
    return r

class FaceIn(BaseModel):
    a: list[int] = Field(min_length=2, max_length=6)
    b: list[int] = Field(min_length=2, max_length=6)
    occasion: str = Field("", max_length=20)

@app.post("/api/faceoff/compare")
def faceoff_compare(m: FaceIn):
    with db.conn() as c:
        ia, ib = check_ids(c, m.a, need_available=True), check_ids(c, m.b, need_available=True)
        r = faceoff.compare(ia, ib, build_ctx(c, m.occasion or None, None, "", 0))
    return {"a": public(r["a"]), "b": public(r["b"]), "ai_pick": r["ai_pick"], "reason": r["reason"]}

@app.get("/api/faceoff/pair")
def faceoff_pair(seed: int = Query(0, ge=0, le=10**9)):
    """Two different looks from the person's own wardrobe to compare. Needs at least two distinct outfits."""
    with db.conn() as c:
        ctx = build_ctx(c, None, None, "", 0)
        outs, msg = engine.generate(load_items(c), ctx, 2, seed or None)
        if len(outs) < 2:
            return {"ok": False, "message": "Face-Off needs two different outfits. Add a few more pieces (especially tops, bottoms or shoes) and try again."}
        r = faceoff.compare(outs[0]["items"], outs[1]["items"], ctx)
    return {"ok": True, "a": public(r["a"]), "b": public(r["b"]), "ai_pick": r["ai_pick"], "reason": r["reason"]}

class FaceChoice(BaseModel):
    a: list[int] = Field(min_length=2, max_length=6)
    b: list[int] = Field(min_length=2, max_length=6)
    ai_pick: str = Field(pattern="^(a|b|tie)$")
    choice: str = Field(pattern="^(a|b|skip)$")

@app.post("/api/faceoffs", status_code=201)
def faceoff_save(m: FaceChoice):
    sa, sb = engine.signature(m.a), engine.signature(m.b)
    with db.conn() as c:
        check_ids(c, m.a, need_available=False)
        check_ids(c, m.b, need_available=False)
        cur = c.execute("INSERT INTO faceoffs(a,b,ai_pick,choice) VALUES(?,?,?,?)", (sa, sb, m.ai_pick, m.choice))
        if m.choice in ("a", "b"):
            c.execute("INSERT INTO feedback(signature,action) VALUES(?, 'like')", (sa if m.choice == "a" else sb,))
        return {"id": cur.lastrowid}

@app.get("/api/faceoffs")
def faceoff_list():
    with db.conn() as c:
        items = {i["id"]: i for i in load_items(c)}
        rows = [dict(r) for r in c.execute("SELECT id, a, b, ai_pick, choice, created_at FROM faceoffs ORDER BY id DESC LIMIT 20")]
    nm = lambda sig: [items[int(x)]["name"] for x in sig.split("-") if x.isdigit() and int(x) in items]
    return [{**r, "a_names": nm(r["a"]), "b_names": nm(r["b"])} for r in rows]

@app.get("/api/style-memory")
def style_memory():
    """What OFTLY has learned from the person's own likes, saves, wears and rejections (the same signals Style Me uses), plus their stated preferences."""
    with db.conn() as c:
        ctx = build_ctx(c, None, None, "", 0)
        items = {i["id"]: i for i in load_items(c)}
        counts = {r["action"]: r["n"] for r in c.execute("SELECT action, COUNT(*) n FROM feedback GROUP BY action")}
    aff = ctx["affinity"]
    pick = lambda sign: [{"id": k, "name": items[k]["name"]} for k, v in sorted(aff.items(), key=lambda kv: -sign * kv[1]) if k in items and sign * v > 0.05][:6]
    with db.conn() as c:
        allp, active = service.colour_pairs(c, ctx["prefs"])
    ign = set(ctx["prefs"].get("ignored_colour_pairs") or [])
    pairs = []
    for k, v in sorted(allp.items(), key=lambda kv: (-kv[1]["n"], kv[0])):
        a, b = k.split("+")
        lean = "often chosen" if v["lean"] >= 0.15 else "often rejected" if v["lean"] <= -0.15 else "mixed"
        pairs.append({"pair": k, "a": a, "b": b, "observations": v["n"], "chosen": round(v["pos"], 1), "rejected": round(v["neg"], 1), "lean": lean,
                      "enough_evidence": v["n"] >= engine.PAIR_MIN_OBS, "forgotten": k in ign, "influencing": k in active})
    return {"preferences": ctx["prefs"], "liked": pick(1), "avoided": pick(-1), "signals": counts, "colour_pairs": pairs[:40],
            "colour_learning": bool(ctx["prefs"].get("learn_colour_pairs", True)), "colour_min_observations": engine.PAIR_MIN_OBS}

@app.delete("/api/style-memory", status_code=204)
def style_memory_reset():
    with db.conn() as c:
        c.execute("DELETE FROM feedback")

@app.get("/api/inspiration")
def inspiration_list(group: Optional[str] = Query(None, max_length=40)):
    with db.conn() as c:
        saved = {}
        for r in c.execute("SELECT look_id, collection_id FROM collection_looks"):
            saved.setdefault(r["look_id"], []).append(r["collection_id"])
    return {"groups": inspiration.GROUPS, "looks": [{**l, "saved_in": saved.get(l["id"], [])} for l in inspiration.catalogue(group)]}

@app.get("/api/inspiration/{look_id}/match")
def inspiration_match(look_id: str):
    look = inspiration.BY_ID.get(look_id)
    if not look:
        raise HTTPException(404, "Look not found")
    with db.conn() as c:
        items = load_items(c)
    m = inspiration.match(look, items)
    by = {i["id"]: i for i in items}
    m["items"] = [{k: by[i][k] for k in ("id", "name", "category", "slot", "primary_color", "image_url")} for i in m["item_ids"]]
    return m

class CollectionIn(BaseModel):
    name: str = Field(min_length=1, max_length=60)

@app.get("/api/collections")
def collections_list():
    with db.conn() as c:
        return [dict(r) for r in c.execute("SELECT c.id, c.name, c.cover_look_id AS cover, (SELECT COUNT(*) FROM collection_looks l WHERE l.collection_id=c.id) AS looks FROM collections c ORDER BY c.id")]

@app.post("/api/collections", status_code=201)
def collections_create(m: CollectionIn):
    name = m.name.strip()
    if not name:
        raise HTTPException(422, "Give the collection a name.")
    with db.conn() as c:
        if c.execute("SELECT COUNT(*) n FROM collections").fetchone()["n"] >= 50:
            raise HTTPException(409, "You have reached the limit of 50 collections.")
        if c.execute("SELECT 1 FROM collections WHERE lower(name)=lower(?)", (name,)).fetchone():
            raise HTTPException(409, "You already have a collection with that name.")
        cur = c.execute("INSERT INTO collections(name) VALUES(?)", (name,))
        return {"id": cur.lastrowid, "name": name, "looks": 0}

@app.delete("/api/collections/{cid}", status_code=204)
def collections_delete(cid: int):
    with db.conn() as c:
        if not c.execute("DELETE FROM collections WHERE id=?", (cid,)).rowcount:
            raise HTTPException(404, "Collection not found")

class CollectionPatch(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=60)
    cover: Optional[str] = Field(None, max_length=60)

@app.patch("/api/collections/{cid}")
def collections_patch(cid: int, m: CollectionPatch):
    with db.conn() as c:
        row = c.execute("SELECT id FROM collections WHERE id=?", (cid,)).fetchone()
        if not row:
            raise HTTPException(404, "Collection not found")
        if m.name is not None:
            name = m.name.strip()
            if not name:
                raise HTTPException(422, "Give the collection a name.")
            if c.execute("SELECT 1 FROM collections WHERE lower(name)=lower(?) AND id<>?", (name, cid)).fetchone():
                raise HTTPException(409, "You already have a collection with that name.")
            c.execute("UPDATE collections SET name=? WHERE id=?", (name, cid))
        if m.cover is not None:
            if m.cover and not c.execute("SELECT 1 FROM collection_looks WHERE collection_id=? AND look_id=?", (cid, m.cover)).fetchone():
                raise HTTPException(422, "The cover must be a look saved in this collection.")
            c.execute("UPDATE collections SET cover_look_id=? WHERE id=?", (m.cover, cid))
        r = c.execute("SELECT id, name, cover_look_id AS cover FROM collections WHERE id=?", (cid,)).fetchone()
        return dict(r)

class MoveIn(BaseModel):
    to: int

@app.post("/api/collections/{cid}/looks/{look_id}/move")
def collections_move(cid: int, look_id: str, m: MoveIn):
    with db.conn() as c:
        for x in (cid, m.to):
            if not c.execute("SELECT 1 FROM collections WHERE id=?", (x,)).fetchone():
                raise HTTPException(404, "Collection not found")
        if not c.execute("SELECT 1 FROM collection_looks WHERE collection_id=? AND look_id=?", (cid, look_id)).fetchone():
            raise HTTPException(404, "That look is not in this collection")
        c.execute("INSERT OR IGNORE INTO collection_looks(collection_id, look_id) VALUES(?,?)", (m.to, look_id))
        if m.to != cid:
            c.execute("DELETE FROM collection_looks WHERE collection_id=? AND look_id=?", (cid, look_id))
            c.execute("UPDATE collections SET cover_look_id='' WHERE id=? AND cover_look_id=?", (cid, look_id))
    return {"ok": True}

@app.get("/api/collections/{cid}")
def collections_read(cid: int):
    with db.conn() as c:
        row = c.execute("SELECT id, name, cover_look_id AS cover FROM collections WHERE id=?", (cid,)).fetchone()
        if not row:
            raise HTTPException(404, "Collection not found")
        ids = [r["look_id"] for r in c.execute("SELECT look_id FROM collection_looks WHERE collection_id=? ORDER BY saved_at DESC", (cid,))]
    return {**dict(row), "looks": [l for i in ids for l in inspiration.catalogue() if l["id"] == i]}

@app.put("/api/collections/{cid}/looks/{look_id}", status_code=204)
def collections_save(cid: int, look_id: str):
    if look_id not in inspiration.BY_ID:
        raise HTTPException(404, "Look not found")
    with db.conn() as c:
        if not c.execute("SELECT 1 FROM collections WHERE id=?", (cid,)).fetchone():
            raise HTTPException(404, "Collection not found")
        c.execute("INSERT OR IGNORE INTO collection_looks(collection_id, look_id) VALUES(?,?)", (cid, look_id))

@app.delete("/api/collections/{cid}/looks/{look_id}", status_code=204)
def collections_unsave(cid: int, look_id: str):
    with db.conn() as c:
        c.execute("DELETE FROM collection_looks WHERE collection_id=? AND look_id=?", (cid, look_id))


# ---------- smart outfit logger (photo -> garments -> closet -> worn) ----------
outfit_log.configure(save_outfit, load_outfit)

def _log_call(fn, *a, **k):
    try:
        return fn(*a, **k)
    except outfit_log.LogError as e:
        raise HTTPException(e.status, e.msg)

class LogDecision(BaseModel):
    action: str = Field("", max_length=8)
    item_id: Optional[int] = None
    category: Optional[str] = Field(None, max_length=40)

class LogConfirmIn(BaseModel):
    decisions: dict[str, LogDecision] = Field(default_factory=dict)
    add_item_ids: list[int] = Field(default_factory=list, max_length=12)
    allow_partial: bool = False

class LogCorrectIn(BaseModel):
    item_ids: list[int] = Field(min_length=2, max_length=12)

@app.post("/api/log-outfit")
async def log_outfit(file: UploadFile = File(...), worn_date: str = Form("", max_length=10)):
    """Log today's outfit from one photo. Confident results are recorded at once; otherwise the log waits for one confirmation."""
    auth.throttle(f"log:{config.current_uid()}", 12, 60)
    d = _log_call(outfit_log.parse_date, worn_date.strip())
    data = await file.read(outfit_extract.MAX_PHOTO_BYTES + 1)
    lid, dup = await run_in_threadpool(_log_call, outfit_log.create_log, data, d, file.filename or "")
    v = outfit_log.view(lid)
    if v["status"] == "pending":
        with db.conn() as c:
            plan = json.loads(c.execute("SELECT plan FROM outfit_logs WHERE id=?", (lid,)).fetchone()[0])
        if outfit_log.auto_ready(plan):
            try:
                outfit_log.commit(lid)
                v = outfit_log.view(lid)
            except outfit_log.LogError as e:        # e.g. only a shirt was visible: ask instead of guessing
                v["message"] = e.msg
    v["duplicate"] = dup
    return v

@app.get("/api/log-outfit/{lid}")
def get_log(lid: int):
    return _log_call(outfit_log.view, lid)

@app.post("/api/log-outfit/{lid}/confirm")
def confirm_log(lid: int, body: LogConfirmIn):
    _log_call(outfit_log.commit, lid, {k: v.model_dump() for k, v in body.decisions.items()}, body.add_item_ids, body.allow_partial)
    return _log_call(outfit_log.view, lid)

@app.patch("/api/log-outfit/{lid}")
def correct_log(lid: int, body: LogCorrectIn):
    r = _log_call(outfit_log.correct, lid, body.item_ids)
    return {**_log_call(outfit_log.view, lid), **r}

@app.delete("/api/log-outfit/{lid}")
def delete_log(lid: int):
    return _log_call(outfit_log.cancel, lid)

@app.get("/api/log-outfit/{lid}/photo")
def log_photo(lid: int):
    p = outfit_log.photo_path(lid)
    if not p:
        raise HTTPException(404, "Photo not found")
    return FileResponse(p, media_type="image/jpeg", headers={"Cache-Control": "private, no-store"})

@app.get("/api/log-outfit/{lid}/cut/{n}")
def log_cut(lid: int, n: int):
    p = outfit_log.cut_path(lid, n)
    if not p:
        raise HTTPException(404, "Not found")
    return FileResponse(p, media_type="image/png", headers={"Cache-Control": "private, no-store"})

@app.get("/api/diary")
def diary(month: str = Query("", max_length=7)):
    """One month of the outfit diary (YYYY-MM; this month when omitted)."""
    try:
        d = date.fromisoformat(month + "-01") if month else date.today().replace(day=1)
    except ValueError:
        raise HTTPException(422, "month must be YYYY-MM")
    if not (date(2000, 1, 1) <= d <= date.today().replace(day=1) + timedelta(days=400)):
        raise HTTPException(422, "month is out of range")
    return outfit_log.diary(d)

@app.get("/api/history/week")
def history_week(start: Optional[date] = None):
    s = start or date.today()
    return outfit_log.week(s - timedelta(days=s.weekday()))


app.mount("/", StaticFiles(directory=str(ROOT / "frontend"), html=True), name="frontend")
