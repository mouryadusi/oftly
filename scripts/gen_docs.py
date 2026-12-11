#!/usr/bin/env python3
"""Generates the reference docs that must always match the code: docs/API_DOCUMENTATION.md, docs/DATABASE_SCHEMA.md, docs/ENVIRONMENT_VARIABLES.md.
    python scripts/gen_docs.py          write the files
    python scripts/gen_docs.py --check  exit 1 if any file is out of date (used by tests/test_docs_in_sync.py)
Routes are read from the decorators in backend/app/*.py, the schema from the real migrations run on a fresh database, and environment variables
from every config.env()/flag() call. A variable or route without an entry in the tables below makes this script fail, so docs cannot silently rot."""
import ast
import os
import re
import sqlite3
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "backend" / "app"
PUBLIC = {"/api/health", "/api/ready", "/api/config", "/api/engine", "/api/auth/config", "/api/auth/register", "/api/auth/login", "/api/auth/forgot", "/api/auth/reset"}

ENV = {
    "DATA": ("data folder", "Folder holding accounts.db and one private folder per account. Docker image sets /data."),
    "COOKIE_SECURE": ("0", "1 forces the Secure flag on cookies. Set to 1 whenever the site is served over HTTPS."),
    "ALLOWED_HOSTS": ("localhost only", "Comma-separated host names the server answers to. Anything else gets 400."),
    "PUBLIC_URL": ("unset", "Public https URL of the site; used in password-reset emails."),
    "TRUSTED_PROXIES": ("none", "Comma-separated IPs/networks of reverse proxies whose X-Forwarded-For is believed. Without it the peer address is used and the header is ignored."),
    "AUDIT_SALT": ("random, stored in data/.audit_salt", "Secret for the keyed hash that stands in for IP addresses in the audit log."),
    "AUDIT_RETENTION_DAYS": ("90", "Audit-log rows older than this are deleted."),
    "STORAGE_PERSISTENT": ("unset", "1 confirms that the data folder is on durable storage even though it is not itself a mount point (for example a sub-folder of a persistent disk). Silences the hosted-platform warning."),
    "REQUIRE_PERSISTENT_STORAGE": ("unset", "1 makes /api/ready return 503 unless the data folder is a mount point or OFTLY_STORAGE_PERSISTENT=1, so a deploy without a persistent disk never goes live."),
    "ALERT_WEBHOOK": ("unset", "https URL that receives a small JSON body for security alerts (account lockout, invite guessing). Never includes email or IP."),
    "LOG_LEVEL": ("INFO", "Python log level for the JSON application log."),
    "DEBUG": ("0", "1 enables API docs and debug behaviour. Never set in production."),
    "ENABLE_DEMO": ("0", "1 enables the sample-wardrobe demo."),
    "INVITE_CODES": ("unset", "Comma-separated codes required to register (private beta). Empty means open registration."),
    "MAIL": ("unset", "Set to smtp to send password-reset emails. Without it, reset links are issued by the admin command only."),
    "SMTP_HOST": ("unset", "SMTP server host."), "SMTP_PORT": ("587", "SMTP server port."), "SMTP_USER": ("unset", "SMTP user name."),
    "SMTP_PASS": ("unset", "SMTP password. Keep it in the environment or a secret store, never in the repository."), "SMTP_FROM": ("unset", "From address of reset emails."),
    "SUPPORT_CONTACT": ("unset", "Email address or https URL shown on the Help page. The app invents none."),
    "MAX_PHOTOS": ("per-account photo cap", "Maximum stored photos per account."),
    "MAX_OUTFIT_LOGS": ("5000", "Maximum photo outfit logs per account."),
    "GOOGLE_CLIENT_ID": ("(unset)", "Public OAuth web client id. Turns on the Google button on the web login pages (docs/WEB_SIGN_IN.md). Not a secret."),
    "APPLE_WEB_CLIENT_ID": ("(unset)", "Apple Services ID for the web Apple button; also added to the accepted token audiences (docs/WEB_SIGN_IN.md)."),
    "INFERENCE_CONCURRENCY": ("1", "How many photos the recognition model may process at once (each needs memory). Extra requests wait, then get a 'busy' answer."),
    "INFERENCE_TIMEOUT": ("60", "Seconds before a recognition run is abandoned and the person is told it took too long."),
    "INFERENCE_QUEUE_WAIT": ("20", "Seconds a request waits for a free recognition slot before it is told the server is busy."),
    "APPLE_WEB_REDIRECT": ("(unset)", "The https return URL registered for the Apple Services ID. A non-https value is never offered to the browser."),
    "INTELLIGENCE": ("off", "Enables the optional VEYA intelligence provider (see docs/VEYA_INTEGRATION.md)."),
    "INTELLIGENCE_URL": ("unset", "Base URL of the VEYA provider."),
    "RECOGNISER_MODEL": ("unset", "Path to an ONNX garment-classification model you supply and are licensed to use."),
    "RECOGNISER_LABELS": ("unset", "JSON labels for the classification model."),
    "DETECTOR": ("unset", "Self-hosted garment detector+segmenter binding. Only `grounding_dino_sam2` exists; it is UNVERIFIED and needs torch plus local weights (docs/AI_LICENCES_AND_EVALUATION.md)."),
    "DETECTOR_LABELS": ("unset", "JSON mapping detector text prompts to OFTLY categories, with thresholds."),
    "DETECTOR_THREADS": ("2", "CPU threads for the detector/segmenter."),
    "GDINO_DIR": ("unset", "Local transformers-format Grounding DINO directory (never downloaded at request time)."),
    "SAM2_CHECKPOINT": ("unset", "Local SAM 2 checkpoint file."),
    "SAM2_CONFIG": ("unset", "SAM 2 config name matching the checkpoint."),
    "RECOGNITION_EVAL_REPORT": ("unset", "Report written by scripts/eval_detection.py. Without a passing report the server makes no accuracy claims."),
    "EVAL_MIN_IMAGES": ("100", "Minimum evaluation images before accuracy claims are allowed."),
    "EVAL_MIN_GARMENTS": ("300", "Minimum labelled garments."),
    "EVAL_MIN_PER_CATEGORY": ("20", "Minimum labelled garments for each reported category."),
    "EVAL_MIN_MACRO_F1": ("0.80", "Minimum macro F1 over categories."),
    "EVAL_MAX_ECE": ("0.15", "Maximum expected calibration error."),
    "ALLOW_THIRD_PARTY_AI_DEV": ("unset", "DEVELOPMENT ONLY: 1 lets scripts/gemini_dev_probe.py send your own non-personal test photos to Gemini. Never set on a server."),
    "BATCH_WORKERS": ("2", "How many batch-recognition jobs are analysed at the same time (each job processes its photos one after another)."),
    "CLASSIFIER_WEIGHTS": ("", "Optional local FashionCLIP-style weights file for the crop category check (never downloaded; binding unverified until run with torch/open_clip)."),
    "CLASSIFIER_LABELS": ("", "Comma-separated category ids the classifier scores, e.g. shirts,tshirts,jeans_shorts."),
    "GEMINI_MODEL": ("unset", "Gemini model name for the development probe (no default)."),
    "APPLE_SIGNIN": ("unset", "1 turns on Sign in with Apple (native iOS flow). Off by default so the app never shows a button that cannot work. Needs the Apple Developer steps in docs/APPLE_SIGN_IN.md."),
    "APPLE_AUDIENCE": ("com.mouryadusi.oftly", "The app's bundle identifier; the Apple identity token must be issued for it. Not a secret."),
    "SEGMENTER_MODEL": ("unset", "Path to an ONNX clothing-segmentation model you supply and are licensed to use. Required for outfit extraction and photo logging."),
    "SEGMENTER_LABELS": ("unset", "JSON file describing the segmentation model (labels, groups, input size, normalisation)."),
}
DEPLOY_ONLY = {"DOMAIN": ("localhost", "Used by the Caddyfile for the HTTPS domain."), "PORT": ("8000", "Port used by scripts/start.sh."),
               "BACKUP_PASSPHRASE_FILE": ("unset", "Used by scripts/backup.sh and restore_encrypted.sh: file with the backup passphrase (chmod 600).")}


