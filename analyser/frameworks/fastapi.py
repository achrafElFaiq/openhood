"""FastAPI routes, read from the code: routers and apps, route decorators, include_router prefixes, dependencies.

Only what is written: `x = APIRouter(prefix=...)` / `FastAPI(...)`, `@x.get("/path", ...)`, `app.include_router(r, prefix=...)`,
`app.add_api_route("/path", handler, methods=[...])`, `Depends(...)` in parameters and `dependencies=[...]`.
A router or path that is not a literal is shown as written and marked unresolved.
"""

from __future__ import annotations

import ast
import tokenize
from pathlib import Path

_CLASSES = {"fastapi.APIRouter": "router", "fastapi.routing.APIRouter": "router", "fastapi.FastAPI": "app",
            "fastapi.applications.FastAPI": "app"}
_METHODS = {"get", "post", "put", "delete", "patch", "options", "head", "trace", "api_route", "websocket"}


def _lit(node: ast.AST | None):
    return node.value if isinstance(node, ast.Constant) and isinstance(node.value, str) else None


def _kw(call: ast.Call, name: str) -> ast.AST | None:
    return next((k.value for k in call.keywords if k.arg == name), None)


def _deps(node: ast.AST | None) -> list[str]:
    """Depends(x) / Security(x) calls inside an expression, as written."""
    out = []
    for c in ast.walk(node) if node is not None else []:
        if isinstance(c, ast.Call) and isinstance(c.func, (ast.Name, ast.Attribute)):
            f = c.func.id if isinstance(c.func, ast.Name) else c.func.attr
            if f in ("Depends", "Security"):
                out.append(ast.unparse(c.args[0]) if c.args else f"{f}()")
    return out


