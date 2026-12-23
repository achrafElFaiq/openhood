"""Checks each expected.json against FastAPI itself: imports the project, network blocked, and compares the route table.

python check_labels.py [FOLDER ...]        default: projects 01 to 50, whose labels have this form. Needs fastapi in the interpreter used.
"""

from __future__ import annotations

import ast
import json
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent / "projects"
FIELDS = {"title", "category", "covers", "outcome", "apps", "env", "not_installed", "routes", "external", "local_lookalikes",
          "startup", "middleware"}
SERVICES = {"llm", "database", "cache", "http", "queue", "storage", "email", "other"}


def functions(root: Path) -> set[str]:
    """Every function written in the project, as path.py:Outer.name."""
    out = set()

    def walk(node, rel, prefix):
        for c in ast.iter_child_nodes(node):
            if isinstance(c, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                name = prefix + c.name
                if not isinstance(c, ast.ClassDef):
                    out.add(f"{rel}:{name}")
                walk(c, rel, name + ".")
            else:
                walk(c, rel, prefix)

    for f in sorted(root.rglob("*.py")):
        walk(ast.parse(f.read_text(encoding="utf-8")), f.relative_to(root).as_posix(), "")
    return out


def served(root: str, specs: list[str], missing: list[str]) -> list:
    """Runs in its own process: [app, method, path, handler, dependencies] for every route of the apps."""
    import functools
    import importlib
    import importlib.abc
    import importlib.machinery
    import inspect
    import socket
    from unittest.mock import MagicMock

    def blocked(*a, **k):
        raise OSError("network blocked: importing the project must not connect")

    socket.socket.connect = socket.socket.connect_ex = blocked
    socket.getaddrinfo = socket.create_connection = blocked

    class StandIn(importlib.abc.MetaPathFinder, importlib.abc.Loader):
        def find_spec(self, name, path=None, target=None):
            return importlib.machinery.ModuleSpec(name, self, is_package=True) if name.split(".")[0] in missing else None

        def create_module(self, spec):
            m = MagicMock(name=spec.name)
            m.__spec__, m.__path__, m.__name__ = spec, [], spec.name
            return m

        def exec_module(self, module):
            pass

    sys.meta_path.append(StandIn())
    sys.path.insert(0, root)

    def where(fn) -> str | None:
        while isinstance(fn, functools.partial):
            fn = fn.func
        fn = inspect.unwrap(fn)
        if inspect.isclass(fn):
            fn = fn.__dict__.get("__init__")
        elif not (inspect.isfunction(fn) or inspect.ismethod(fn)):
            fn = getattr(type(fn), "__call__", None)
        code = getattr(getattr(fn, "__func__", fn), "__code__", None)
        if code is None or code.co_filename.startswith("<") or not os.path.realpath(code.co_filename).startswith(os.path.realpath(root) + os.sep):
            return None
        return f"{Path(os.path.realpath(code.co_filename)).relative_to(os.path.realpath(root)).as_posix()}:{code.co_qualname.replace('<locals>.', '')}"

    def deps(d) -> set[str]:
        out = set()
        for x in d.dependencies:
            out |= {where(x.call)} | deps(x)
        return out - {None}

    from fastapi.routing import APIRoute, APIWebSocketRoute
    from starlette.routing import Host, Mount, Route, WebSocketRoute

    rows = []

    def walk(routes, prefix):
        for r in routes:
            if hasattr(r, "effective_candidates"):                       # recent FastAPI keeps an included router as one entry
                walk(r.effective_candidates(), prefix)
                continue
            original = getattr(r, "original_route", r)
            r = getattr(r, "starlette_route", None) or r
            if isinstance(original, (Mount, Host)):
                walk(getattr(r, "routes", None) or [], prefix + getattr(r, "path", ""))
            elif isinstance(original, APIRoute):
                rows.extend([m, prefix + r.path, where(r.endpoint), sorted(deps(r.dependant))] for m in sorted(r.methods))
            elif isinstance(original, APIWebSocketRoute):
                rows.append(["WEBSOCKET", prefix + r.path, where(r.endpoint), sorted(deps(r.dependant))])
            elif isinstance(original, (Route, WebSocketRoute)) and where(r.endpoint):      # app.add_route, without FastAPI's own pages
                methods = sorted(set(r.methods or []) - {"HEAD"}) if isinstance(original, Route) else ["WEBSOCKET"]
                rows.extend([m, prefix + r.path, where(r.endpoint), []] for m in methods)

    for spec in specs:
        mod, _, attr = spec.partition(":")
        obj = importlib.import_module(mod)
        for part in attr.removesuffix("()").split("."):
            obj = getattr(obj, part)
        if attr.endswith("()"):
            obj = obj()
        while not hasattr(obj, "routes") and hasattr(obj, "app"):        # an app wrapped in an ASGI middleware
            obj = obj.app
        start = len(rows)
        walk(obj.routes, "")
        rows[start:] = [[spec, *row] for row in rows[start:]]
    return rows


def check(folder: Path) -> list[str]:
    try:
        e = json.loads((folder / "expected.json").read_text())
    except (OSError, ValueError) as x:
        return [f"expected.json: {x}"]
    bad = [f"missing field {k}" for k in sorted(FIELDS - e.keys())] + [f"unknown field {k}" for k in sorted(e.keys() - FIELDS)]
    if bad:
        return bad
    known = functions(folder)
    named = [("startup", f) for f in e["startup"]] + [("middleware", f) for f in e["middleware"]]
    for k in ("external", "local_lookalikes"):
        named += [(k, x["function"]) for x in e[k]]
    for r in e["routes"]:
        named += [(f"{r['method']} {r['path']}", f) for f in [r["handler"], *r["dependencies"], *r["runs"]] if f]
        both = ({r["handler"]} | set(r["dependencies"])) & set(r["runs"])
        bad += [f"{r['method']} {r['path']}: {f} is in runs and also handler or dependency" for f in sorted(both)]
    bad += [f"{at}: no function {f}" for at, f in named if f not in known]
    bad += [f"external: unknown service {x['service']}" for x in e["external"] if x["service"] not in SERVICES]
    if e["outcome"] not in ("ok", "no_app", "no_routes"):
        bad.append(f"unknown outcome {e['outcome']}")
    if (e["outcome"] == "ok") != bool(e["routes"]) or (e["outcome"] == "no_app") != (not e["apps"]):
        bad.append("outcome does not agree with routes / apps")
    if not e["apps"]:
        return bad
    env = {"PATH": os.environ.get("PATH", ""), "HOME": os.environ.get("HOME", ""), "PYTHONDONTWRITEBYTECODE": "1", **e["env"]}
    p = subprocess.run([sys.executable, __file__, "--served", str(folder), json.dumps(e["apps"]), json.dumps(e["not_installed"])],
                       cwd=folder, env=env, capture_output=True, text=True, timeout=120)
    if p.returncode:
        return bad + ["import failed: " + (p.stderr.strip().splitlines() or ["?"])[-1]]
    rows = json.loads(p.stdout.strip().splitlines()[-1])
    owners: dict[tuple, set] = {}
    for app, m, path, _, _ in rows:
        owners.setdefault((m, path), set()).add(app)

    def key(m: str, path: str, app: str | None) -> tuple[str, str, str]:      # the app counts only when several serve the same path
        return m, path, f" ({app})" if len(owners.get((m, path), ())) > 1 else ""

    real = {key(m, path, app): (h, d) for app, m, path, h, d in rows}
    said = {}
    for r in e["routes"]:
        app, serving = r.get("app"), owners.get((r["method"], r["path"]), set())
        if len(serving) > 1 and not app:
            bad.append(f"{r['method']} {r['path']}: served by several apps, the route needs \"app\"")
        elif app and app not in serving:
            bad.append(f"{r['method']} {r['path']}: not served by app {app}")
        else:
            said[key(r["method"], r["path"], app)] = (r["handler"], sorted(r["dependencies"]))
    bad += [f"{m} {p_}{a}: served by FastAPI, not in expected.json" for m, p_, a in sorted(real.keys() - said.keys())]
    bad += [f"{m} {p_}{a}: in expected.json, not served by FastAPI" for m, p_, a in sorted(said.keys() - real.keys())]
    for k in sorted(real.keys() & said.keys()):
        for what, a, b in zip(("handler", "dependencies"), real[k], said[k]):
            if a != b:
                bad.append(f"{k[0]} {k[1]}{k[2]}: {what} is {a}, expected.json says {b}")
    return bad


def main() -> None:
    if sys.argv[1:2] == ["--served"]:
        print(json.dumps(served(sys.argv[2], json.loads(sys.argv[3]), json.loads(sys.argv[4]))))
        return
    names = sys.argv[1:] or sorted(p.parent.name for p in HERE.glob("*/expected.json") if "outcome" in json.loads(p.read_text(encoding="utf-8")))
    failed = 0
    for n in names:
        bad = check(HERE / n)
        failed += bool(bad)
        print(("FAIL " if bad else "ok   ") + n + "".join(f"\n       {b}" for b in bad))
    print(f"{len(names) - failed} of {len(names)} projects agree with FastAPI")
    sys.exit(bool(failed))


if __name__ == "__main__":
    main()
