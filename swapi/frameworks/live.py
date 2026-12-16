"""The routes the running app really serves. The code gives each route its documentation; the app decides which routes exist."""

from __future__ import annotations

import functools
import inspect
from pathlib import Path


def _walk(routes, prefix: str = ""):
    """(route, full path) of every route, inside mounted apps too."""
    import fastapi.routing
    expand = getattr(fastapi.routing, "iter_route_contexts", None)  # recent versions keep an included router as one entry
    for r in expand(routes) if expand else routes:
        path = prefix + (getattr(r, "path", "") or "")
        if getattr(r, "endpoint", None):
            yield r, path
        elif inner := getattr(r, "routes", None) or getattr(getattr(r, "original_route", None), "routes", None):
            yield from _walk(inner, path)


def _where(fn):
    """(absolute file, first line, name) of the function behind an endpoint or a dependency."""
    while isinstance(fn, functools.partial):
        fn = fn.func
    fn = inspect.unwrap(fn)
    if inspect.isclass(fn):
        fn = fn.__init__
    elif not hasattr(fn, "__code__"):
        fn = getattr(fn, "__func__", None) or getattr(type(fn), "__call__", None)
    code = getattr(getattr(fn, "__func__", fn), "__code__", None)
    return (code.co_filename, code.co_firstlineno, code.co_name) if code else None


def actual(app, root: Path, api: dict, model: dict) -> dict:
    """`api` with the served routes only, at the paths they are served at."""
    defs: dict = {}
    files = {str(root / f["file"]): f["file"] for f in model["files"]}
    for sid, s in model["scopes"].items():
        if s["kind"] in ("FunctionDef", "AsyncFunctionDef"):
            defs.setdefault((str(root / s["file"]), s["name"]), []).append((s["line"], sid))

    def scope_of(fn) -> str | None:
        at = _where(fn)
        if not at:
            return None
        return next((sid for line, sid in sorted(defs.get((at[0], at[2]), [])) if line >= at[1]), None)      # the first line includes decorators

    def depends(d) -> list[dict]:
        return [{"text": getattr(x.call, "__name__", type(x.call).__name__), "ids": [i] if (i := scope_of(x.call)) else [], "scheme": None, "library": "", "scopes": []}
                for x in getattr(d, "dependencies", []) if x.call]

    def merged(old: list[dict], new: list[dict]) -> list[dict]:     # the app's dependencies, with what the code says about them
        have = {i for x in old for i in x["ids"]}
        return old + [x for x in new if x["ids"] and not have & set(x["ids"])]

    sub = {k: list(v) for k, v in api.get("sub_dependencies", {}).items()}

    def nested(d) -> None:
        for x in getattr(d, "dependencies", []):
            if a := scope_of(x.call):
                for y in x.dependencies:
                    if (b := scope_of(y.call)) and b not in sub.setdefault(a, []):
                        sub[a].append(b)
            nested(x)

    read = [dict(r) for r in api["routes"]]
    out = []
    for r, path in _walk(app.routes):
        handler = scope_of(r.endpoint)
        at = _where(r.endpoint)
        if not handler and not (at and at[0] in files):
            continue                                                # /docs, /openapi.json, a library's own routes
        ws = not getattr(r, "methods", None)
        for method in ["WEBSOCKET"] if ws else sorted(r.methods - ({"HEAD"} if len(r.methods) > 1 else set())):
            same = [x for x in read if handler and x["handler"] == handler and x["method"] == method]
            found = next((x for x in same if x["full_path"] == path), None) or next((x for x in same if x["path"] and path.endswith(x["path"])), None) or (same[0] if len(same) == 1 else None)
            s = model["scopes"][handler] if handler else {"file": files[at[0]], "line": at[1]}      # a lambda has no function of its own
            deps = depends(getattr(r, "dependant", None))
            nested(getattr(r, "dependant", None))
            x = {**found, "depends_on": merged(found["depends_on"], deps)} if found else {
                "method": method, "path": path, "router": None, "app": None, "handler": handler, "file": s["file"], "line": s["line"],
                "dependencies": [d["text"] for d in deps], "depends_on": deps,
                "docs": {"tags": [str(t) for t in getattr(r, "tags", None) or []], "summary": getattr(r, "summary", None) or (r.name or "").replace("_", " ").title(), "description": getattr(r, "description", "") or "",
                         "operation_id": "", "deprecated": bool(getattr(r, "deprecated", False)), "in_schema": getattr(r, "include_in_schema", True), "parameters": [], "body": None, "security": [], "responses": [], "extra": None}}
            out.append({**x, "full_path": path, "served": True})
    out.sort(key=lambda r: (r["full_path"], r["method"]))
    return {**api, "routes": out, "sub_dependencies": sub}
