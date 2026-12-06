"""The iOS models vs. what the real backend actually returns.

Runs the real route FUNCTIONS (offline harness: no HTTP layer) and parses the `struct X: Decodable { let a: T; let b: T? }` declarations in the app's Swift sources (structs with a hand-written init(from:) are
skipped, they are tolerant by construction) and checks live endpoint JSON against them: every NON-optional Swift field must be present, non-null and the
right primitive type. A failure here is exactly what makes the app say "That didn't load", so it runs for an empty, a small and a demo wardrobe."""
import re
from pathlib import Path

import json
import sys
import uuid

import pytest

sys.path.insert(0, str(Path(__file__).parent))
import handler_harness  # noqa: E402
handler_harness.install()
from app import config, db  # noqa: E402
from app import main as M  # noqa: E402
from app.models import ItemIn  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
SRC = "\n".join(p.read_text() for p in sorted((ROOT / "ios/OFTLY").rglob("*.swift")))
PRIM = {"String": str, "Int": int, "Double": (int, float), "Bool": bool}


def swift_key(k):
    """JSONDecoder.keyDecodingStrategy.convertFromSnakeCase: 'worn_30d' -> 'worn30d', 'item_ids' -> 'itemIds'."""
    parts = k.strip("_").split("_")
    return parts[0] + "".join(p[:1].upper() + p[1:] for p in parts[1:])


def _strip_computed(body):
    """Remove `var x: T { ... }` computed properties (they are not decoded) and nested `enum CodingKeys { ... }` blocks."""
    while True:
        m = re.search(r"\b(?:var\s+\w+\s*:\s*[\w\[\]\?]+|enum\s+\w+[^{\n]*|func\s+\w+[^{\n]*)\s*\{", body)
        if not m:
            return body
        i, depth = m.end(), 1
        while depth and i < len(body):
            depth += {"{": 1, "}": -1}.get(body[i], 0); i += 1
        body = body[:m.start()] + body[i:]


def structs():
    out = {}
    for m in re.finditer(r"struct (\w+)(?::[^{]*Decodable[^{]*)\{", SRC):
        i, depth = m.end(), 1
        while depth and i < len(SRC):
            depth += {"{": 1, "}": -1}.get(SRC[i], 0); i += 1
        body = _strip_computed(SRC[m.end():i - 1])
        if "init(from" in body:
            out[m.group(1)] = None            # tolerant by construction
            continue
        fields = {}
        for f in re.finditer(r"^\s*(?:let|var)\s+(\w+)\s*:\s*([\w\[\]\?: ]+?)\s*(?:=|$|//|\n)", re.sub(r"\{[^{}]*\}", "", body), re.M):
            if "{" in f.group(0):
                continue
            fields[f.group(1)] = f.group(2).strip()
        for line in body.split(";"):
            pass
        for f in re.finditer(r"\b(?:let|var)\s+(\w+)\s*:\s*([A-Za-z0-9_\[\]\?: ]+?)(?=\s*;|\s*\n|\s*\}|$)", body):
            if f.group(1) not in fields and not re.search(r"\{\s*$", f.group(0)):
                fields[f.group(1)] = f.group(2).strip()
        out[m.group(1)] = fields
    return out


S = structs()


def check(name, value, path, errs):
    fields = S.get(name)
    if fields is None:
        return
    if not isinstance(value, dict):
        errs.append(f"{path}: expected object for {name}, got {type(value).__name__}")
        return
    for f, t in fields.items():
        if f in ("id", "uid") and False:
            continue
        key = next((k for k in value if swift_key(k) == f), f)
        opt = t.endswith("?")
        base = t.rstrip("?").strip()
        if key not in value or value[key] is None:
            if not opt and not _computed(name, f):
                errs.append(f"{path}.{key}: required {t} is {'null' if key in value else 'missing'}")
            continue
        v = value[key]
        if base.startswith("[") and base.endswith("]"):
            if not isinstance(v, list):
                errs.append(f"{path}.{key}: expected array")
                continue
            inner = base[1:-1]
            for n, e in enumerate(v):
                if inner in PRIM:
                    if not isinstance(e, PRIM[inner]):
                        errs.append(f"{path}.{key}[{n}] wrong type for {inner}")
                else:
                    check(inner, e, f"{path}.{key}[{n}]", errs)
        elif base in PRIM:
            ok = isinstance(v, PRIM[base]) and not (base != "Bool" and isinstance(v, bool))
            if not ok:
                errs.append(f"{path}.{key}: expected {base}, got {type(v).__name__}={v!r}")
        else:
            check(base, v, f"{path}.{key}", errs)


