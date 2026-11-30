"""A stateful stand-in for the OFTLY HTTP API, for real-browser tests in environments where FastAPI cannot be installed.

HONEST SCOPE. What is real: the SQLite schema and per-account database (db.py), item storage and loading (service.py),
the full Style Me pipeline (service.style_me, engine.py, stylist.py), the learning from feedback (engine.learn via
build_ctx reading the real `feedback` table), and request validation with the REAL pydantic models (models.py), so a
request body the real API would reject with 422 is rejected here too. What is replicated: the thin route code that sits
in main.py (SQL for saving an outfit, recording feedback/wear, listing). What is NOT exercised: FastAPI routing,
authentication/CSRF/host guards, or the weather HTTP call (weather is faked). Passing here does not replace ./scripts/test.sh.
"""
import json
import sys
import tempfile
import uuid
from datetime import date, timedelta
from pathlib import Path
from urllib.parse import parse_qs, urlparse

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
from pydantic import ValidationError  # noqa: E402

from app import config, db, engine, recognise, service, wardrobe_insights, weather  # noqa: E402
from app.models import FeedbackIn, ItemIn, OutfitCtx, OutfitIn  # noqa: E402


class MockBackend:
    def __init__(self, items=(), prefs=None, support_contact="", signed_in=True, weather_fail=True):
        import os
        os.environ["OFTLY_DATA"] = tempfile.mkdtemp(prefix="oftly-mock-")
        os.environ.pop("OFTLY_INTELLIGENCE_URL", None)
        db._ready.clear()
        weather._cache.clear()
        self.uid, self.log, self.signed_in, self.support_contact, self.pages = uuid.uuid4().hex, [], signed_in, support_contact, {}
        self.uploads = []
        if weather_fail:                       # the real Open-Meteo call is never made from tests
            weather._get = lambda *a, **k: (_ for _ in ()).throw(OSError("offline in tests"))
        with self._db() as c:
            for it in items:
                service.insert_item(c, ItemIn(**it))
            for k, v in {"onboarded": True, "walkthrough_done": True, "preferred_name": "Tester", **(prefs or {})}.items():
                c.execute("INSERT OR REPLACE INTO preferences(key,value) VALUES(?,?)", (k, json.dumps(v)))

    # one connection per call; the account is selected the same way the auth middleware does it
    class _Ctx:
        def __init__(self, uid): self.uid = uid
        def __enter__(self):
            self.tok = config.set_user(self.uid)
            self.c = db.connect()
            return self.c
        def __exit__(self, *e):
            self.c.commit(); self.c.close(); config.reset_user(self.tok)

    def _db(self):
        return MockBackend._Ctx(self.uid)

    def requests(self, method=None, path_prefix=""):
        return [r for r in self.log if (not method or r["method"] == method) and r["path"].startswith(path_prefix)]

    # ------------------------------------------------------------------ playwright route handler
    def handle(self, route, request=None):
        req = route.request
        u = urlparse(req.url)
        path, q = u.path, {k: v[0] for k, v in parse_qs(u.query).items()}
        body = None
        if req.post_data_buffer and "json" in (req.headers.get("content-type") or ""):
            try: body = json.loads(req.post_data_buffer)
            except ValueError: body = None
        self.log.append({"method": req.method, "path": path, "query": q, "body": body})

        def j(data, status=200):
            return route.fulfill(status=status, content_type="application/json", body=json.dumps(data, default=str))
        try:
            if path.startswith("/media/") and self.signed_in:
                with self._db():
                    f = config.media_dir() / path.rsplit("/", 1)[-1]
                    return route.fulfill(status=200, content_type="image/png" if f.suffix == ".png" else "image/jpeg", body=f.read_bytes()) if f.is_file() else route.fulfill(status=404, body="")
            if path == "/api/extract" and req.method == "POST" and self.signed_in:         # the REAL extractor (extract.py) on the posted photos
                return self._extract(route, req, j)
            if path == "/api/diary" and self.signed_in and not (getattr(self, "real_diary", False) or getattr(self, "real_wardrobe", False)):   # Home shelf asks for two months; an empty diary unless a suite uses the real one
                import datetime as _d; return j({"month": q.get("month", ""), "today": _d.date.today().isoformat(), "days": [], "weekday_of_first": 0})
            if (path.startswith("/api/log-outfit") or path in ("/api/history/week", "/api/calendar", "/api/history") or (getattr(self, "real_memory", False) and path in ("/api/style-memory", "/api/preferences")) or (getattr(self, "real_diary", False) and (path in ("/api/diary", "/api/outfits") or path.startswith("/api/calendar/") or (path.startswith("/api/outfits/") and path.endswith("/wear"))))) and self.signed_in:
                return self._real_main(route, req, path, q, body, j)                       # the REAL route functions from main.py (FastAPI stand-in), real DB
            if getattr(self, "real_wardrobe", False) and self.signed_in and (path.startswith("/api/items") or path in ("/api/categories", "/api/facets", "/api/summary", "/api/outfits", "/api/diary", "/api/style-memory", "/api/preferences", "/api/data") or (path.startswith("/api/outfits/") and path.split("/")[3].isdigit()) or path.startswith("/api/calendar")) and not path.endswith("/styling"):
                return self._real_main(route, req, path, q, body, j)                       # wardrobe, outfits, diary and memory all use the REAL route functions and database
            if path == "/api/uploads" and req.method == "POST" and self.signed_in:       # runs the REAL image pipeline + recogniser on the posted bytes
                return self._upload(route, req, j)
            with self._db() as c:
                res = self.dispatch(c, req.method, path, q, body)
        except ValidationError as e:
            return j({"detail": json.loads(e.json())}, 422)
        except KeyError as e:
            return j({"detail": f"not mocked or not found: {e}"}, 404)
        status, data = res if isinstance(res, tuple) else (200, res)
        if status == 204:
            return route.fulfill(status=204)
        return j(data, status)

    def _extract(self, route, req, j):
        from email import message_from_bytes
        from app import outfit_extract as extract
        raw = req.post_data_buffer or b""
        msg = message_from_bytes(b"Content-Type: " + req.headers["content-type"].encode() + b"\r\n\r\n" + raw)
        parts = [(part.get_filename(), part.get_payload(decode=True)) for part in msg.walk() if part.get_filename() is not None]
        st = extract.status()
        if not st["available"]:
            return j({"detail": st["reason"]}, 503)
        photos = []
        with self._db():
            for fn, data in parts:
                photos.append(extract.extract_photo(data, fn))
        items = [i for p in photos for i in p["items"]]
        return j({"photos": photos, "saved": sum(i["status"] == "saved" for i in items), "duplicates": sum(i["status"] == "duplicate" for i in items),
                  "failed": sum(i["status"] == "failed" for i in items)})

    def _real_main(self, route, req, path, q, body, j):
        """Calls the real main.py route functions (logger, calendar, history) through the FastAPI stand-in. Same honest limit: no HTTP-level validation."""
        import asyncio
        sys.path.insert(0, str(ROOT / "tests")); import handler_harness
        handler_harness.install()
        from app import main as M, outfit_log
        HE = sys.modules["fastapi"].HTTPException
        parts = path.split("/")
        try:
            with self._db():
                if path == "/api/log-outfit" and req.method == "POST":
                    from email import message_from_bytes
                    msg = message_from_bytes(b"Content-Type: " + req.headers["content-type"].encode() + b"\r\n\r\n" + (req.post_data_buffer or b""))
                    data, fn, wd = b"", "", ""
                    for part in msg.walk():
                        if part.get_filename() is not None: data, fn = part.get_payload(decode=True) or b"", part.get_filename()
                        elif part.get_param("name", header="content-disposition") == "worn_date": wd = (part.get_payload(decode=True) or b"").decode()
                    class Up:
                        filename = fn
                        async def read(self, n=-1): return data if n < 0 else data[:n]
                    import concurrent.futures, contextvars
                    with concurrent.futures.ThreadPoolExecutor(1) as ex:                  # Playwright's handler thread already has a running loop
                        return j(ex.submit(contextvars.copy_context().run, asyncio.run, M.log_outfit(Up(), wd)).result())
                if getattr(self, "real_wardrobe", False):
                    r = self._real_wardrobe(M, req, path, q, body, parts)
                    if r is not None:
                        if r == 204: return route.fulfill(status=204)
                        return j(r[0], r[1]) if isinstance(r, tuple) else j(r)
                if path == "/api/history/week":
                    return j(M.history_week(date.fromisoformat(q["start"]) if q.get("start") else None))
                if path == "/api/calendar" and req.method == "GET":
                    return j(M.calendar(date.fromisoformat(q["start"]), date.fromisoformat(q["end"])))
                if path == "/api/history":
                    return j(M.history(int(q.get("days", 60))))
                if path == "/api/diary":
                    return j(M.diary(q.get("month", "")))
                if path == "/api/outfits":
                    return j(M.list_outfits())
                if path == "/api/calendar" and req.method == "POST":
                    return j(M.plan(M.CalendarIn(**(body or {}))), 201)
                if path.startswith("/api/calendar/"):
                    cid = int(parts[3])
                    if req.method == "DELETE": M.delete_calendar(cid); return route.fulfill(status=204)
                    return j(M.update_calendar(cid, body or {}))
                if path.startswith("/api/outfits/") and path.endswith("/wear"):
                    return j(M.wear(int(parts[3]), M.WearIn(**(body or {}))), 201)
                if path == "/api/style-memory":
                    return j(M.style_memory())
                if path == "/api/preferences":
                    return j(M.put_prefs(body or {}) if req.method == "PUT" else M.get_prefs())
                lid = int(parts[3])
                if len(parts) == 5 and parts[4] == "photo":
                    f = outfit_log.photo_path(lid)
                    return route.fulfill(status=200, content_type="image/jpeg", body=f.read_bytes()) if f else j({"detail": "Photo not found"}, 404)
                if len(parts) == 6 and parts[4] == "cut":
                    f = outfit_log.cut_path(lid, int(parts[5]))
                    return route.fulfill(status=200, content_type="image/png", body=f.read_bytes()) if f else j({"detail": "Not found"}, 404)
                if len(parts) == 5 and parts[4] == "confirm":
                    return j(M.confirm_log(lid, M.LogConfirmIn(**(body or {}))))
                if req.method == "GET": return j(M.get_log(lid))
                if req.method == "PATCH": return j(M.correct_log(lid, M.LogCorrectIn(**(body or {}))))
                if req.method == "DELETE": return j(M.delete_log(lid))
        except HE as e:
            return j({"detail": e.detail}, e.status_code)
        raise KeyError(f"{req.method} {path}")

    def _real_wardrobe(self, M, req, path, q, body, parts):
        """Items, categories, facets and summary through the real route functions. Returns data, (data, status), 204, or None when not handled here."""
        m = req.method
        if path == "/api/items" and m == "GET":
            return M.list_items(q=q.get("q", ""), category=q.get("category", ""), color=q.get("color", ""), brand=q.get("brand", ""), style=q.get("style", ""), occasion=q.get("occasion", ""),
                                season=q.get("season", ""), favorite=None if q.get("favorite") is None else q["favorite"] == "true", status=q.get("status", ""), sort=q.get("sort", "recent"),
                                unworn_days=int(q.get("unworn_days", 0)), palette=q.get("palette", ""), min_formality=int(q.get("min_formality", 0)), section=q.get("section", ""),
                                page=int(q.get("page", 1)), page_size=int(q.get("page_size", 24)))
        if path == "/api/items" and m == "POST":
            return M.create_item(M.ItemIn(**(body or {})), req.headers.get("idempotency-key")), 201
        if path == "/api/categories": return M.categories()
        if path == "/api/facets": return M.facets()
        if path == "/api/summary": return M.summary()
        if path.startswith("/api/items/") and len(parts) == 4:
            iid = int(parts[3])
            if m == "GET": return M.read_item(iid)
            if m == "PATCH": return M.update_item(iid, body or {})
            if m == "DELETE": M.delete_item(iid); return 204
        if path.startswith("/api/items/") and len(parts) == 5 and parts[4] == "usage": return M.item_usage(int(parts[3]))
        if path == "/api/outfits" and m == "POST": return M.create_outfit(M.OutfitIn(**(body or {})), req.headers.get("idempotency-key")), 201
        if path.startswith("/api/outfits/") and len(parts) == 4:
            oid = int(parts[3])
            if m == "GET": return M.read_outfit(oid)
            if m == "DELETE": M.delete_outfit(oid); return 204
        if path == "/api/data" and m == "DELETE": return M.delete_all(confirm=True)
        return None

    def _upload(self, route, req, j):
        from email import message_from_bytes
        from app import images
        raw = req.post_data_buffer or b""
        msg = message_from_bytes(b"Content-Type: " + req.headers["content-type"].encode() + b"\r\n\r\n" + raw)
        data = next((part.get_payload(decode=True) for part in msg.walk() if part.get_filename() is not None), b"")
        self.uploads.append({"bytes": len(data), "head": data[:12]})
        if len(data) > images.MAX_BYTES:
            return j({"detail": "Photo is larger than 8 MB."}, 413)
        try:
            with self._db():
                name, color = images.save_upload(data)
        except images.UploadError as e:
            return j({"detail": str(e)}, e.status)
        rec = recognise.classify(data)
        return j({"image": name, "image_url": f"/media/{name}", "suggested_color": color, "recognition": rec}, 201)

    # ------------------------------------------------------------------ endpoints
    def dispatch(self, c, method, path, q, body):
        p = path.removeprefix("/api")
        if p == "/extract/status":
            from app import outfit_extract as extract
            return extract.status()
        if p == "/auth/config":
            return {"demo_enabled": False, "invite_required": False, "recovery_available": False, "support_contact": self.support_contact, "operator_name": ""}
        if p in ("/auth/logout", "/auth/logout-all") and method == "POST":
            self.signed_in = False
            return {"ok": True}
        if p == "/auth/register" and method == "POST":
            if (body or {}).get("age_band") == "under_13":
                return 403, {"detail": "OFTLY is for people aged 13 and over."}
            if not (body or {}).get("age_band"):
                return 422, {"detail": [{"loc": ["body", "age_band"], "msg": "Field required"}]}
            self.signed_in = True; self.registered = body
            return 201, {"id": self.uid, "email": body["email"], "display_name": body.get("display_name", ""), "age_band": body["age_band"], "age_needed": False}
        if p == "/auth/age" and method == "POST":
            self.age_needed = False; self.age_set = (body or {}).get("age_band")
            return {"age_band": self.age_set, "age_needed": False}
        if p == "/auth/me":
            if not self.signed_in:
                return 401, {"detail": "Not signed in"}
            return {"id": self.uid, "email": "tester@example.com", "display_name": "Tester", "age_band": None if getattr(self, "age_needed", False) else "18_plus", "age_needed": bool(getattr(self, "age_needed", False))}
        if not self.signed_in:
            return 401, {"detail": "Not signed in"}
        if p == "/import-url":          # runs the REAL extractor on a scripted page; fetching/images are not simulated here (see test_importer_extract.py)
            from app import extract
            url = (body or {}).get("url", "")
            page = self.pages.get(url)
            if page is None:
                return {"ok": False, "status": "failed", "error": "Could not find that website.", "fields": {"product_url": url}, "report": [], "warnings": [], "extras": {}, "suggestions": []}
            if isinstance(page, str) and page.startswith("ERR:"):
                return {"ok": False, "status": "failed", "error": page[4:], "fields": {"product_url": url}, "report": [], "warnings": [], "extras": {}, "suggestions": []}
            ex = extract.extract(page, url)
            ok = bool(ex["fields"].get("name"))
            return {"ok": ok, "status": "partial" if ok else "failed", "fields": {"product_url": url, **ex["fields"]}, "report": ex["report"], "extras": ex["extras"],
                    "warnings": ex["notes"] + ["No usable product image was found. Please upload a photo."], "image": None, "image_url": None, "suggested_color": None, "suggestions": [],
                    "possible_duplicates": wardrobe_insights.duplicates_of({"product_url": url, **ex["fields"]}, service.load_items(c)),
                    **({} if ok else {"error": "No product information could be read from that page. Enter the details manually."})}
        if p == "/inspiration/search":
            from app import inspiration
            return {"query": q.get("q", ""), "kind": "keyword", "looks": [{**l, "saved_in": []} for l in inspiration.search(q.get("q", ""))]}
        if p == "/stylist":
            from app import request as rq
            r = rq.run(service.load_items(c), service.build_ctx(c, None, None, "", 0), (body or {}).get("text", ""))
            r["outfits"] = [service.public(o) for o in r["outfits"]]
            return r
        if p == "/faceoff/pair":
            from app import faceoff
            ctx = service.build_ctx(c, None, None, "", 0); outs, _ = engine.generate(service.load_items(c), ctx, 2, int(q.get("seed") or 0) or None)
            if len(outs) < 2: return {"ok": False, "message": "Face-Off needs two different outfits. Add a few more pieces (especially tops, bottoms or shoes) and try again."}
            r = faceoff.compare(outs[0]["items"], outs[1]["items"], ctx)
            return {"ok": True, "a": service.public(r["a"]), "b": service.public(r["b"]), "ai_pick": r["ai_pick"], "reason": r["reason"]}
        if p == "/faceoffs" and method == "POST":
            b = body or {}
            cur = c.execute("INSERT INTO faceoffs(a,b,ai_pick,choice) VALUES(?,?,?,?)", (engine.signature(b["a"]), engine.signature(b["b"]), b["ai_pick"], b["choice"]))
            if b["choice"] in ("a", "b"): c.execute("INSERT INTO feedback(signature,action) VALUES(?, 'like')", (engine.signature(b["a"] if b["choice"] == "a" else b["b"]),))
            return 201, {"id": cur.lastrowid}
        if p == "/faceoffs":
            return [dict(r) | {"a_names": [], "b_names": []} for r in c.execute("SELECT id,a,b,ai_pick,choice,created_at FROM faceoffs ORDER BY id DESC LIMIT 20")]
        if p == "/style-memory" and method == "GET":
            ctx = service.build_ctx(c, None, None, "", 0); items = {i["id"]: i for i in service.load_items(c)}
            pick = lambda sg: [{"id": k, "name": items[k]["name"]} for k, v in sorted(ctx["affinity"].items(), key=lambda kv: -sg * kv[1]) if k in items and sg * v > 0.05][:6]
            return {"preferences": ctx["prefs"], "liked": pick(1), "avoided": pick(-1), "signals": {r["action"]: r["n"] for r in c.execute("SELECT action, COUNT(*) n FROM feedback GROUP BY action")}, "colour_pairs": [], "colour_learning": True, "colour_min_observations": 3}
        if p == "/style-memory" and method == "DELETE":
            c.execute("DELETE FROM feedback"); return 204, None
        if p.startswith("/collections/") and method == "PATCH":
            cid = int(p.split("/")[2]); b = body or {}
            if "name" in b: c.execute("UPDATE collections SET name=? WHERE id=?", (b["name"].strip(), cid))
            if "cover" in b: c.execute("UPDATE collections SET cover_look_id=? WHERE id=?", (b["cover"], cid))
            r = c.execute("SELECT id,name,cover_look_id AS cover FROM collections WHERE id=?", (cid,)).fetchone(); return dict(r)
        if p.startswith("/collections/") and p.endswith("/move"):
            parts = p.split("/"); cid, lid, to = int(parts[2]), parts[4], (body or {})["to"]
            c.execute("INSERT OR IGNORE INTO collection_looks(collection_id, look_id) VALUES(?,?)", (to, lid)); c.execute("DELETE FROM collection_looks WHERE collection_id=? AND look_id=?", (cid, lid)); return {"ok": True}
        if p == "/editorial":
            from app import editorial
            return editorial.editorial(service.load_items(c), service.build_ctx(c, None, None, "", 0))
        if p.startswith("/items/") and p.endswith("/styling"):
            from app import styling
            iid = int(p.split("/")[2]); items = service.load_items(c)
            return styling.style_item(next(i for i in items if i["id"] == iid), items, service.build_ctx(c, None, None, "", 0))
        if p == "/inspiration":
            from app import inspiration
            saved = {}
            for r in c.execute("SELECT look_id, collection_id FROM collection_looks"):
                saved.setdefault(r["look_id"], []).append(r["collection_id"])
            return {"groups": inspiration.GROUPS, "looks": [{**l, "saved_in": saved.get(l["id"], [])} for l in inspiration.catalogue(q.get("group"))]}
        if p.startswith("/inspiration/") and p.endswith("/match"):
            from app import inspiration
            look = inspiration.BY_ID[p.split("/")[2]]; items = service.load_items(c)
            m = inspiration.match(look, items); by = {i["id"]: i for i in items}
            m["items"] = [{k: by[i][k] for k in ("id", "name", "category", "slot", "primary_color", "image_url")} for i in m["item_ids"]]
            return m
        if p == "/collections" and method == "GET":
            return [dict(r) for r in c.execute("SELECT c.id, c.name, c.cover_look_id AS cover, (SELECT COUNT(*) FROM collection_looks l WHERE l.collection_id=c.id) AS looks FROM collections c ORDER BY c.id")]
        if p == "/collections" and method == "POST":
            name = ((body or {}).get("name") or "").strip()
            if not name: return 422, {"detail": "Give the collection a name."}
            if c.execute("SELECT 1 FROM collections WHERE lower(name)=lower(?)", (name,)).fetchone(): return 409, {"detail": "You already have a collection with that name."}
            return 201, {"id": c.execute("INSERT INTO collections(name) VALUES(?)", (name,)).lastrowid, "name": name, "looks": 0}
        if p.startswith("/collections/"):
            from app import inspiration
            parts = p.split("/"); cid = int(parts[2])
            if len(parts) == 5 and parts[3] == "looks":
                if method == "PUT": c.execute("INSERT OR IGNORE INTO collection_looks(collection_id, look_id) VALUES(?,?)", (cid, parts[4]))
                else: c.execute("DELETE FROM collection_looks WHERE collection_id=? AND look_id=?", (cid, parts[4]))
                return 204, None
            if method == "DELETE":
                c.execute("DELETE FROM collections WHERE id=?", (cid,)); return 204, None
            row = c.execute("SELECT id, name, cover_look_id AS cover FROM collections WHERE id=?", (cid,)).fetchone()
            ids = [r["look_id"] for r in c.execute("SELECT look_id FROM collection_looks WHERE collection_id=? ORDER BY saved_at DESC", (cid,))]
            return {**dict(row), "looks": [l for i in ids for l in inspiration.catalogue() if l["id"] == i]}
        if p == "/categories":
            return [dict(r) for r in c.execute("SELECT id,label,slot,parent FROM categories ORDER BY sort,label")]
        if p == "/categories/personalise":
            g = q.get("gender", ""); return {"gender": g, "hidden_categories": {"male": ["skirts", "dresses"]}.get(g, [])}
        if p == "/recognition/status":
            return recognise.status()
        if p == "/preferences":
            if method == "PUT":
                top = {r["id"] for r in c.execute("SELECT id FROM categories WHERE parent=''")}
                hc = (body or {}).get("hidden_categories")
                if hc is not None and (any(x not in top for x in hc) or not (top - set(hc))):
                    return 422, {"detail": "Keep at least one category visible"}
                for k, v in (body or {}).items():
                    c.execute("INSERT OR REPLACE INTO preferences(key,value) VALUES(?,?)", (k, json.dumps(v)))
            return service.load_prefs(c)
        if p == "/summary":
            one = lambda s: c.execute(s).fetchone()[0]
            return {"total": one("SELECT COUNT(*) FROM items"), "available": one("SELECT COUNT(*) FROM items WHERE status='available'"),
                    "laundry": one("SELECT COUNT(*) FROM items WHERE status='laundry'"), "favorites": one("SELECT COUNT(*) FROM items WHERE favorite=1"),
                    "demo": 0, "saved_outfits": one("SELECT COUNT(*) FROM outfits"), "by_category": {}}
        if p == "/facets":
            col = lambda f: [r[0] for r in c.execute(f"SELECT DISTINCT {f} FROM items WHERE {f}!='' ORDER BY {f}")]
            return {"colors": col("primary_color"), "brands": col("brand"), "styles": col("style")}
        if p == "/items" and method == "POST":
            iid = service.insert_item(c, ItemIn(**(body or {})))
            return 201, service.load_items(c, " WHERE i.id=?", (iid,))[0]
        if p == "/items" and method == "GET":
            items = service.load_items(c, " ORDER BY i.id DESC")
            if q.get("category"):
                ids = {q["category"]} | {r["id"] for r in c.execute("SELECT id FROM categories WHERE parent=?", (q["category"],))}
                items = [i for i in items if i["category"] in ids]
            if q.get("color"): items = [i for i in items if (i.get("primary_color") or "").lower() == q["color"].lower() or q["color"].lower() in [x.lower() for x in i.get("secondary_colors") or []]]
            if q.get("q"): items = [i for i in items if q["q"].lower() in (i["name"] + " " + (i.get("brand") or "")).lower()]
            if q.get("favorite") == "true": items = [i for i in items if i.get("favorite")]
            n = int(q.get("page_size", 24))
            return {"items": items[:n], "total": len(items), "page": 1, "pages": max(1, -(-len(items) // n))}
        if p.startswith("/items/") and method == "GET":
            rows = service.load_items(c, " WHERE i.id=?", (int(p.split("/")[2]),))
            if not rows: return 404, {"detail": "Item not found"}
            return rows[0]
        if p == "/insights":
            return self.insights(c)
        if p == "/looks":
            return service.looks(c, (q.get("occasion") or "").strip().lower() or None, int(q.get("count", 6)), int(q.get("direction", 0)),
                                 [x for x in (q.get("avoid") or "").split(",") if x], int(q["seed"]) if q.get("seed") else None)
        if p == "/outfits/generate":
            return service.style_me(c, q.get("occasion"), q.get("season"), q.get("destination", ""), int(q.get("day", 0)),
                                    int(q.get("count", 3)), int(q["seed"]) if q.get("seed") else None, set(filter(None, q.get("exclude", "").split(";"))),
                                    int(q["anchor"]) if q.get("anchor") else None)
        if p == "/outfits/alternatives":
            m = OutfitCtx(**body)
            ctx = service.build_ctx(c, m.occasion, m.season, m.destination, m.day)
            return {"alternatives": engine.alternatives(service.load_items(c), set(m.item_ids), m.replace_id, ctx, m.limit)}
        if p == "/outfits/evaluate":
            m = OutfitCtx(**body)
            items = service.load_items(c, f" WHERE i.id IN ({','.join('?' * len(m.item_ids))})", m.item_ids)
            return service.public(engine.build(items, service.build_ctx(c, m.occasion, m.season, m.destination, m.day), describe=True))
        if p == "/outfits" and method == "POST":
            m = OutfitIn(**body)
            sig = engine.signature(m.item_ids)
            for r in c.execute("SELECT id FROM outfits"):
                if engine.signature([x[0] for x in c.execute("SELECT item_id FROM outfit_items WHERE outfit_id=?", (r["id"],))]) == sig:
                    return 201, self.outfit(c, r["id"])
            oid = c.execute("INSERT INTO outfits(name,notes,score,reason) VALUES(?,?,?,?)", (m.name, m.notes, m.score, m.reason)).lastrowid
            c.executemany("INSERT INTO outfit_items VALUES(?,?)", [(oid, i) for i in m.item_ids])
            c.execute("INSERT INTO feedback(signature,action) VALUES(?, 'save')", (sig,))
            return 201, self.outfit(c, oid)
        if p == "/outfits" and method == "GET":
            return [self.outfit(c, r[0]) for r in c.execute("SELECT id FROM outfits ORDER BY id DESC")]
        if p.startswith("/outfits/") and p.endswith("/wear"):
            oid = int(p.split("/")[2]); self.outfit(c, oid)
            cur = c.execute("INSERT INTO calendar(date,outfit_id,worn) VALUES(?,?,1)", (date.today().isoformat(), oid))
            ids = [x[0] for x in c.execute("SELECT item_id FROM outfit_items WHERE outfit_id=?", (oid,))]
            c.execute("INSERT INTO feedback(signature,action) VALUES(?,?)", (engine.signature(ids), "wear"))
            return 201, {"id": cur.lastrowid, "date": date.today().isoformat(), "worn": True, "outfit": self.outfit(c, oid)}
        if p.startswith("/outfits/") and method == "GET":
            return self.outfit(c, int(p.split("/")[2]))
        if p == "/feedback":
            m = FeedbackIn(**body)
            c.execute("INSERT INTO feedback(signature,action) VALUES(?,?)", (engine.signature(m.item_ids), m.action))
            return 201, {"ok": True}
        if p == "/calendar":
            return []
        if p == "/history":
            return {"entries": [], "rotation": {"not_worn_recently": []}}
        raise KeyError(f"{method} {path}")

    def outfit(self, c, oid):
        r = c.execute("SELECT * FROM outfits WHERE id=?", (oid,)).fetchone()
        if not r: raise KeyError(f"outfit {oid}")
        ids = [x[0] for x in c.execute("SELECT item_id FROM outfit_items WHERE outfit_id=?", (oid,))]
        items = engine.sort_items(service.load_items(c, f" WHERE i.id IN ({','.join('?' * len(ids))})", ids)) if ids else []
        d = dict(r)
        d.update(favorite=bool(d["favorite"]), items=items, item_ids=[i["id"] for i in items], signature=engine.signature(ids),
                 all_available=all(i["status"] == "available" for i in items),
                 wear_count=c.execute("SELECT COUNT(*) FROM calendar WHERE outfit_id=? AND worn=1", (oid,)).fetchone()[0])
        return d

    def insights(self, c):
        items = service.load_items(c)
        live = [i for i in items if i["status"] != "retired"]
        today, cutoff = date.today(), (date.today() - timedelta(days=30)).isoformat()
        coloured = [i for i in live if i.get("primary_color")]
        cols = {}
        for i in coloured: cols[i["primary_color"]] = cols.get(i["primary_color"], 0) + 1
        return {"total": len(live), "worn_30d": sum(1 for i in live if i["last_worn"] and i["last_worn"] >= cutoff),
                "never_worn": sum(1 for i in live if not i["wear_count"]), "dormant_60d": sum(1 for i in live if not i["last_worn"]),
                "colours": sorted(cols.items(), key=lambda kv: -kv[1])[:10],
                "neutral_share": round(sum(1 for i in coloured if i["primary_color"] in engine.NEUTRAL) / len(coloured), 2) if coloured else None,
                "dormant_90d": sum(1 for i in live if i["status"] == "available" and (not i["last_worn"] or i["last_worn"] < (today - timedelta(days=90)).isoformat())),
                "unlock": wardrobe_insights.unlock(items),
                "most_worn": [], "cost_per_wear": [], "wears_by_week": [0] * 8, "gaps": wardrobe_insights.gaps(items), "duplicates": wardrobe_insights.duplicates(items),
                "sites": [{"id": i["id"], "name": i["name"], "colour": i.get("primary_color") or "", "formality": i.get("formality") or 3,
                           "category": i["category"], "slot": i["slot"], "wears": i["wear_count"]} for i in live][:200]}


# ---------------------------------------------------------------------- sample wardrobes shared by the browser tests
def valid_wardrobe():
    rows = [("White shirt", "shirts", "white", 4), ("Black tee", "tshirts", "black", 2), ("Red top", "tops_blouses", "red", 3),
            ("Navy chinos", "pants", "navy", 3), ("Beige trousers", "pants", "beige", 3), ("Denim jeans", "jeans_shorts", "denim", 2),
            ("Brown loafers", "shoes", "brown", 4), ("Black boots", "shoes", "black", 3), ("White sneakers", "shoes", "white", 2),
            ("Tan tote", "bags", "tan", 3), ("Silver watch", "watches", "silver", 3)]
    return [dict(name=n, category=c, primary_color=col, formality=f) for n, c, col, f in rows]
