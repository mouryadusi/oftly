"""3.0 security and privacy controls, run against real code and real SQLite through the FastAPI stand-in (see handler_harness).
Not covered here, and not claimed: real HTTP routing, real middleware ordering, real argon2 cost, TLS, load balancing."""
import io
import json
import logging
import sqlite3
import sys
import time
import uuid
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
import handler_harness  # noqa: E402
handler_harness.install()
from pydantic import ValidationError  # noqa: E402
from app import auth, config, db, netinfo, seclog  # noqa: E402
from app import main as M  # noqa: E402
from app.models import ItemIn  # noqa: E402


@pytest.fixture
def data(tmp_path, monkeypatch):
    monkeypatch.setenv("OFTLY_DATA", str(tmp_path)); db._ready.clear(); auth._init_done.clear(); auth._last_purge[0] = 0.0
    for k in ("OFTLY_TRUSTED_PROXIES", "OFTLY_AUDIT_SALT", "OFTLY_ALERT_WEBHOOK"):
        monkeypatch.delenv(k, raising=False)
    seclog._last.clear()
    tok = config.set_user(uuid.uuid4().hex)
    yield tmp_path
    config._uid.reset(tok)


class Req:
    def __init__(self, ip="198.51.100.4", xff="", ua="pytest"):
        self.client = type("C", (), {"host": ip})(); self.headers = {"x-forwarded-for": xff, "user-agent": ua}; self.scope = {"scheme": "http"}; self.url = type("U", (), {"scheme": "http"})()
        self.cookies = {}


class Resp:
    def __init__(self): self.cookies = {}
    def set_cookie(self, k, v, **kw): self.cookies[k] = v
    def delete_cookie(self, k, **kw): self.cookies.pop(k, None)


def audit_rows():
    with auth.acct() as c:
        return [dict(r) for r in c.execute("SELECT * FROM audit")]


# ---------------------------------------------------------------- client IP / privacy
def test_without_trusted_proxies_the_forwarded_header_is_ignored(data):
    assert netinfo.client_ip("203.0.113.9", "1.2.3.4") == "203.0.113.9"


def test_trusted_proxy_forwarded_address_is_used_and_spoofing_is_ignored(data, monkeypatch):
    monkeypatch.setenv("OFTLY_TRUSTED_PROXIES", "10.0.0.0/8, 172.18.0.2")
    assert netinfo.client_ip("10.0.0.5", "1.2.3.4") == "1.2.3.4"
    assert netinfo.client_ip("10.0.0.5", "9.9.9.9, 1.2.3.4, 10.0.0.9") == "1.2.3.4"          # client-supplied left entries are never trusted
    assert netinfo.client_ip("172.18.0.2", "") == "172.18.0.2"
    assert netinfo.client_ip("203.0.113.9", "1.2.3.4") == "203.0.113.9"                      # a direct, untrusted peer cannot choose its identity
    assert netinfo.client_ip("10.0.0.5", "not-an-ip") == "10.0.0.5"


def test_bad_proxy_configuration_fails_loudly(data, monkeypatch):
    monkeypatch.setenv("OFTLY_TRUSTED_PROXIES", "banana")
    with pytest.raises(RuntimeError):
        netinfo.client_ip("10.0.0.5", "")


def test_audit_log_never_holds_a_raw_ip_and_tags_are_stable_and_keyed(data, monkeypatch):
    auth.audit("login", "u1", "203.0.113.7"); auth.audit("login_failed", "u1", "203.0.113.7"); auth.audit("login", "u2", "203.0.113.8")
    rows = audit_rows(); assert all("203.0.113" not in json.dumps(r) for r in rows)
    assert rows[0]["ip"] == rows[1]["ip"] != rows[2]["ip"] and len(rows[0]["ip"]) == 16
    assert (data / ".audit_salt").exists() and oct((data / ".audit_salt").stat().st_mode)[-3:] == "600"
    monkeypatch.setenv("OFTLY_AUDIT_SALT", "another-secret"); assert netinfo.ip_tag("203.0.113.7") != rows[0]["ip"]
    assert netinfo.ip_tag("") == ""


def test_audit_rows_expire(data, monkeypatch):
    monkeypatch.setenv("OFTLY_AUDIT_RETENTION_DAYS", "30")
    auth.audit("login", "u1", "198.51.100.1")
    with auth.acct() as c:
        c.execute("UPDATE audit SET ts=?", (time.time() - 40 * 86400,))
    auth._last_purge[0] = 0.0; auth.audit("login", "u1", "198.51.100.1")
    assert len(audit_rows()) == 1