def routes():
    out = []
    for f in sorted(APP.glob("*.py")):
        src = f.read_text(); tree = ast.parse(src)
        prefix = ""
        for n in ast.walk(tree):
            if isinstance(n, ast.Assign) and isinstance(n.value, ast.Call) and getattr(n.value.func, "id", "") == "APIRouter":
                for k in n.value.keywords:
                    if k.arg == "prefix": prefix = k.value.value
        for n in tree.body:
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
                for d in n.decorator_list:
                    if isinstance(d, ast.Call) and isinstance(d.func, ast.Attribute) and d.func.attr in ("get", "post", "put", "patch", "delete") and d.args and isinstance(d.args[0], ast.Constant):
                        path = (prefix if d.func.value.id == "router" else "") + d.args[0].value
                        status = next((k.value.value for k in d.keywords if k.arg == "status_code"), 200)
                        doc = (ast.get_docstring(n) or "").strip().splitlines()[0] if ast.get_docstring(n) else ""
                        params = [a.arg for a in n.args.args if a.arg not in ("request", "response", "self")]
                        out.append((path, d.func.attr.upper(), n.name, status, doc, params))
    return sorted(out, key=lambda r: (r[0], r[1]))


def api_md():
    rows = routes(); lines = ["# API documentation", "", "Generated by `scripts/gen_docs.py` from the route decorators in `backend/app`; do not edit by hand. "
        "Request and response bodies are validated by the Pydantic models in `backend/app/models.py` and `auth.py`. In production the interactive docs are disabled.", "",
        "Conventions: JSON over HTTPS; errors are `{\"detail\": ...}` with 4xx/5xx; every route except the public ones below requires a signed-in session "
        "(cookie `oftly_session` plus the `X-CSRF-Token` header on writes, or a Bearer token) and only ever sees that account's data. "
        "`POST /api/items` and `POST /api/outfits` accept an optional `Idempotency-Key` header (8-80 characters) so a retried request cannot create a second record. "
        "Rate limits return 429 with `Retry-After`.", "", "Public routes (no session): " + ", ".join(f"`{p}`" for p in sorted(PUBLIC)), "",
        "| Method | Path | Auth | Success | Handler | Parameters | Summary |", "|---|---|---|---|---|---|---|"]
    for path, m, fn, st, doc, params in rows:
        lines.append(f"| {m} | `{path}` | {'public' if path in PUBLIC else 'session'} | {st} | `{fn}` | {', '.join(params) or '-'} | {doc.replace('|', '/')} |")
    return "\n".join(lines) + "\n"


