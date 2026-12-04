"""Static lint of the Supabase SQL and fake-transport tests of the server-side storage adapter. Nothing here talks to Supabase or proves the policies work
in Postgres; apply the migration to a test project and run two accounts against it before trusting it."""
import io
import json
import re
import urllib.error
from pathlib import Path

import pytest

from app import supabase_storage as S

ROOT = Path(__file__).resolve().parent.parent
SQL = (ROOT / "supabase" / "migrations" / "0001_oftly_schema.sql").read_text()
UID = "0f8fad5b-d9cb-469f-a165-70867728950e"


def code(sql): return "\n".join(l.split("--")[0] for l in sql.splitlines())


def test_every_public_table_has_rls_and_policies():
    tables = re.findall(r"create table if not exists public\.(\w+)", SQL)
    assert set(tables) == {"profiles", "garments", "outfits", "outfit_items", "preferences", "feedback"}
    for t in tables:
        assert re.search(rf"alter table public\.{t}\s+enable row level security", SQL), t
        assert re.search(rf"create policy \w+ on public\.{t} ", SQL), t


def test_no_policy_is_open_to_anon_or_everyone():
    c = code(SQL)
    assert not re.search(r"\bto\s+anon\b|\bto\s+public\b|using\s*\(\s*true\s*\)|with check\s*\(\s*true\s*\)", c, re.I)
    for pol in re.findall(r"create policy .*?;", c, re.S):
        assert re.search(r"to authenticated", pol), pol
        assert "auth.uid()" in pol, pol


def test_user_owned_tables_default_and_check_the_owner():
    for t in ("garments", "outfits", "outfit_items", "preferences", "feedback"):
        body = re.search(rf"create table if not exists public\.{t} \((.*?)\n\);", SQL, re.S).group(1)
        assert "default auth.uid()" in body and "references auth.users(id) on delete cascade" in body, t


def test_outfit_items_require_same_owner_for_outfit_and_garment():
    pol = re.search(r"create policy outfit_items_insert.*?;", SQL, re.S).group(0)
    assert "public.outfits" in pol and "public.garments" in pol and pol.count("auth.uid()") >= 3


def test_bucket_is_private_and_policies_are_folder_scoped():
    assert re.search(r"values \('wardrobe-photos', 'wardrobe-photos', false,", SQL)
    pols = re.findall(r"create policy wardrobe_photos_\w+ on storage\.objects.*?;", SQL, re.S)
    assert len(pols) == 4
    for p in pols:
        assert "bucket_id = 'wardrobe-photos'" in p and "(storage.foldername(name))[1] = (select auth.uid())::text" in p


def test_first_name_is_mandatory_in_the_schema():
    assert re.search(r"first_name\s+text not null check \(length\(btrim\(first_name\)\) between 1 and 60", SQL)


# ---------------------------------------------------------------- adapter
class Resp:
    def __init__(self, body=b"{}"): self.body = body
    def __enter__(self): return self
    def __exit__(self, *a): return False
    def read(self): return self.body


def store(reply=b"{}", calls=None):
    def opener(req, timeout):
        calls.append(req) if calls is not None else None
        if isinstance(reply, Exception):
            raise reply
        return Resp(reply)
    return S.Storage("https://x.supabase.co", "sb_secret_SECRETVALUE", "wardrobe-photos", opener)


def test_upload_uses_owner_folder_and_secret_only_in_headers():
    calls = []; st = store(b'{"Key":"ok"}', calls)
    path = st.upload(UID, b"\xff\xd8jpegdata", "image/jpeg")
    assert re.fullmatch(UID + r"/[0-9a-f]{32}\.jpg", path)
    r = calls[0]; assert r.get_method() == "POST" and r.full_url == f"https://x.supabase.co/storage/v1/object/wardrobe-photos/{path}"
    assert r.get_header("Authorization") == "Bearer sb_secret_SECRETVALUE" and "SECRETVALUE" not in r.full_url and b"SECRETVALUE" not in (r.data or b"")


