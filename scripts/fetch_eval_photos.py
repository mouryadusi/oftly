#!/usr/bin/env python3
"""Downloads the Pexels photographs listed in evaluation/pexels_provenance.json (run it on a machine that can reach pexels.com; the build sandbox cannot).
  python3 scripts/fetch_eval_photos.py --dest ~/oftly-eval/photos
For each entry it opens the photo's own Pexels page, takes the image address the page itself publishes (og:image), downloads that file, and writes
<dest>/provenance_downloaded.json with the download date (UTC), byte size and SHA256. It changes nothing in the repository and never sends your data anywhere."""
import argparse
import datetime
import hashlib
import json
import re
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
UA = {"User-Agent": "OFTLY-evaluation/1.0 (individual photo download for a private test set)"}


def image_url(html):
    """The image address a Pexels photo page publishes in its og:image tag, without size-reducing query parameters. None when absent."""
    m = re.search(r'<meta[^>]+property=["\']og:image["\'][^>]+content=["\']([^"\']+)', html) or re.search(r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+property=["\']og:image["\']', html)
    if not m:
        return None
    u = m.group(1).replace("&amp;", "&").split("?")[0]
    return u if u.startswith("https://images.pexels.com/photos/") else None


def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
        return r.read()


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--dest", required=True); a = ap.parse_args()
    dest = Path(a.dest).expanduser(); dest.mkdir(parents=True, exist_ok=True)
    prov = json.loads((ROOT / "evaluation" / "pexels_provenance.json").read_text()); out = []
    for e in prov["images"]:
        rec = {"id": e["id"], "source_url": e["source_url"]}
        try:
            u = image_url(get(e["source_url"]).decode("utf-8", "replace"))
            if not u: raise RuntimeError("page publishes no image address")
            data = get(u)
            if data[:3] != b"\xff\xd8\xff" and data[:8] != b"\x89PNG\r\n\x1a\n": raise RuntimeError("not a JPEG or PNG")
            (dest / e["file"]).write_bytes(data)
            rec.update(ok=True, image_url=u, bytes=len(data), sha256=hashlib.sha256(data).hexdigest(), downloaded_on=datetime.datetime.now(datetime.timezone.utc).date().isoformat())
        except Exception as ex:
            rec.update(ok=False, error=f"{type(ex).__name__}: {ex}")
        print(("ok   " if rec["ok"] else "FAIL ") + e["id"] + ("" if rec["ok"] else "  " + rec["error"])); out.append(rec)
    (dest / "provenance_downloaded.json").write_text(json.dumps(out, indent=1))
    print(f"{sum(r['ok'] for r in out)}/{len(out)} downloaded -> {dest}")


if __name__ == "__main__":
    main()
