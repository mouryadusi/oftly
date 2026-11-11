"""Backup, verify and restore of the whole OFTLY data directory (accounts database + every account's database and photos).

    python -m app.backup backup  [--data DIR] [--to DIR]      consistent copy, safe while OFTLY is running (SQLite online-backup API)
    python -m app.backup verify  BACKUP_DIR                   integrity-check every database in a backup
    python -m app.backup restore BACKUP_DIR [--data DIR] [--replace]   restore; --replace first moves the current data aside, never deletes it

Standard library only. Backups contain personal data and password hashes: store them encrypted and delete old ones on your retention schedule
(a deleted account stays in older backups until those are deleted)."""
import argparse
import os
import shutil
import sqlite3
import sys
import time
from pathlib import Path


def _default_data():
    return Path(os.environ.get("OFTLY_DATA") or Path(__file__).resolve().parents[2] / "data")


def _copy_db(src: Path, dst: Path):
    dst.parent.mkdir(parents=True, exist_ok=True)
    s = sqlite3.connect(f"file:{src}?mode=ro", uri=True)
    d = sqlite3.connect(dst)
    try:
        s.backup(d)
        d.execute("PRAGMA journal_mode=DELETE")          # the copy is one self-contained file, no -wal/-shm companions
    finally:
        d.close(); s.close()


def make_backup(data: Path, dest_root: Path) -> Path:
    data, dest_root = Path(data), Path(dest_root)
    if not data.is_dir():
        raise FileNotFoundError(f"No data directory at {data}")
    out = dest_root / f"oftly-backup-{time.strftime('%Y%m%d-%H%M%S')}"
    n = 0
    while out.exists():                       # two backups in one second
        n += 1; out = dest_root / f"oftly-backup-{time.strftime('%Y%m%d-%H%M%S')}-{n}"
    out.mkdir(parents=True)
    for f in sorted(data.rglob("*")):
        rel = f.relative_to(data)
        if f.is_dir() or f.name.endswith(("-wal", "-shm", "-journal")):
            continue
        if f.suffix == ".db":
            _copy_db(f, out / rel)
        else:
            (out / rel).parent.mkdir(parents=True, exist_ok=True); shutil.copy2(f, out / rel)
    return out


def verify(backup: Path):
    """Returns (databases_checked, problems)."""
    bad, n = [], 0
    for f in sorted(Path(backup).rglob("*.db")):
        n += 1
        try:
            c = sqlite3.connect(f"file:{f}?mode=ro", uri=True)
            r = c.execute("PRAGMA integrity_check").fetchone()[0]
            c.close()
            if r != "ok":
                bad.append(f"{f.relative_to(backup)}: {r}")
        except sqlite3.DatabaseError as e:
            bad.append(f"{f.relative_to(backup)}: {e}")
    if n == 0:
        bad.append("no database files found: this is not an OFTLY backup")
    return n, bad


def restore(backup: Path, data: Path, replace=False):
    backup, data = Path(backup), Path(data)
    n, bad = verify(backup)
    if bad:
        raise ValueError("Backup failed verification, nothing restored: " + "; ".join(bad))
    if data.exists() and any(data.iterdir()):
        if not replace:
            raise FileExistsError(f"{data} is not empty. Stop OFTLY and use --replace; the current data is moved aside, not deleted.")
        aside = data.with_name(data.name + f".before-restore-{time.strftime('%Y%m%d-%H%M%S')}")
        data.rename(aside)
    shutil.copytree(backup, data)
    return n


def main(argv=None):
    ap = argparse.ArgumentParser(prog="python -m app.backup")
    ap.add_argument("cmd", choices=["backup", "verify", "restore"])
    ap.add_argument("path", nargs="?")
    ap.add_argument("--data"); ap.add_argument("--to", default="backups"); ap.add_argument("--replace", action="store_true")
    a = ap.parse_args(argv)
    data = Path(a.data) if a.data else _default_data()
    try:
        if a.cmd == "backup":
            out = make_backup(data, Path(a.to)); n, bad = verify(out)
            print(f"Backup written to {out} ({n} databases, {'verified OK' if not bad else 'PROBLEMS: ' + '; '.join(bad)})")
            return 1 if bad else 0
        if not a.path:
            print("BACKUP_DIR is required", file=sys.stderr); return 2
        if a.cmd == "verify":
            n, bad = verify(Path(a.path)); print(f"{n} databases checked; " + ("all OK" if not bad else "PROBLEMS: " + "; ".join(bad))); return 1 if bad else 0
        n = restore(Path(a.path), data, a.replace); print(f"Restored {n} databases into {data}. Start OFTLY and check you can sign in."); return 0
    except (OSError, ValueError) as e:
        print(f"Error: {e}", file=sys.stderr); return 1


if __name__ == "__main__":
    sys.exit(main())