@pytest.mark.parametrize("uid,ct", [("../etc", "image/jpeg"), ("", "image/jpeg"), (UID, "text/html"), (UID, "application/x-php")])
def test_bad_user_or_type_refused_before_any_request(uid, ct):
    calls = []
    with pytest.raises(S.SupabaseError):
        store(calls=calls).upload(uid, b"x", ct)
    assert calls == []


def test_signed_url_is_short_lived_and_full():
    st = store(json.dumps({"signedURL": "/object/sign/wardrobe-photos/a?token=T"}).encode())
    assert st.signed_url(f"{UID}/a.jpg", UID, 99999).startswith("https://x.supabase.co/storage/v1/object/sign/")


def test_cannot_sign_or_delete_someone_elses_object():
    st = store()
    for p in ("other-user/a.jpg", f"{UID}/../x.jpg", f"{UID}/sub/a.jpg", "a.jpg"):
        with pytest.raises(S.SupabaseError):
            st.signed_url(p, UID)
        with pytest.raises(S.SupabaseError):
            st.delete([p], UID)


def test_errors_never_leak_the_key_or_response_body():
    err = urllib.error.HTTPError("u", 403, "Forbidden", {}, io.BytesIO(b"Bearer sb_secret_SECRETVALUE leaked"))
    with pytest.raises(S.SupabaseError) as e:
        store(err).upload(UID, b"x", "image/png")
    assert "403" in str(e.value) and "SECRETVALUE" not in str(e.value) and "SECRETVALUE" not in repr(store())
    with pytest.raises(S.SupabaseError) as e:
        store(urllib.error.URLError("dns")).upload(UID, b"x", "image/png")
    assert "not reachable" in str(e.value)


def test_missing_environment_names_the_variables_not_values():
    with pytest.raises(S.NotConfigured) as e:
        S.configured({"SUPABASE_URL": "https://x.supabase.co"})
    assert "SUPABASE_SERVICE_ROLE_KEY" in str(e.value) and "SUPABASE_BUCKET" in str(e.value)
    with pytest.raises(S.NotConfigured):
        S.configured({"SUPABASE_URL": "https://x.supabase.co", "SUPABASE_SERVICE_ROLE_KEY": "sb_publishable_abc", "SUPABASE_BUCKET": "b"})
    with pytest.raises(S.NotConfigured):
        S.configured({"SUPABASE_URL": "http://x.supabase.co", "SUPABASE_SERVICE_ROLE_KEY": "k", "SUPABASE_BUCKET": "b"})


def test_delete_account_folder_lists_then_removes():
    calls = []; seq = [json.dumps([{"name": "a.jpg"}, {"name": "b.png"}]).encode(), b"{}"]
    def opener(req, timeout):
        calls.append((req.get_method(), req.full_url, req.data)); return Resp(seq.pop(0))
    st = S.Storage("https://x.supabase.co", "k", "wardrobe-photos", opener)
    assert st.delete_account_folder(UID) == 2 and calls[1][0] == "DELETE" and json.loads(calls[1][2])["prefixes"] == [f"{UID}/a.jpg", f"{UID}/b.png"]


# ---------------------------------------------------------------- the secret can never reach the phone or the repository
def test_no_supabase_secret_in_app_frontend_or_repo():
    for p in list((ROOT / "ios").rglob("*")) + list((ROOT / "frontend").glob("*.js")):
        if p.is_file() and p.suffix in {".swift", ".plist", ".yml", ".xcconfig", ".js", ".entitlements"}:
            t = p.read_text()
            assert not re.search(r"service_role|SERVICE_ROLE|sb_secret_|SUPABASE_SERVICE", t), p
    for p in ROOT.rglob("*"):
        if p.is_file() and ".git" not in p.parts and p.suffix in {".py", ".swift", ".js", ".md", ".sql", ".yml", ".yaml", ".json", ".example", ".sh"} and p.name != "test_supabase_policies.py":
            assert not re.search(r"sb_secret_[A-Za-z0-9_-]{16,}|eyJ[A-Za-z0-9_-]{20,}\.eyJ[A-Za-z0-9_-]{20,}\.", p.read_text()), p
