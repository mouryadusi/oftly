"""Paths and settings. Read from the environment at call time so tests can use temp dirs.

Data layout (one directory per account, so one user's data physically cannot be reached from another's request):
    <data>/accounts.db                 users, sessions, password-reset tokens, audit log
    <data>/users/<uuid>/oftly.db       that user's wardrobe, outfits, preferences
    <data>/users/<uuid>/media/*.jpg    that user's photos
The active user comes from the authenticated session (contextvar set by auth.AuthGuard); with no user, data access raises."""
import contextvars
import os
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
_uid: contextvars.ContextVar = contextvars.ContextVar("oftly_uid", default=None)
UID_RE = re.compile(r"^[0-9a-f]{32}$")


class NoUserContext(RuntimeError):
    """Raised when per-user data is requested outside an authenticated request."""


def env(name: str, default=None):
    """Setting OFTLY_<NAME> from the environment."""
    return os.environ.get("OFTLY_" + name, default)


def flag(name: str) -> bool:
    return str(env(name, "")).strip().lower() in ("1", "true", "yes", "on")


def data_dir() -> Path:
    p = Path(env("DATA", ROOT / "data"))
    p.mkdir(parents=True, exist_ok=True)
    return p


HOSTED_ENV_MARKERS = ("RENDER", "FLY_APP_NAME", "DYNO", "K_SERVICE", "RAILWAY_ENVIRONMENT", "WEBSITE_SITE_NAME")


def storage_status() -> dict:
    """Is the data folder on storage that survives a restart or redeploy?
    On most hosting platforms the container filesystem is wiped on every deploy and when an idle instance is replaced, which silently deletes every
    account and wardrobe. A folder that is a mount point (a persistent disk or a Docker volume) is durable. Anything else on a hosted platform is reported
    as "unverified" so the operator is warned. OFTLY_STORAGE_PERSISTENT=1 confirms durable storage that is not itself a mount point (for example a
    sub-folder of a mounted disk); OFTLY_REQUIRE_PERSISTENT_STORAGE=1 makes /api/ready fail until the storage is durable or confirmed."""
    d = data_dir()
    mounted = os.path.ismount(d)
    confirmed = flag("STORAGE_PERSISTENT")
    hosted = any(os.environ.get(m) for m in HOSTED_ENV_MARKERS)
    persistent = mounted or confirmed
    if persistent:
        state = "persistent"
    elif hosted:
        state = "unverified"          # hosted platform, folder is not a mount: accounts and wardrobes may be lost on the next deploy or restart
    else:
        state = "local"               # a developer machine or a self-managed server: nothing to warn about
    return {"state": state, "mounted": mounted, "confirmed": confirmed, "hosted": hosted, "required": flag("REQUIRE_PERSISTENT_STORAGE")}


def storage_ok() -> bool:
    s = storage_status()
    return True if not s["required"] else s["state"] == "persistent"       # a warning alone never takes the service down


def accounts_db_path() -> Path:
    return data_dir() / "accounts.db"


def set_user(uid):
    if uid is not None and not UID_RE.match(uid):
        raise ValueError("bad user id")
    return _uid.set(uid)


def reset_user(token):
    _uid.reset(token)


def current_uid():
    return _uid.get()


def user_dir() -> Path:
    uid = _uid.get()
    if not uid:
        raise NoUserContext("no authenticated user")
    p = data_dir() / "users" / uid
    p.mkdir(parents=True, exist_ok=True)
    return p


def media_dir() -> Path:
    p = user_dir() / "media"
    p.mkdir(parents=True, exist_ok=True)
    return p


def private_dir() -> Path:
    """Original uploaded outfit photos. NOT served by any route; only the owner's account folder holds them."""
    p = user_dir() / "private"
    p.mkdir(parents=True, exist_ok=True)
    return p


def db_path() -> Path:
    return user_dir() / "oftly.db"


_EMAIL = re.compile(r"^[^\s@<>\"':/\\]{1,64}@[^\s@<>\"':/\\]{1,190}\.[A-Za-z]{2,}$")
_HTTPS = re.compile(r"^https://[^\s<>\"']{4,300}$")


def support_contact() -> str:
    """Where users can reach whoever runs this installation (OFTLY_SUPPORT_CONTACT): an email address or an https:// link.
    Anything else (including javascript:, http:// and text with spaces) is ignored, so the app never shows an invented or unsafe contact."""
    v = str(env("SUPPORT_CONTACT", "") or "").strip()
    return v if (_EMAIL.match(v) or _HTTPS.match(v)) else ""


def demo_enabled() -> bool:
    """Sample items are OFF unless explicitly enabled (dev/test only). Never part of the normal experience."""
    return flag("ENABLE_DEMO")


def purge_user_dir(uid: str) -> bool:
    """Deletes one account's whole folder (database, photos, private originals) and VERIFIES it is gone.
    Returns False, after logging, if anything is left, so a failure is never silent (account deletion reports it)."""
    import logging
    import shutil
    d = data_dir() / "users" / uid
    if d.resolve().parent != (data_dir() / "users").resolve():
        raise ValueError("not an account folder")
    for _ in range(2):
        shutil.rmtree(d, ignore_errors=True)
        if not d.exists():
            return True
    logging.getLogger("oftly").error("account folder could not be fully removed; an operator must delete it (see docs/BACKUP_AND_RECOVERY.md)")
    return False
