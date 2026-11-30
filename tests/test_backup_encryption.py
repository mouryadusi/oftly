"""scripts/backup.sh encryption round trip with real gpg (skipped where gpg is not installed)."""
import os
import shutil
import sqlite3
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
pytestmark = pytest.mark.skipif(not shutil.which("gpg"), reason="gpg not installed")


def run(cmd, env, **kw):
    return subprocess.run(cmd, cwd=ROOT, env={**os.environ, **env}, capture_output=True, text=True, **kw)


@pytest.fixture
def setup(tmp_path):
    data = tmp_path / "data"; data.mkdir()
    c = sqlite3.connect(data / "accounts.db"); c.execute("create table users(id text)"); c.execute("insert into users values('secret-user-marker')"); c.commit(); c.close()
    pw = tmp_path / "pw"; pw.write_text("a long random passphrase used only by this test"); pw.chmod(0o600)
    return tmp_path, data, pw


def test_encrypted_backup_hides_content_and_restores(setup):
    tmp, data, pw = setup
    r = run(["bash", "scripts/backup.sh", str(tmp / "out")], {"OFTLY_DATA": str(data), "OFTLY_BACKUP_PASSPHRASE_FILE": str(pw), "PYTHONPATH": str(ROOT / "backend")})
    assert r.returncode == 0, r.stderr
    f = Path(r.stdout.strip().splitlines()[-1]); assert f.suffix == ".gpg" and f.exists() and oct(f.stat().st_mode)[-3:] == "600"
    assert b"secret-user-marker" not in f.read_bytes() and not [p for p in (tmp / "out").iterdir() if p.is_dir()]       # no plain copy left behind
    r = run(["bash", "scripts/restore_encrypted.sh", str(f), str(tmp / "restored")], {"OFTLY_BACKUP_PASSPHRASE_FILE": str(pw)})
    assert r.returncode == 0, r.stderr
    db = next((tmp / "restored").rglob("accounts.db")); assert sqlite3.connect(db).execute("select id from users").fetchone()[0] == "secret-user-marker"


def test_wrong_passphrase_and_loose_permissions_are_refused(setup):
    tmp, data, pw = setup
    r = run(["bash", "scripts/backup.sh", str(tmp / "out")], {"OFTLY_DATA": str(data), "OFTLY_BACKUP_PASSPHRASE_FILE": str(pw), "PYTHONPATH": str(ROOT / "backend")})
    f = Path(r.stdout.strip().splitlines()[-1])
    bad = tmp / "bad"; bad.write_text("not the passphrase"); bad.chmod(0o600)
    assert run(["bash", "scripts/restore_encrypted.sh", str(f), str(tmp / "r2")], {"OFTLY_BACKUP_PASSPHRASE_FILE": str(bad)}).returncode != 0
    pw.chmod(0o644)
    r = run(["bash", "scripts/backup.sh", str(tmp / "out2")], {"OFTLY_DATA": str(data), "OFTLY_BACKUP_PASSPHRASE_FILE": str(pw), "PYTHONPATH": str(ROOT / "backend")})
    assert r.returncode != 0 and "chmod 600" in r.stderr


def test_unencrypted_backup_warns(setup):
    tmp, data, _ = setup
    r = run(["bash", "scripts/backup.sh", str(tmp / "out")], {"OFTLY_DATA": str(data), "PYTHONPATH": str(ROOT / "backend")}, env=None) if False else run(["bash", "scripts/backup.sh", str(tmp / "out")], {"OFTLY_DATA": str(data), "PYTHONPATH": str(ROOT / "backend"), "OFTLY_BACKUP_PASSPHRASE_FILE": ""})
    assert r.returncode == 0 and "NOT encrypted" in r.stderr