def schema_md():
    sys.path.insert(0, str(ROOT / "backend"))
    tmp = tempfile.mkdtemp(); os.environ["OFTLY_DATA"] = tmp
    from app import config, db
    schema = next(n.value.value for n in ast.parse((APP / "auth.py").read_text()).body if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "SCHEMA")
    mem = sqlite3.connect(":memory:"); mem.executescript(schema)             # read from the source so this script needs neither FastAPI nor argon2
    acct = [r[0] for r in mem.execute("SELECT sql FROM sqlite_master WHERE sql IS NOT NULL AND name NOT LIKE 'sqlite_%' ORDER BY type DESC, name")]
    tok = config.set_user("0" * 32)
    db.init_db()
    with db.conn() as c:
        per = [r[0] for r in c.execute("SELECT sql FROM sqlite_master WHERE sql IS NOT NULL AND name NOT LIKE 'sqlite_%' ORDER BY type DESC, name")]
        ver = c.execute("PRAGMA user_version").fetchone()[0]
    config._uid.reset(tok)
    fmt = lambda xs: "\n\n".join(x.strip() + ";" for x in xs)
    return ("# Database schema\n\nGenerated by `scripts/gen_docs.py` by running the real migrations on empty databases; do not edit by hand.\n\n"
            "OFTLY uses SQLite, one **accounts database** (`accounts.db`: users, sessions, reset tokens, audit log) and one **private database per account** "
            f"(schema version {ver}), so one account's queries cannot reach another's rows. Foreign keys are enforced. Migrations are the ordered list `MIGRATIONS` in `backend/app/db.py`; "
            "each runs once in a transaction and is recorded by `PRAGMA user_version`; never edit an old migration, add a new one.\n\n"
            f"## Accounts database\n\n```sql\n{fmt(acct)}\n```\n\n## Per-account database\n\n```sql\n{fmt(per)}\n```\n")


def env_md():
    found = set()
    for f in APP.rglob("*.py"):
        t = f.read_text()
        found |= set(re.findall(r"(?:env|flag)\(\s*\"([A-Z_0-9]+)\"", t)) | set(re.findall(r"[\"']OFTLY_([A-Z_0-9]+)[\"']", t))
    missing = found - set(ENV)
    if missing:
        sys.exit(f"gen_docs: undocumented environment variables: {sorted(missing)}. Add them to ENV in scripts/gen_docs.py")
    unused = set(ENV) - found
    if unused:
        sys.exit(f"gen_docs: documented but unused variables: {sorted(unused)}")
    lines = ["# Environment variables", "", "Generated by `scripts/gen_docs.py`; do not edit by hand. Every variable is prefixed `OFTLY_`. Copy `.env.example` to `.env`; never commit real values.", "",
             "| Variable | Default | Meaning |", "|---|---|---|"]
    for k in sorted(ENV): lines.append(f"| `OFTLY_{k}` | {ENV[k][0]} | {ENV[k][1]} |")
    lines += ["", "Used only by deployment scripts:", "", "| Variable | Default | Meaning |", "|---|---|---|"]
    for k in sorted(DEPLOY_ONLY): lines.append(f"| `OFTLY_{k}` | {DEPLOY_ONLY[k][0]} | {DEPLOY_ONLY[k][1]} |")
    return "\n".join(lines) + "\n"


def main():
    docs = {"API_DOCUMENTATION.md": api_md(), "DATABASE_SCHEMA.md": schema_md(), "ENVIRONMENT_VARIABLES.md": env_md()}
    bad = []
    for name, text in docs.items():
        p = ROOT / "docs" / name
        if "--check" in sys.argv:
            if not p.exists() or p.read_text() != text: bad.append(name)
        else:
            p.write_text(text)
    if bad:
        print("out of date:", ", ".join(bad)); return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
