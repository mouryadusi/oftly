"""Measures the real route functions on a real SQLite file with a large wardrobe. Prints medians in milliseconds. This is a local, single-process
measurement on whatever machine runs it, not a load test and not a statement about production."""
import statistics
import sys
import tempfile
import time
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tests"))
import handler_harness  # noqa: E402
handler_harness.install()
import os  # noqa: E402

os.environ["OFTLY_DATA"] = tempfile.mkdtemp()
from app import config, db  # noqa: E402
from app import main as M  # noqa: E402
from app.models import ItemIn, OutfitIn  # noqa: E402

db._ready.clear(); config.set_user(uuid.uuid4().hex)
CATS = ["shirts", "tshirts", "pants", "jeans_shorts", "jackets", "coats", "dresses", "skirts", "sneakers", "boots", "formal_shoes", "bags", "watches", "belts"]
N = int(sys.argv[1]) if len(sys.argv) > 1 else 600
ids = [M.create_item(ItemIn(name=f"Item {i}", category=CATS[i % len(CATS)], primary_color=["black", "white", "navy", "grey", "red"][i % 5]), None)["id"] for i in range(N)]
for k in range(0, 60):
    M.create_outfit(OutfitIn(name=f"O{k}", item_ids=ids[k:k + 3]), None)


def t(fn, n=15):
    xs = []
    for _ in range(n):
        a = time.perf_counter(); fn(); xs.append((time.perf_counter() - a) * 1000)
    return statistics.median(xs), max(xs)


def page(section, p):
    return M.list_items(section=section, page=p, page_size=100, unworn_days=0, palette="", min_formality=0)


print(f"items: {N}")
for s in ("clothes", "shoes", "accessories"):
    med, mx = t(lambda: page(s, 1)); print(f"list_items section={s:11s} page 1 (100 items): median {med:6.1f} ms  max {mx:6.1f} ms")
med, mx = t(lambda: M.item_usage(ids[0])); print(f"item_usage: median {med:6.1f} ms  max {mx:6.1f} ms")
med, mx = t(lambda: M.generate(occasion=None, season=None, destination="", day=0, count=3, seed=1, exclude=""), 5); print(f"generate 3 outfits: median {med:6.1f} ms  max {mx:6.1f} ms")
med, mx = t(lambda: M.list_outfits(), 5); print(f"list_outfits (60): median {med:6.1f} ms  max {mx:6.1f} ms")
