"""Every API path the frontend calls must be a route the backend declares (static check; the real server cannot run in this sandbox).
A missing or shadowed route shows up in the app as 'That didn't load: Not Found'."""
import ast
import re
from pathlib import Path

ROOT = Path(__file__).parents[1]


def backend_routes():
    out = []
    for node in ast.walk(ast.parse((ROOT / "backend/app/main.py").read_text())):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and isinstance(node.func.value, ast.Name) and node.func.value.id == "app" \
                and node.func.attr in ("get", "post", "put", "patch", "delete") and node.args:
            out.append((node.func.attr.upper(), node.args[0].value))
    for module, prefix in (("auth.py", "/api/auth"), ("apple_signin.py", "/api/auth/apple"), ("google_signin.py", "/api/auth/google")):    # each file's APIRouter(prefix=...)
        for node in ast.walk(ast.parse((ROOT / "backend/app" / module).read_text())):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and isinstance(node.func.value, ast.Name) and node.func.value.id == "router" \
                    and node.func.attr in ("get", "post", "put", "patch", "delete") and node.args:
                out.append((node.func.attr.upper(), prefix + node.args[0].value))
    return out


def frontend_calls():
    calls = set()
    for f in ROOT.glob("frontend/*.js"):
        src = f.read_text()
        for m in re.finditer(r'api\(\s*([`"])(/[^`"]*)\1(?:\s*,\s*\{[^}]*?method:\s*"(\w+)")?', src):
            if not m.group(3) and "method:" in src[m.end():m.end() + 120].split("\n")[0]:
                continue                                       # method chosen at run time (e.g. PUT or DELETE from a checkbox): cannot be checked statically
            path = re.sub(r"\$\{[^}]*\}", "{}", m.group(2)).split("?")[0]
            calls.add(((m.group(3) or "GET").upper(), "/api" + path, f.name))
    return calls


def test_every_frontend_call_has_a_matching_backend_route():
    routes = backend_routes()
    pats = [(m, re.compile("^" + re.sub(r"\{[^}]+\}", "[^/]+", p) + "$")) for m, p in routes]
    missing = []
    for method, path, where in sorted(frontend_calls()):
        probe = path.replace("{}", "1")
        if not any(m == method and rx.match(probe) for m, rx in pats):
            missing.append((method, path, where))
    assert not missing, f"frontend calls with no backend route: {missing}"
    assert len(frontend_calls()) > 30                      # the extraction itself works