def test_no_api_payload_contains_an_ip(data):
    r = auth.register(auth.Register(email="ip@example.com", password="correct horse battery 91", age_band="18_plus", display_name="Ivy"), Req("203.0.113.55"), Resp())
    blob = json.dumps(r)
    assert "203.0.113.55" not in blob and "ip" not in {k.lower() for k in r}
    assert "203.0.113.55" not in json.dumps(auth.public_user({"id": "x", "email": "e", "display_name": "", "age_band": None}))


# ---------------------------------------------------------------- age
def test_registration_requires_an_age_band_and_never_a_birth_date(data):
    with pytest.raises(ValidationError):
        auth.Register(email="a@example.com", password="correct horse battery 91")
    with pytest.raises(ValidationError):
        auth.Register(email="a@example.com", password="correct horse battery 91", age_band="2001-02-03")
    assert "birth" not in json.dumps(auth.Register.model_json_schema()).lower()


def test_under_13_is_refused_and_nothing_is_stored(data):
    with pytest.raises(handler_harness.HTTPException) as e:
        auth.register(auth.Register(email="kid@example.com", password="correct horse battery 91", age_band="under_13"), Req(), Resp())
    assert e.value.status_code == 403
    with auth.acct() as c:
        assert c.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0
    assert [r["event"] for r in audit_rows()] == ["register_under_age"] and audit_rows()[0]["user_id"] is None


def test_teen_and_adult_accounts_store_only_the_band(data):
    for band in ("13_17", "18_plus"):
        r = auth.register(auth.Register(email=f"{band}@example.com", password="correct horse battery 91", age_band=band, display_name="Test"), Req(), Resp())
        assert r["age_band"] == band and r["age_needed"] is False
    with auth.acct() as c:
        assert {r[0] for r in c.execute("SELECT age_band FROM users")} == {"13_17", "18_plus"}


def test_existing_accounts_confirm_age_once(data):
    with auth.acct() as c:
        c.execute("INSERT INTO users(id,email,pw_hash,created_at) VALUES('old','old@example.com','x',1)")
        row = c.execute("SELECT id,email,display_name,age_band FROM users").fetchone()
    assert auth.public_user(row)["age_needed"] is True
    rq = Req(); rq.scope["oftly_user"] = dict(row)
    assert auth.set_age(auth.AgeIn(age_band="18_plus"), rq)["age_needed"] is False
    with pytest.raises(handler_harness.HTTPException) as e:
        auth.set_age(auth.AgeIn(age_band="13_17"), rq)
    assert e.value.status_code == 409                                                             # cannot be flipped afterwards
    with pytest.raises(handler_harness.HTTPException) as e:
        auth.set_age(auth.AgeIn(age_band="under_13"), rq)
    assert e.value.status_code == 403


# ---------------------------------------------------------------- logging and alerts
def test_log_lines_are_json_and_credentials_are_redacted(data):
    rec = logging.LogRecord("oftly.t", logging.INFO, "f", 1, "Authorization: Bearer abc.def.ghi failed", None, None)
    rec.fields = {"password": "hunter2hunter2", "nested": {"session_token": "zzz", "ok": "fine"}, "csrf_token": "t", "note": "Bearer qqq"}
    line = seclog.JsonFormatter().format(rec); d = json.loads(line)
    for secret in ("abc.def.ghi", "hunter2", "zzz", "qqq"):
        assert secret not in line
    assert d["password"] == "[redacted]" and d["nested"]["ok"] == "fine" and d["level"] == "INFO"


def test_exceptions_log_type_not_traceback(data):
    try:
        raise ValueError("password=hunter2hunter2")
    except ValueError:
        import sys as _s
        rec = logging.LogRecord("oftly.t", logging.ERROR, "f", 1, "boom", None, _s.exc_info())
    assert "hunter2" not in seclog.JsonFormatter().format(rec)


def test_alerts_fire_once_per_cooldown_and_webhook_is_https_only(data, monkeypatch, caplog):
    sent = []
    monkeypatch.setattr(seclog, "_post", lambda url, body: sent.append((url, body)))
    monkeypatch.setenv("OFTLY_ALERT_WEBHOOK", "http://insecure.example/hook")
    assert seclog.alert("x_event", key="k", email="a@b.c") is True and sent == []                  # http webhook refused
    monkeypatch.setenv("OFTLY_ALERT_WEBHOOK", "https://hooks.example/abc"); seclog._last.clear()
    assert seclog.alert("x_event", key="k", user_id="u", password="p") is True
    assert seclog.alert("x_event", key="k") is False                                                # cool-down
    time.sleep(0.1)
    assert sent and sent[0][0] == "https://hooks.example/abc" and sent[0][1]["password"] == "[redacted]"


