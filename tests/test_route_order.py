"""Regression: the root StaticFiles mount must be registered AFTER every API route. It was not (v2 routes were declared below it), so /api/editorial,
/api/stylist, /api/inspiration*, /api/collections*, /api/faceoff*, /api/style-memory and /api/items/{id}/styling all answered 404 "Not Found" in a real server,
which made Today show "That didn't load: Not Found". The handler-harness and mock tests could not see it because they bypass routing."""
import ast
from pathlib import Path

SRC = Path(__file__).parents[1] / "backend/app/main.py"


def test_root_mount_is_the_last_route():
    tree = ast.parse(SRC.read_text())
    mount = None; routes = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and isinstance(node.func.value, ast.Name) and node.func.value.id == "app":
            if node.func.attr == "mount" and node.args and getattr(node.args[0], "value", None) == "/":
                mount = node.lineno
            elif node.func.attr in ("get", "post", "put", "patch", "delete", "api_route", "head"):
                routes.append(node.lineno)
    assert mount, "root mount not found"
    late = [l for l in routes if l > mount]
    assert not late, f"routes declared after the root static mount are unreachable (lines {late})"


def test_starlette_demonstrates_why_it_matters(tmp_path):
    from starlette.applications import Starlette
    from starlette.responses import JSONResponse
    from starlette.routing import Mount, Route
    from starlette.staticfiles import StaticFiles
    from starlette.testclient import TestClient
    (tmp_path / "index.html").write_text("x")
    api = Route("/api/x", lambda r: JSONResponse({"ok": 1}))
    assert TestClient(Starlette(routes=[Mount("/", StaticFiles(directory=tmp_path, html=True)), api])).get("/api/x").status_code == 404
    assert TestClient(Starlette(routes=[api, Mount("/", StaticFiles(directory=tmp_path, html=True))])).get("/api/x").status_code == 200
