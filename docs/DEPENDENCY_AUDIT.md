# Dependency audit (2026-12-02)

**Status: BLOCKED. No scan was run and no versions were pinned.**

Blocker: the sandbox egress proxy denies PyPI (`403 Forbidden (agent proxy: no rule or network setting allows this host)` for pip; DNS fails when the proxy is bypassed). `pip-audit`, a real `httpx`, FastAPI and argon2-cffi therefore could not be installed, so the HTTP-level backend suites and the 23 importer tests could not be rerun with real dependencies. I did not try to route around the policy.

Declared Python dependencies (`requirements.txt`, lower bounds only): fastapi>=0.110, uvicorn>=0.27, python-multipart>=0.0.9, pillow>=10.1, httpx>=0.27, argon2-cffi>=23.1. Dev: see `requirements-dev.txt`. Pinning exact versions without being able to resolve and test them would be a guess, so it was not done.
The iOS app has no third-party packages (no SwiftPM/CocoaPods); the only bundled third-party asset is the Fraunces font (OFL, licence file included).

## Owner actions (exact commands)
```
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt -r requirements-dev.txt
python3 -m pytest -q                      # full suite incl. HTTP-level and importer tests; report any failure
pip install pip-audit && pip-audit -r requirements.txt
pip freeze > requirements.lock            # then install from the lock in production; commit it
```
Record the pip-audit output and any fix in `docs/SECURITY_AUDIT.md` (items 16 and 19) before launch.