def test_lockout_and_invite_guessing_raise_alerts(data, monkeypatch):
    got = []
    monkeypatch.setattr(seclog, "alert", lambda event, key="", **f: got.append(event) or True)
    monkeypatch.setenv("OFTLY_INVITE_CODES", "right-code")
    for _ in range(6):
        with pytest.raises(handler_harness.HTTPException):
            auth.register(auth.Register(email="g@example.com", password="correct horse battery 91", age_band="18_plus", invite="wrong"), Req("203.0.113.1"), Resp())
        auth.limiter.__dict__.get("hits", {}).clear() if hasattr(auth.limiter, "hits") else None
    assert "invite_guessing" in got


# ---------------------------------------------------------------- idempotency
def item(name="Tee", **k): return ItemIn(name=name, category="tshirts", primary_color="white", **k)


def count_items():
    with db.conn() as c: return c.execute("SELECT COUNT(*) FROM items").fetchone()[0]


def test_same_key_same_body_creates_one_item(data):
    a = M.create_item(item(), "retry-key-0001"); b = M.create_item(item(), "retry-key-0001")
    assert a["id"] == b["id"] and count_items() == 1


def test_no_key_keeps_old_behaviour(data):
    M.create_item(item()); M.create_item(item()); assert count_items() == 2


def test_same_key_different_body_is_refused(data):
    M.create_item(item("Tee"), "retry-key-0002")
    with pytest.raises(handler_harness.HTTPException) as e:
        M.create_item(item("Different"), "retry-key-0002")
    assert e.value.status_code == 422 and count_items() == 1


def test_key_is_scoped_to_the_route_and_the_account(data):
    M.create_item(item(), "shared-key-0003")
    ids = [i["id"] for i in M.list_items()["items"]]
    o = M.create_outfit(M.OutfitIn(item_ids=[ids[0], M.create_item(ItemIn(name="Jeans", category="pants", primary_color="blue"))["id"]]), "shared-key-0003")
    assert o["id"]                                                                                  # same key on another route is independent
    tok = config.set_user(uuid.uuid4().hex)
    try:
        M.create_item(item(), "shared-key-0003"); assert count_items() == 1                         # other account: independent
    finally:
        config._uid.reset(tok)


def test_failed_attempt_stays_retryable_and_bad_keys_rejected(data):
    bad = ItemIn(name="X", category="no-such-category")
    with pytest.raises(handler_harness.HTTPException):
        M.create_item(bad, "retry-key-0004")
    assert M.create_item(item(), "retry-key-0004")["id"]
    for k in ("short", "has spaces in it", "x" * 81, "semi;colon-key"):
        with pytest.raises(handler_harness.HTTPException) as e:
            M.create_item(item(), k)
        assert e.value.status_code == 422


def test_in_flight_duplicate_is_told_to_retry(data):
    with db.conn() as c:
        c.execute("INSERT INTO idempotency(key,route,body_hash,status,response,created_at) VALUES(?,?,?,0,'',?)",
                  ("inflight-0005", "POST /api/items", __import__("hashlib").sha256(json.dumps(item().model_dump(mode="json"), sort_keys=True, default=str).encode()).hexdigest(), "2999-01-01T00:00:00+00:00"))
    with pytest.raises(handler_harness.HTTPException) as e:
        M.create_item(item(), "inflight-0005")
    assert e.value.status_code == 409


def test_old_keys_expire(data):
    M.create_item(item(), "expiring-0006")
    with db.conn() as c:
        c.execute("UPDATE idempotency SET created_at='2000-01-01T00:00:00+00:00'")
    M.create_item(item(), "expiring-0006"); assert count_items() == 2


# ---------------------------------------------------------------- readiness / SQL injection
def test_ready_endpoint(data):
    assert M.ready() == {"status": "ready"}


PAYLOADS = ["' OR '1'='1", "'; DROP TABLE items; --", "\" OR 1=1 --", "%' UNION SELECT id,email FROM users --", "x'); DELETE FROM items; --", "\\", "\x00"]


@pytest.mark.parametrize("p", PAYLOADS)
def test_sql_injection_attempts_are_inert(data, p):
    M.create_item(item("Plain tee")); M.create_item(ItemIn(name=p[:100], category="shirts", brand=p[:60], notes=p, primary_color="blue")) if "\x00" not in p else None
    n = count_items()
    for kw in ({"q": p}, {"brand": p}, {"color": p}, {"style": p}, {"occasion": p}):
        r = M.list_items(**kw); assert isinstance(r["items"], list)
    if "\x00" not in p:                                                                              # NUL is stripped, i.e. an empty query
        assert M.list_items(q=p)["items"] == [] or all(p.lower() in json.dumps(i).lower() for i in M.list_items(q=p)["items"])      # never "everything"
    with db.conn() as c:
        assert c.execute("SELECT COUNT(*) FROM items").fetchone()[0] == n
        assert c.execute("SELECT name FROM sqlite_master WHERE name='items'").fetchone()


