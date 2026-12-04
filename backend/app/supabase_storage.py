"""Supabase Storage, server side only. Holds the SECRET key, so it must never be imported by anything the phone can reach as code, and never logged.

STATUS: implemented and unit-tested against a fake transport. NOT wired into the upload route, and never run against a real Supabase project (no project access,
no key). OFTLY's uploads still go to the local per-account folder until you decide to migrate (docs/SUPABASE.md). Object paths are always `<user id>/<random>.<ext>`,
matching the bucket policies in supabase/migrations/0001_oftly_schema.sql, and the bucket is private: photos are only ever reached through short-lived signed URLs."""
import json
import os
import re
import urllib.error
import urllib.request
import uuid

_UID = re.compile(r"^[0-9a-fA-F-]{32,36}$")
_EXT = {"image/jpeg": "jpg", "image/png": "png", "image/webp": "webp"}


class SupabaseError(RuntimeError):
    """Never carries the key or the raw response body."""


class NotConfigured(SupabaseError):
    pass


class Storage:
    def __init__(self, url, secret_key, bucket, opener=urllib.request.urlopen):
        if not url.startswith("https://"):
            raise NotConfigured("SUPABASE_URL must be an https:// address.")
        if secret_key.startswith("sb_publishable_"):
            raise NotConfigured("SUPABASE_SERVICE_ROLE_KEY holds a publishable key. The server needs the secret key.")
        self.base, self._key, self.bucket, self._open = url.rstrip("/") + "/storage/v1", secret_key, bucket, opener

    def __repr__(self):
        return f"Storage(bucket={self.bucket!r})"          # the key is never part of a printed object

    def _call(self, method, path, body=None, content_type="application/json"):
        data = body if isinstance(body, (bytes, type(None))) else json.dumps(body).encode()
        req = urllib.request.Request(self.base + path, data=data, method=method,
                                     headers={"Authorization": f"Bearer {self._key}", "apikey": self._key, "Content-Type": content_type})
        try:
            with self._open(req, timeout=30) as r:
                raw = r.read()
            return json.loads(raw) if raw else {}
        except urllib.error.HTTPError as e:
            raise SupabaseError(f"Supabase Storage answered {e.code}.")                       # status only: bodies can echo request details
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            raise SupabaseError(f"Supabase Storage is not reachable ({type(e).__name__}).")
        except ValueError:
            raise SupabaseError("Supabase Storage sent a reply that could not be read.")

    @staticmethod
    def object_path(user_id, content_type):
        if not _UID.match(user_id or ""):
            raise SupabaseError("Invalid user id for a storage path.")
        if content_type not in _EXT:
            raise SupabaseError("Only JPEG, PNG and WebP photos can be stored.")
        return f"{user_id}/{uuid.uuid4().hex}.{_EXT[content_type]}"

    def upload(self, user_id, data: bytes, content_type: str) -> str:
        path = self.object_path(user_id, content_type)
        self._call("POST", f"/object/{self.bucket}/{path}", data, content_type)
        return path

    def signed_url(self, path: str, user_id: str, expires_in: int = 300) -> str:
        self._own(path, user_id)
        r = self._call("POST", f"/object/sign/{self.bucket}/{path}", {"expiresIn": max(30, min(int(expires_in), 3600))})
        rel = r.get("signedURL") or r.get("signedUrl")
        if not rel:
            raise SupabaseError("Supabase did not return a signed address.")
        return rel if rel.startswith("https://") else self.base + (rel if rel.startswith("/") else "/" + rel)

    def delete(self, paths, user_id: str):
        for p in paths:
            self._own(p, user_id)
        if paths:
            self._call("DELETE", f"/object/{self.bucket}", {"prefixes": list(paths)})

    def delete_account_folder(self, user_id: str):
        """Removes every photo of one person (used by the trusted account-deletion path)."""
        if not _UID.match(user_id or ""):
            raise SupabaseError("Invalid user id.")
        names = self._call("POST", f"/object/list/{self.bucket}", {"prefix": user_id + "/", "limit": 1000})
        paths = [f"{user_id}/{o['name']}" for o in names if isinstance(o, dict) and o.get("name")]
        if paths:
            self._call("DELETE", f"/object/{self.bucket}", {"prefixes": paths})
        return len(paths)

    @staticmethod
    def _own(path, user_id):
        if not _UID.match(user_id or "") or not path.startswith(user_id + "/") or ".." in path or path.count("/") != 1:
            raise SupabaseError("That object does not belong to this account.")


def configured(env=None):
    """Storage from the server environment, or raises NotConfigured naming what is missing (never the values)."""
    env = os.environ if env is None else env
    missing = [k for k in ("SUPABASE_URL", "SUPABASE_SERVICE_ROLE_KEY", "SUPABASE_BUCKET") if not env.get(k)]
    if missing:
        raise NotConfigured("Missing environment variables: " + ", ".join(missing))
    return Storage(env["SUPABASE_URL"], env["SUPABASE_SERVICE_ROLE_KEY"], env["SUPABASE_BUCKET"])
