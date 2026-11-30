"""Structured JSON logging with redaction, and security alerts.

Every record is one JSON line. Values under sensitive keys (password, token, cookie, authorization, secret, key) and anything that looks
like a bearer token are replaced before the line is written, so credentials cannot reach the logs even if a caller passes them by mistake.
Request bodies are never logged.

alert(event, **fields) writes a CRITICAL line with "alert": true (route that to your log monitor) and, if OFTLY_ALERT_WEBHOOK is set to an
https URL, posts the same small JSON body there once per event/key per cool-down. No email address or IP is included.
"""
import json
import logging
import re
import threading
import time
import urllib.request

from . import config

SENSITIVE = re.compile(r"pass|token|cookie|authorization|secret|key|session", re.I)
BEARER = re.compile(r"(bearer\s+)[A-Za-z0-9._~+/=-]+", re.I)
_last = {}
_lock = threading.Lock()


def redact(value, key=""):
    if SENSITIVE.search(key or ""):
        return "[redacted]"
    if isinstance(value, dict):
        return {k: redact(v, str(k)) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [redact(v, key) for v in value]
    if isinstance(value, str):
        return BEARER.sub(r"\1[redacted]", value)
    return value


class JsonFormatter(logging.Formatter):
    def format(self, r):
        body = {"ts": round(r.created, 3), "level": r.levelname, "logger": r.name, "msg": BEARER.sub(r"\1[redacted]", r.getMessage())}
        extra = getattr(r, "fields", None)
        if extra:
            body.update(redact(extra))
        if r.exc_info:
            body["exc"] = r.exc_info[0].__name__          # type only: tracebacks can contain request data
        return json.dumps(body, default=str)


def setup():
    """Idempotent. Called once at startup by main.py."""
    lg = logging.getLogger("oftly")
    if any(isinstance(h.formatter, JsonFormatter) for h in lg.handlers):
        return
    h = logging.StreamHandler()
    h.setFormatter(JsonFormatter())
    lg.addHandler(h)
    lg.setLevel(str(config.env("LOG_LEVEL", "INFO")).upper())
    lg.propagate = False


def _post(url, body):
    try:
        req = urllib.request.Request(url, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"}, method="POST")
        urllib.request.urlopen(req, timeout=5).read(1)            # bounded, best effort: alerting must never break a request
    except Exception:
        logging.getLogger("oftly.alert").warning("alert webhook failed")


def alert(event, key="", cooldown=300, **fields):
    now = time.time()
    with _lock:
        if now - _last.get((event, key), 0) < cooldown:
            return False
        _last[(event, key)] = now
    logging.getLogger("oftly.alert").critical(event, extra={"fields": {"alert": True, "event": event, **fields}})
    url = str(config.env("ALERT_WEBHOOK", ""))
    if url.startswith("https://"):
        threading.Thread(target=_post, args=(url, redact({"event": event, **fields})), daemon=True).start()
    return True
