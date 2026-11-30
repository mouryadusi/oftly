"""Idempotency-Key support for create operations that must not be duplicated by a retry (flaky mobile network, double tap, client backoff).

Client sends `Idempotency-Key: <8-80 chars of A-Z a-z 0-9 _ ->`. Per account, per route:
  * first request runs and its JSON result is stored for 24 hours;
  * the same key with the same body returns the stored result (no second record);
  * the same key with a different body is refused (422), because that is a client bug, not a retry;
  * the same key while the first request is still running is refused (409) so the client retries later.
Without the header the endpoint behaves exactly as before.
"""
import hashlib
import json
import re
import sqlite3
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException

from . import db

KEY_RE = re.compile(r"^[A-Za-z0-9_-]{8,80}$")
KEEP = timedelta(hours=24)


def _now():
    return datetime.now(timezone.utc).replace(microsecond=0)


def once(key, route, payload, fn):
    """Run fn() at most once for (key, route). fn must return something JSON-serialisable."""
    if not key:
        return fn()
    if not KEY_RE.match(key):
        raise HTTPException(422, "Idempotency-Key must be 8-80 characters: letters, digits, underscore or hyphen.")
    digest = hashlib.sha256(json.dumps(payload, sort_keys=True, default=str).encode()).hexdigest()
    with db.conn() as c:
        c.execute("DELETE FROM idempotency WHERE created_at < ?", ((_now() - KEEP).isoformat(),))
        try:
            c.execute("INSERT INTO idempotency(key,route,body_hash,status,response,created_at) VALUES(?,?,?,?,?,?)", (key, route, digest, 0, "", _now().isoformat()))
            mine = True
        except sqlite3.IntegrityError:
            mine = False
    if not mine:
        with db.conn() as c:
            r = c.execute("SELECT * FROM idempotency WHERE key=? AND route=?", (key, route)).fetchone()
        if r is None:                               # expired between the two statements: treat as a fresh key
            return once(key, route, payload, fn)
        if r["body_hash"] != digest:
            raise HTTPException(422, "This Idempotency-Key was already used for a different request.")
        if r["status"] == 0:
            raise HTTPException(409, "The first request with this key is still running. Try again shortly.", headers={"Retry-After": "2"})
        return json.loads(r["response"])
    try:
        out = fn()
    except BaseException:
        with db.conn() as c:                        # a failed attempt must stay retryable
            c.execute("DELETE FROM idempotency WHERE key=? AND route=?", (key, route))
        raise
    with db.conn() as c:
        c.execute("UPDATE idempotency SET status=1, response=? WHERE key=? AND route=?", (json.dumps(out, default=str), key, route))
    return out
