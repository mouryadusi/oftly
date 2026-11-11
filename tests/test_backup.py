"""Backup / verify / restore, executed for real on real SQLite files and photos (standard library only)."""
import sqlite3

import pytest

from app import backup


def seed(root):
    (root / "users" / "u1" / "media").mkdir(parents=True)
    for p, v in ((root / "accounts.db", "alice"), (root / "users" / "u1" / "oftly.db", "shirt")):
        c = sqlite3.connect(p); c.execute("CREATE TABLE t(v)"); c.execute("INSERT INTO t VALUES(?)", (v,)); c.commit(); c.close()
    (root / "users" / "u1" / "media" / "a.jpg").write_bytes(b"\xff\xd8photo")
    return root


def test_backup_verify_restore_roundtrip(tmp_path):
    data = seed(tmp_path / "data")
    out = backup.make_backup(data, tmp_path / "backups")
    assert (out / "users" / "u1" / "media" / "a.jpg").read_bytes() == b"\xff\xd8photo"
    assert backup.verify(out) == (2, [])
    target = tmp_path / "restored"
    assert backup.restore(out, target) == 2
    assert sqlite3.connect(target / "users" / "u1" / "oftly.db").execute("SELECT v FROM t").fetchone()[0] == "shirt"
    assert (target / "users" / "u1" / "media" / "a.jpg").exists()


def test_backup_while_a_writer_holds_the_database_open_and_wal_mode(tmp_path):
    data = seed(tmp_path / "data")
    c = sqlite3.connect(data / "users" / "u1" / "oftly.db"); c.execute("PRAGMA journal_mode=WAL"); c.execute("INSERT INTO t VALUES('uncommitted-neighbour')"); c.commit()
    c.execute("BEGIN"); c.execute("INSERT INTO t VALUES('in-flight')")           # an open write transaction, as during a live request
    out = backup.make_backup(data, tmp_path / "backups")
    got = [r[0] for r in sqlite3.connect(out / "users" / "u1" / "oftly.db").execute("SELECT v FROM t ORDER BY rowid")]
    assert got == ["shirt", "uncommitted-neighbour"]                             # consistent: committed rows only, never half a transaction
    assert not list(out.rglob("*-wal")) and backup.verify(out)[1] == []
    c.rollback(); c.close()


def test_restore_refuses_to_overwrite_and_never_deletes(tmp_path):
    data = seed(tmp_path / "data"); out = backup.make_backup(data, tmp_path / "backups")
    with pytest.raises(FileExistsError):
        backup.restore(out, data)
    (data / "users" / "u1" / "media" / "new.jpg").write_bytes(b"x")
    backup.restore(out, data, replace=True)
    asides = [p for p in tmp_path.iterdir() if ".before-restore-" in p.name]
    assert len(asides) == 1 and (asides[0] / "users" / "u1" / "media" / "new.jpg").exists()      # old data kept
    assert not (data / "users" / "u1" / "media" / "new.jpg").exists()


def test_corrupt_or_foreign_backup_is_rejected_before_anything_changes(tmp_path):
    bad = tmp_path / "bad"; bad.mkdir(); (bad / "accounts.db").write_bytes(b"this is not sqlite" * 50)
    n, problems = backup.verify(bad)
    assert problems
    target = tmp_path / "target"; target.mkdir(); (target / "keep.txt").write_text("keep")
    with pytest.raises(ValueError):
        backup.restore(bad, target, replace=True)
    assert (target / "keep.txt").exists()
    empty = tmp_path / "empty"; empty.mkdir()
    assert backup.verify(empty)[1] and backup.main(["verify", str(empty)]) == 1


def test_cli_backup_and_missing_data(tmp_path, capsys):
    data = seed(tmp_path / "data")
    assert backup.main(["backup", "--data", str(data), "--to", str(tmp_path / "b")]) == 0 and "verified OK" in capsys.readouterr().out
    assert backup.main(["backup", "--data", str(tmp_path / "nope"), "--to", str(tmp_path / "b")]) == 1
