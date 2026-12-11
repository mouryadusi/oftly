#!/usr/bin/env python3
"""Download the recognition weights from the sources in deploy/recognition/models.json into a LOCAL directory, and verify them.

  python scripts/fetch_models.py --dest /models            # download, then verify against the pinned sha256 (refuses to continue if any differs)
  python scripts/fetch_models.py --dest /models --pin      # FIRST TIME on a trusted machine: download and WRITE the sha256 values into models.json
  python scripts/fetch_models.py --dest /models --verify   # verify only (no network)

Run at build/deploy time, never at request time: the server loads only these local files (HF_HUB_OFFLINE=1). Needs `huggingface_hub`
(installed with transformers). If no hash is pinned yet, verification FAILS closed unless --pin is given: an unpinned model is not "verified"."""
import argparse, hashlib, json, sys
from pathlib import Path

MANIFEST = Path(__file__).resolve().parent.parent / "deploy" / "recognition" / "models.json"


def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def files_of(dest, model):
    d = Path(dest) / model["dest"]
    return sorted(p for p in d.rglob("*") if p.is_file() and ".cache" not in p.parts)


def verify(dest, manifest):
    """-> list of problems (empty = verified)."""
    pins, problems = manifest.get("sha256") or {}, []
    for m in manifest["models"]:
        fs = files_of(dest, m)
        if not fs:
            problems.append(f"{m['id']}: no files in {Path(dest) / m['dest']}"); continue
        for p in fs:
            rel = f"{m['dest']}/{p.relative_to(Path(dest) / m['dest']).as_posix()}"
            want = pins.get(rel)
            if not want:
                problems.append(f"{rel}: no pinned sha256 (run --pin on a trusted machine first)")
            elif sha256_file(p) != want:
                problems.append(f"{rel}: sha256 does not match the pinned value")
    return problems


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dest", required=True); ap.add_argument("--pin", action="store_true"); ap.add_argument("--verify", action="store_true")
    a = ap.parse_args(argv)
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    if not a.verify:
        from huggingface_hub import snapshot_download
        for m in manifest["models"]:
            snapshot_download(repo_id=m["repo"], revision=m["revision"], local_dir=str(Path(a.dest) / m["dest"]),
                              allow_patterns=m.get("files") or None)
            print("downloaded", m["id"], "(", m["licence"], ")")
    if a.pin:
        pins = {}
        for m in manifest["models"]:
            for p in files_of(a.dest, m):
                pins[f"{m['dest']}/{p.relative_to(Path(a.dest) / m['dest']).as_posix()}"] = sha256_file(p)
        manifest["sha256"] = pins
        MANIFEST.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        print(f"pinned {len(pins)} files into {MANIFEST}; review and commit it")
        return 0
    problems = verify(a.dest, manifest)
    for p in problems:
        print("FAIL:", p)
    print("VERIFIED" if not problems else "NOT VERIFIED")
    return 0 if not problems else 1


if __name__ == "__main__":
    sys.exit(main())