def routes(root: str | Path, model: dict) -> dict:
    root = Path(root)
    S = model["scopes"]
    mods = {f["module"]: f["file"] for f in model["files"]}

    def resolve(module: str, expr: ast.AST, depth: int = 0) -> str | None:
        """What a module-level name or `module.attr` refers to: 'library:<full>' or '<module>:<name>'."""
        if depth > 6 or module not in S:
            return None
        if isinstance(expr, ast.Attribute) and isinstance(expr.value, ast.Name):
            base = resolve(module, expr.value, depth + 1)
            if base and not base.startswith("library:") and ":" not in base:          # a project module
                return resolve(base, ast.Name(id=expr.attr), depth + 1) or f"{base}:{expr.attr}"
            return f"{base}.{expr.attr}" if base and base.startswith("library:") else None
        if not isinstance(expr, ast.Name):
            return None
        b = next((x for x in S[module]["bindings"] if x["name"] == expr.id), None)
        if b is None:
            return None
        if "imports" not in b:
            return f"{module}:{expr.id}"
        t = b.get("target") or ""
        if t.startswith("library:"):
            return t
        if ":" in t:
            m, n = t.split(":", 1)
            return resolve(m, ast.Name(id=n), depth + 1) or t
        return t if t in mods else None                                              # a project module

    trees: dict[str, ast.Module] = {}
    for mod, file in mods.items():
        try:
            with tokenize.open(root / file) as fh:
                trees[mod] = ast.parse(fh.read())
        except (SyntaxError, OSError, UnicodeDecodeError):
            pass

    # 1. routers and apps: module-level `x = APIRouter(...)` / `FastAPI(...)`
    owners: dict[str, dict] = {}
    for mod, tree in trees.items():
        for st in tree.body:
            if isinstance(st, (ast.Assign, ast.AnnAssign)) and isinstance(st.value, ast.Call):
                targets = st.targets if isinstance(st, ast.Assign) else [st.target]
                kind = _CLASSES.get((resolve(mod, st.value.func) or "").removeprefix("library:"))
                for t in targets:
                    if kind and isinstance(t, ast.Name):
                        owners[f"{mod}:{t.id}"] = {"id": f"{mod}:{t.id}", "kind": kind, "name": t.id, "file": mods[mod],
                                                   "line": st.lineno, "prefix": _lit(_kw(st.value, "prefix")) or "",
                                                   "dependencies": _deps(_kw(st.value, "dependencies")), "included_in": []}

    # 2. include_router calls, anywhere in the file (often inside a create_app function)
    for mod, tree in trees.items():
        for c in ast.walk(tree):
            if (isinstance(c, ast.Call) and isinstance(c.func, ast.Attribute) and c.func.attr == "include_router" and c.args):
                parent, child = resolve(mod, c.func.value), resolve(mod, c.args[0])
                if parent in owners and child in owners:
                    owners[child]["included_in"].append({"parent": parent, "prefix": _lit(_kw(c, "prefix")) or "",
                                                         "dependencies": _deps(_kw(c, "dependencies")),
                                                         "file": mods[mod], "line": c.lineno})

    def mounts(owner: str, seen=()) -> list[tuple[str, list[str], str | None]]:
        """Every (path prefix, dependencies, app) under which a router is served."""
        o = owners[owner]
        if o["kind"] == "app":
            return [(o["prefix"], o["dependencies"], owner)]
        out = []
        for inc in o["included_in"]:
            if inc["parent"] in seen:
                continue
            for pre, deps, app in mounts(inc["parent"], (*seen, owner)):
                out.append((pre + inc["prefix"] + o["prefix"], deps + inc["dependencies"] + o["dependencies"], app))
        return out or [(o["prefix"], o["dependencies"], None)]

    # 3. routes: decorators on functions, and add_api_route calls
    out = []

    def add(owner, method, path, fn_scope, call, file, line, fn_node=None):
        for pre, deps, app in mounts(owner):
            params = fn_node.args if fn_node is not None else None
            fn_deps = [d for a in ((params.defaults + params.kw_defaults) if params else []) for d in _deps(a)]
            out.append({
                "method": method, "path": path, "full_path": pre + (path or ""), "router": owner, "app": app,
                "served": app is not None, "handler": fn_scope, "file": file, "line": line,
                "response_model": ast.unparse(_kw(call, "response_model")) if _kw(call, "response_model") is not None else None,
                "status_code": ast.unparse(_kw(call, "status_code")) if _kw(call, "status_code") is not None else None,
                "summary": _lit(_kw(call, "summary")),
                "dependencies": deps + _deps(_kw(call, "dependencies")) + fn_deps,
            })

    for mod, tree in trees.items():
        file = mods[mod]
        scope_at = {(s["line"], s["name"]): sid for sid, s in S.items() if s["file"] == file}
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                for d in node.decorator_list:
                    if isinstance(d, ast.Call) and isinstance(d.func, ast.Attribute) and d.func.attr in _METHODS:
                        owner = resolve(mod, d.func.value)
                        if owner not in owners:
                            continue
                        path = _lit(d.args[0]) if d.args else _lit(_kw(d, "path"))
                        if d.func.attr == "api_route":
                            m = _kw(d, "methods")
                            methods = [_lit(x) for x in getattr(m, "elts", [])] or ["GET"]
                        else:
                            methods = [d.func.attr.upper()]
                        for meth in methods:
                            add(owner, meth or "?", path, scope_at.get((node.lineno, node.name)), d, file, d.lineno, node)
            elif (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "add_api_route"
                  and len(node.args) >= 2):
                owner = resolve(mod, node.func.value)
                target = resolve(mod, node.args[1])
                if owner in owners:
                    m = _kw(node, "methods")
                    tmod, _, tname = (target or "").partition(":")
                    handler = next((sid for sid, s in S.items() if s["parent"] == tmod and s["name"] == tname), None)
                    for meth in [_lit(x) for x in getattr(m, "elts", [])] or ["GET"]:
                        add(owner, meth or "?", _lit(node.args[0]), handler, node, file, node.lineno)

    out.sort(key=lambda r: (r["full_path"] or "", r["method"]))
    return {"routers": list(owners.values()), "routes": out}
