"""SQLite access and a simple versioned migration list (append new SQL to MIGRATIONS)."""
import sqlite3
from contextlib import contextmanager
from .config import db_path

MIGRATIONS = ["""
CREATE TABLE categories(id TEXT PRIMARY KEY, label TEXT NOT NULL, slot TEXT NOT NULL, sort INTEGER DEFAULT 0);
CREATE TABLE items(
  id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, category TEXT NOT NULL REFERENCES categories(id),
  subcategory TEXT DEFAULT '', image TEXT, primary_color TEXT DEFAULT '', secondary_colors TEXT DEFAULT '[]',
  pattern TEXT DEFAULT 'solid', brand TEXT DEFAULT '', product_url TEXT DEFAULT '', price REAL,
  description TEXT DEFAULT '', style TEXT DEFAULT '', occasions TEXT DEFAULT '[]', seasons TEXT DEFAULT '[]',
  formality INTEGER DEFAULT 3, favorite INTEGER DEFAULT 0, status TEXT DEFAULT 'available',
  notes TEXT DEFAULT '', is_demo INTEGER DEFAULT 0, created_at TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE INDEX idx_items_cat ON items(category);
CREATE TABLE outfits(id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT DEFAULT '', notes TEXT DEFAULT '',
  favorite INTEGER DEFAULT 0, score REAL, reason TEXT DEFAULT '', created_at TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE outfit_items(outfit_id INTEGER NOT NULL REFERENCES outfits(id) ON DELETE CASCADE,
  item_id INTEGER NOT NULL REFERENCES items(id) ON DELETE CASCADE, PRIMARY KEY(outfit_id,item_id));
CREATE TABLE calendar(id INTEGER PRIMARY KEY AUTOINCREMENT, date TEXT NOT NULL,
  outfit_id INTEGER NOT NULL REFERENCES outfits(id) ON DELETE CASCADE, worn INTEGER DEFAULT 0, notes TEXT DEFAULT '');
CREATE INDEX idx_cal_date ON calendar(date);
CREATE TABLE feedback(id INTEGER PRIMARY KEY AUTOINCREMENT, signature TEXT NOT NULL, action TEXT NOT NULL,
  created_at TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE preferences(key TEXT PRIMARY KEY, value TEXT NOT NULL);
""", """
ALTER TABLE items ADD COLUMN material TEXT DEFAULT '';
CREATE TABLE collections(id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, created_at TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE collection_looks(collection_id INTEGER NOT NULL REFERENCES collections(id) ON DELETE CASCADE, look_id TEXT NOT NULL,
  saved_at TEXT DEFAULT CURRENT_TIMESTAMP, PRIMARY KEY(collection_id, look_id));
""", """
ALTER TABLE collections ADD COLUMN cover_look_id TEXT DEFAULT '';
CREATE TABLE faceoffs(id INTEGER PRIMARY KEY AUTOINCREMENT, a TEXT NOT NULL, b TEXT NOT NULL, ai_pick TEXT NOT NULL, choice TEXT NOT NULL, created_at TEXT DEFAULT CURRENT_TIMESTAMP);
""", """
ALTER TABLE categories ADD COLUMN parent TEXT DEFAULT '';
INSERT OR IGNORE INTO categories(id,label,slot,sort,parent) SELECT 'accessories','Accessories','accessory',9,'' WHERE EXISTS (SELECT 1 FROM categories);
UPDATE items SET category='accessories' WHERE category='other_accessories';
DELETE FROM categories WHERE id='other_accessories';
UPDATE categories SET parent='accessories' WHERE id IN ('watches','sunglasses','jewelry','belts');
UPDATE categories SET label='Accessories' WHERE id='accessories';
UPDATE categories SET sort = CASE id WHEN 'shirts' THEN 0 WHEN 'tshirts' THEN 1 WHEN 'tops_blouses' THEN 2 WHEN 'pants' THEN 3 WHEN 'jeans_shorts' THEN 4 WHEN 'skirts' THEN 5
  WHEN 'dresses' THEN 6 WHEN 'shoes' THEN 7 WHEN 'bags' THEN 8 WHEN 'accessories' THEN 9 WHEN 'watches' THEN 10 WHEN 'sunglasses' THEN 11 WHEN 'jewelry' THEN 12 WHEN 'belts' THEN 13 ELSE sort END;
"""]

# slot decides how the outfit generator uses a category (top, bottom, dress, shoes, bag, accessory)
# (id, label, slot, parent). "Accessories" is one category; watches, glasses, jewelry and belts live inside it (parent) and keep their own ids so styling rules stay precise.
DEFAULT_CATEGORIES = [
    ("shirts", "Shirts", "top", ""), ("tshirts", "T-shirts", "top", ""), ("tops_blouses", "Tops & Blouses", "top", ""),
    ("pants", "Pants & Trousers", "bottom", ""), ("jeans_shorts", "Jeans & Shorts", "bottom", ""),
    ("skirts", "Skirts", "bottom", ""), ("dresses", "Dresses & Frocks", "dress", ""),
    ("shoes", "Shoes & Footwear", "shoes", ""), ("bags", "Bags", "bag", ""), ("accessories", "Accessories", "accessory", ""),
    ("watches", "Watches", "accessory", "accessories"), ("sunglasses", "Glasses & Sunglasses", "accessory", "accessories"),
    ("jewelry", "Jewelry", "accessory", "accessories"), ("belts", "Belts", "accessory", "accessories"),
]

_ready: set = set()


def connect():
    path = db_path()
    if str(path) not in _ready:            # first touch of this account's database in this process: create/migrate schema (idempotent)
        init_db()
        _ready.add(str(path))
    c = sqlite3.connect(path)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA foreign_keys=ON")
    return c

@contextmanager
def _raw_conn():
    c = sqlite3.connect(db_path())
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA foreign_keys=ON")
    try:
        yield c
        c.commit()
    except Exception:
        c.rollback()
        raise
    finally:
        c.close()


@contextmanager
def conn():
    c = connect()
    try:
        yield c
        c.commit()
    except Exception:
        c.rollback()
        raise
    finally:
        c.close()

def init_db():
    with _raw_conn() as c:
        c.execute("CREATE TABLE IF NOT EXISTS schema_version(version INTEGER)")
        current = c.execute("SELECT MAX(version) v FROM schema_version").fetchone()["v"] or 0
        for n, sql in enumerate(MIGRATIONS, 1):
            if n > current:
                c.executescript(sql)
                c.execute("INSERT INTO schema_version VALUES(?)", (n,))
        if not c.execute("SELECT 1 FROM categories").fetchone():
            c.executemany("INSERT INTO categories(id,label,slot,sort,parent) VALUES(?,?,?,?,?)",
                          [(i, l, s, n, par) for n, (i, l, s, par) in enumerate(DEFAULT_CATEGORIES)])