@pytest.mark.parametrize("sort", ["name; DROP TABLE items", "recent,(SELECT 1)", "1=1", "name DESC"])
def test_sort_parameter_cannot_inject(data, sort):
    M.create_item(item())
    try:
        r = M.list_items(sort=sort)
        assert isinstance(r["items"], list)
    except handler_harness.HTTPException as e:
        assert e.status_code == 422
    with db.conn() as c:
        assert c.execute("SELECT COUNT(*) FROM items").fetchone()[0] == 1


# ---------------------------------------------------------------- export / deletion completeness, docs in sync
def test_export_contains_account_and_logs_and_never_a_password_hash(data):
    with auth.acct() as c:
        c.execute("INSERT INTO users(id,email,pw_hash,display_name,created_at,age_band) VALUES('u1','me@example.com','SECRET-HASH','Me',1,'18_plus')")
        row = c.execute("SELECT id,email,display_name,age_band FROM users").fetchone()
    db.init_db()
    with db.conn() as c:
        c.execute("INSERT INTO outfit_logs(photo_sha,status,log_date,logged_at,plan) VALUES('abc','logged','2026-11-01','2026-11-01T10:00:00+00:00','{}')")
    rq = Req(); rq.scope["oftly_user"] = dict(row)
    body = M.export_json(rq).args[0]            # the harness's Response stub keeps its constructor args
    d = json.loads(body)
    assert d["account"] == {"email": "me@example.com", "display_name": "Me", "age_band": "18_plus"} and len(d["outfit_logs"]) == 1
    assert "SECRET-HASH" not in body and "pw_hash" not in body


def test_delete_all_removes_logs_idempotency_and_private_photos(data):
    db.init_db()
    (config.private_dir() / "log_x.jpg").write_bytes(b"jpg"); (config.private_dir() / "log_y.png").write_bytes(b"png")
    with db.conn() as c:
        c.execute("INSERT INTO outfit_logs(photo_sha,status,log_date,logged_at,plan) VALUES('abc','pending','2026-11-01','2026-11-01T10:00:00+00:00','{\"entries\":[{\"name\":\"Shirt\"}]}')")
    M.create_item(ItemIn(name="T", category="tshirts", primary_color="white"), "delete-key-0001")
    M.delete_all(confirm=True)
    with db.conn() as c:
        assert c.execute("SELECT COUNT(*) FROM outfit_logs").fetchone()[0] == 0 and c.execute("SELECT COUNT(*) FROM idempotency").fetchone()[0] == 0
    assert not list(config.private_dir().iterdir())


def test_generated_docs_match_the_code():
    import subprocess
    r = subprocess.run([sys.executable, str(Path(__file__).resolve().parents[1] / "scripts" / "gen_docs.py"), "--check"], capture_output=True, text=True,
                       env={**__import__("os").environ, "PYTHONPATH": str(Path(__file__).resolve().parents[1] / "backend")})
    assert r.returncode == 0, r.stdout + r.stderr


# ---------------------------------------------------------------- migrations and a coarse performance guard
def test_migrations_upgrade_an_older_database_without_losing_rows(data):
    """A database stopped at version 5 must reach the latest version with its rows intact."""
    with db._raw_conn() as c:                                         # build a database as version 5 would have left it
        c.execute("CREATE TABLE IF NOT EXISTS schema_version(version INTEGER)")
        for n, stmt in enumerate(db.MIGRATIONS[:5], 1):
            c.executescript(stmt)
            c.execute("INSERT INTO schema_version VALUES(?)", (n,))
        c.execute("INSERT INTO categories(id,label,slot,sort,parent) VALUES('tshirts','T-shirts','top',0,NULL)")
        c.execute("INSERT INTO items(name,category,primary_color) VALUES('legacy','tshirts','white')")
    db.init_db()
    with db.conn() as c:
        assert c.execute("SELECT MAX(version) FROM schema_version").fetchone()[0] == len(db.MIGRATIONS)
        assert c.execute("SELECT name FROM sqlite_master WHERE name='idempotency'").fetchone()
        assert c.execute("SELECT name FROM items").fetchone()[0] == 'legacy'
        assert c.execute("SELECT name FROM sqlite_master WHERE name='outfit_logs'").fetchone()
    db.init_db()                                                      # running again is a no-op
    with db.conn() as c:
        assert c.execute("SELECT COUNT(*) FROM schema_version").fetchone()[0] == len(db.MIGRATIONS)


def test_listing_a_few_hundred_items_stays_fast(data):
    import time
    db.init_db()
    with db.conn() as c:
        for i in range(400):
            c.execute("INSERT INTO items(name,category,primary_color) VALUES(?,?,?)", (f"Item {i}", "tshirts", "white"))
    t = time.perf_counter(); rows = M.list_items(page=1, page_size=100, unworn_days=0, palette="", min_formality=0); dt = time.perf_counter() - t
    assert dt < 2.0, f"listing took {dt:.2f}s"          # a coarse regression guard, not a benchmark
