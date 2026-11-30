#!/usr/bin/env bash
# Real-browser checks that need neither FastAPI nor npm: they drive headless Chromium (Playwright for Python) against the real
# frontend/ folder with a stateful stand-in API (tests/frontend/mock_backend.py: real SQLite, engine and Style Me service).
# These do NOT replace tests/frontend/e2e.mjs, which exercises the real server.
set -e
cd "$(dirname "$0")/.."
: "${PLAYWRIGHT_BROWSERS_PATH:=/opt/pw-browsers}"; export PLAYWRIGHT_BROWSERS_PATH   # veya_ui.py needs PYTHONPATH to include a veya-intelligence checkout, else it prints SKIP
for t in style_me_ui_mock style_me_actions import_ui insights_ui veya_ui pages_check pwa_check v2_ui responsive_audit a11y_audit motion_photos_ui opening_ui cats_ui fallback_ui styleme_ui brief4_ui outfit_extract_ui outfit_log_ui colour_pairs_ui diary_ui age_retry_ui; do echo "== $t"; python3 tests/frontend/$t.py; done
