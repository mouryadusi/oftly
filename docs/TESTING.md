# Testing

Results and honest gaps for the last run are in `TEST_RESULTS.md`. Nothing here claims a test passes unless it was executed; the table says where each kind of check runs.

## Commands
```bash
./scripts/test_offline.sh            # no FastAPI/argon2/network needed (uses tests/handler_harness.py stubs)
./scripts/test_browser_offline.sh    # headless Chromium via Playwright for Python against a stand-in API
./scripts/test.sh                    # full suite incl. HTTP, auth, isolation; needs `pip install -r requirements-dev.txt`
python3 scripts/gen_docs.py --check  # fails if the generated docs no longer match the code
```
Browser suites need `PLAYWRIGHT_BROWSERS_PATH`. Run them one at a time if the machine is small.

## Coverage map
| Required kind | Where | Runs in the offline path? |
|---|---|---|
| Unit | `test_engine.py`, `test_style_me_engine.py`, `test_colour_pairs.py`, `test_outfit_extract.py` | yes |
| Integration (service + real SQLite) | `test_style_me_service.py`, `test_outfit_log.py`, `test_user_wardrobe.py`, `test_brief4.py` | yes |
| API contract | `test_api_contract.py`, `test_route_order.py` (static mount stays last) | yes |
| Handler-level API | `test_handlers_stub.py`, `test_security_30.py` (route functions called directly) | yes, but **no HTTP, middleware or CSRF** |
| Auth, sessions, CSRF over HTTP | `test_auth.py`, `test_api.py`, `test_v2_api.py`, `test_style_me_api.py` | **no: need the real server dependencies** |
| Headers, host and origin guard | `test_security_middleware.py` | yes (middleware logic, not a live server) |
| Cross-user isolation | `test_auth.py` (HTTP), `test_user_wardrobe.py` (account folders, offline) | partly |
| SQL injection | `test_security_30.py` (hostile search strings and sort parameters) | yes |
| Rate limiting and lockout | `test_auth.py` (over HTTP; **not run here**); `test_security_30.py` only checks that lockout raises an alert | mostly no |
| Idempotency | `test_security_30.py`, `test_outfit_log.py` | yes |
| Age gate | `test_security_30.py`, `tests/frontend/age_retry_ui.py` | yes |
| Privacy and leakage | `test_security_30.py` (log redaction, no IP in output, export has no password hash), `test_branding.py` | yes |
| File upload | `test_importer_extract.py`, `test_outfit_extract.py`, `test_integrity.py`; HTTP upload tests need the server | partly |
| Migrations | `test_security_30.py` (version-5 database reaches the latest, rerun is a no-op) | yes |
| Backup and encryption | `test_backup.py`, `test_backup_encryption.py` (real gpg) | yes |
| Frontend / responsive / accessibility | `tests/frontend/*.py` (responsive_audit, a11y_audit and feature suites) | yes, Chromium emulation |
| Performance | one coarse guard (400 items list under 2 s). **No load or soak testing exists.** | yes |
| iOS build | **none; no Xcode project exists** | no |

## What the accessibility suite is
`a11y_audit.py` is a custom check of names, labels, contrast and focus. It is not a WCAG conformance audit and was not run with VoiceOver or on a device.

## Adding tests
Offline tests put new files in the list inside `scripts/test_offline.sh`. Use `tests/handler_harness.py` for route functions; the stub `Response` keeps its constructor arguments (`.args[0]` is the body).