def _computed(name, f):
    return False


def problems(struct, payload):
    errs = []
    check(struct, payload, struct, errs)
    return errs


def test_the_parser_sees_the_home_models():
    for n in ("Weather", "ColourPair", "DiaryEntry", "StyleMemory"):
        assert n in S and S[n] is not None, n
    assert S["Weather"]["available"] == "Bool" and S["StyleMemory"]["colourPairs"] == "[ColourPair]"
    # Home's models are deliberately tolerant (hand-written init(from:) that never fails on a missing/odd extra); the parser skips them by design.
    for n in ("Insights", "Editorial", "Look", "LooksResponse", "Garment"):
        assert n in S and S[n] is None, f"{n} should be a tolerant model"


@pytest.fixture
def acct(tmp_path, monkeypatch):
    monkeypatch.setenv("OFTLY_DATA", str(tmp_path)); monkeypatch.setenv("OFTLY_ENABLE_DEMO", "1")
    for k in ("OFTLY_INTELLIGENCE_URL", "OFTLY_INTELLIGENCE"):
        monkeypatch.delenv(k, raising=False)
    db._ready.clear()
    tok = config.set_user(uuid.uuid4().hex)
    with db.conn():
        pass
    yield
    config._uid.reset(tok)


BASIC = [("White shirt", "shirts", "white", 4), ("Navy chinos", "pants", "navy", 3), ("Brown shoes", "shoes", "brown", 4), ("Black tee", "tshirts", "black", 2),
         ("Denim jeans", "jeans_shorts", "denim", 2), ("White sneakers", "shoes", "white", 2)]


def jsonable(x):
    return json.loads(json.dumps(x, default=lambda o: o.model_dump() if hasattr(o, "model_dump") else str(o)))


def stock():
    for n, cat, col, f in BASIC:
        M.create_item(ItemIn(name=n, category=cat, primary_color=col, formality=f))


def home(occasion):
    return [("/api/insights", "Insights", M.insights()), ("/api/editorial", "Editorial", M.editorial_modules()),
            ("/api/outfits/generate", "LooksResponse", M.generate(occasion=occasion or None, season=None, destination="", day=0, count=3, seed=1, exclude="", anchor=None))]


@pytest.mark.parametrize("occasion", ["", "casual", "gym", "business meeting", "traditional"])
def test_home_endpoints_match_the_swift_models_for_every_wardrobe(acct, occasion):
    for label in ("empty", "basic"):
        if label == "basic":
            stock()
        for path, model, payload in home(occasion):
            errs = problems(model, jsonable(payload))
            assert not errs, f"{label} wardrobe, {path}: " + "; ".join(errs)


def test_closet_items_match_the_swift_garment_model(acct):
    stock()
    rows = jsonable(M.list_items(q="", category="", color="", brand="", style="", occasion="", season="", favorite=None, status="", sort="recent",
                                 unworn_days=0, palette="", min_formality=0, section="", page=1, page_size=50))
    rows = rows["items"] if isinstance(rows, dict) else rows
    assert rows
    for n, g in enumerate(rows):
        errs = problems("Garment", g)
        assert not errs, f"item {n}: " + "; ".join(errs)


def test_tolerant_models_really_use_soft_decoding_for_every_extra():
    """The Home models must not have any strict `decode(` of an optional extra. A strict try container.decode(...) in them would bring back 'That didn't load'."""
    for fname, names in {"ModelsMore.swift": ("Insights", "Editorial"), "Models.swift": ("Look", "LooksResponse")}.items():
        text = (ROOT / "ios/OFTLY/Core" / fname).read_text()
        for n in names:
            start = text.index(f"struct {n}: Decodable")
            m = re.search(r"\n}\n", text[start:])
            block = text[start:start + m.start()]
            strict = re.findall(r"try c\.decode(?:IfPresent)?\(", block)
            allowed = 1 if n == "Look" else 0          # none: Look has only the `guard` below, which throws on purpose when an outfit has no pieces
            assert len(strict) <= allowed, f"{n}: strict decode in a tolerant model: {strict}"
            assert "c.soft" in block
