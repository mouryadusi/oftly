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
""", """
ALTER TABLE items ADD COLUMN source_image TEXT DEFAULT '';
ALTER TABLE items ADD COLUMN source_sha TEXT DEFAULT '';
ALTER TABLE items ADD COLUMN source_dhash TEXT DEFAULT '';
ALTER TABLE items ADD COLUMN cut_dhash TEXT DEFAULT '';
ALTER TABLE items ADD COLUMN extraction_confidence REAL;
ALTER TABLE items ADD COLUMN extraction_notes TEXT DEFAULT '[]';
CREATE INDEX idx_items_source_sha ON items(source_sha);
""",
"""CREATE TABLE outfit_logs(
  id INTEGER PRIMARY KEY AUTOINCREMENT, photo_sha TEXT NOT NULL, photo_dhash TEXT NOT NULL DEFAULT '', photo TEXT NOT NULL DEFAULT '',
  status TEXT NOT NULL CHECK(status IN ('pending','logged','cancelled')), log_date TEXT NOT NULL, logged_at TEXT NOT NULL,
  plan TEXT NOT NULL DEFAULT '{}', outfit_id INTEGER REFERENCES outfits(id) ON DELETE SET NULL, calendar_id INTEGER, created TEXT NOT NULL DEFAULT '{}');
CREATE UNIQUE INDEX idx_logs_live_sha ON outfit_logs(photo_sha) WHERE status!='cancelled';
CREATE INDEX idx_logs_status ON outfit_logs(status);
ALTER TABLE calendar ADD COLUMN worn_at TEXT NOT NULL DEFAULT '';
ALTER TABLE calendar ADD COLUMN log_id INTEGER;
""",
"""CREATE TABLE idempotency(
  key TEXT NOT NULL CHECK(length(key) BETWEEN 8 AND 80), route TEXT NOT NULL, body_hash TEXT NOT NULL, status INTEGER NOT NULL DEFAULT 0 CHECK(status IN (0,1)),
  response TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL, PRIMARY KEY(key, route));
CREATE INDEX idx_idem_created ON idempotency(created_at);
""", """
-- 5.0: jackets, coats, traditional and other clothing, and footwear types (the same list as NEW_CATEGORIES below)
INSERT OR IGNORE INTO categories(id,label,slot,sort,parent) SELECT 'jackets','Jackets','outer',(SELECT COALESCE(MAX(sort),0)+1 FROM categories),'' WHERE EXISTS (SELECT 1 FROM categories);
INSERT OR IGNORE INTO categories(id,label,slot,sort,parent) SELECT 'coats','Coats','outer',(SELECT COALESCE(MAX(sort),0)+1 FROM categories),'' WHERE EXISTS (SELECT 1 FROM categories);
INSERT OR IGNORE INTO categories(id,label,slot,sort,parent) SELECT 'traditional','Traditional clothing','other',(SELECT COALESCE(MAX(sort),0)+1 FROM categories),'' WHERE EXISTS (SELECT 1 FROM categories);
INSERT OR IGNORE INTO categories(id,label,slot,sort,parent) SELECT 'other_clothing','Other clothing','other',(SELECT COALESCE(MAX(sort),0)+1 FROM categories),'' WHERE EXISTS (SELECT 1 FROM categories);
INSERT OR IGNORE INTO categories(id,label,slot,sort,parent) SELECT 'sneakers','Sneakers','shoes',(SELECT COALESCE(MAX(sort),0)+1 FROM categories),'shoes' WHERE EXISTS (SELECT 1 FROM categories);
INSERT OR IGNORE INTO categories(id,label,slot,sort,parent) SELECT 'formal_shoes','Formal shoes','shoes',(SELECT COALESCE(MAX(sort),0)+1 FROM categories),'shoes' WHERE EXISTS (SELECT 1 FROM categories);
INSERT OR IGNORE INTO categories(id,label,slot,sort,parent) SELECT 'boots','Boots','shoes',(SELECT COALESCE(MAX(sort),0)+1 FROM categories),'shoes' WHERE EXISTS (SELECT 1 FROM categories);
INSERT OR IGNORE INTO categories(id,label,slot,sort,parent) SELECT 'sandals','Sandals','shoes',(SELECT COALESCE(MAX(sort),0)+1 FROM categories),'shoes' WHERE EXISTS (SELECT 1 FROM categories);
INSERT OR IGNORE INTO categories(id,label,slot,sort,parent) SELECT 'heels','Heels','shoes',(SELECT COALESCE(MAX(sort),0)+1 FROM categories),'shoes' WHERE EXISTS (SELECT 1 FROM categories);
INSERT OR IGNORE INTO categories(id,label,slot,sort,parent) SELECT 'flats','Flats','shoes',(SELECT COALESCE(MAX(sort),0)+1 FROM categories),'shoes' WHERE EXISTS (SELECT 1 FROM categories);
INSERT OR IGNORE INTO categories(id,label,slot,sort,parent) SELECT 'other_shoes','Other footwear','shoes',(SELECT COALESCE(MAX(sort),0)+1 FROM categories),'shoes' WHERE EXISTS (SELECT 1 FROM categories);
""", """
-- 5.1: a traditional garment is styled as a complete one-piece look (with shoes and accessories), like a dress; only the built-in row is changed
UPDATE categories SET slot='dress' WHERE id='traditional' AND slot='other';
"""]

# slot decides how the outfit generator uses a category (top, bottom, dress, shoes, bag, accessory)
# (id, label, slot, parent). "Accessories" is one category; watches, glasses, jewelry and belts live inside it (parent) and keep their own ids so styling rules stay precise.
# Added in 5.0 (migration 8 adds them to existing accounts). "outer" and "other" slots are stored and shown on the clothes stand but the
# outfit generator does not yet build outfits around them: it only combines tops, bottoms, dresses, shoes, bags and accessories.
NEW_CATEGORIES = [
    ("jackets", "Jackets", "outer", ""), ("coats", "Coats", "outer", ""),
    ("traditional", "Traditional clothing", "dress", ""), ("other_clothing", "Other clothing", "other", ""),
    ("sneakers", "Sneakers", "shoes", "shoes"), ("formal_shoes", "Formal shoes", "shoes", "shoes"), ("boots", "Boots", "shoes", "shoes"),
    ("sandals", "Sandals", "shoes", "shoes"), ("heels", "Heels", "shoes", "shoes"), ("flats", "Flats", "shoes", "shoes"),
    ("other_shoes", "Other footwear", "shoes", "shoes"),
]

DEFAULT_CATEGORIES = [
    ("shirts", "Shirts", "top", ""), ("tshirts", "T-shirts", "top", ""), ("tops_blouses", "Tops & Blouses", "top", ""),
    ("pants", "Pants & Trousers", "bottom", ""), ("jeans_shorts", "Jeans & Shorts", "bottom", ""),
    ("skirts", "Skirts", "bottom", ""), ("dresses", "Dresses & Frocks", "dress", ""),
    ("shoes", "Shoes & Footwear", "shoes", ""), ("bags", "Bags", "bag", ""), ("accessories", "Accessories", "accessory", ""),
    ("watches", "Watches", "accessory", "accessories"), ("sunglasses", "Glasses & Sunglasses", "accessory", "accessories"),
    ("jewelry", "Jewelry", "accessory", "accessories"), ("belts", "Belts", "accessory", "accessories"),
    *NEW_CATEGORIES,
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
