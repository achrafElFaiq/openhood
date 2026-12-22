"""The routes the running app really serves. The code gives each route its documentation; the app decides which routes exist."""

from __future__ import annotations

import functools
import inspect
import os
import sys
from pathlib import Path

from ..recording.label import of_type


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


def routed(app, scope: dict):
    """(function, values in the path) of the route a request is for, found as the app's router finds it; (None, {}) when it has none."""
    import fastapi.routing
    from starlette.routing import Match, compile_path, get_route_path
    expand = getattr(fastapi.routing, "iter_route_contexts", None)

    def find(routes, scope):
        for r in routes:
            match, child = r.matches(dict(scope))
            if match != Match.FULL:
                continue
            if inner := getattr(r, "routes", None):                # an app mounted in this one
                return find(inner, {**scope, **child})
            if child.get("endpoint") or not expand:
                return child.get("endpoint"), {k: str(v) for k, v in child.get("path_params", {}).items()}
            for c in expand([r]):                                  # an included router says only that one of its routes matches
                methods = getattr(c, "methods", None)
                if ((scope["type"] == "websocket") == (not methods) and (not methods or scope["method"] in methods)
                    and (m := compile_path(c.path)[0].match(get_route_path(scope)))):
                    return getattr(c, "endpoint", None), m.groupdict()
            return None, {}
        return None, {}
    return find(app.routes, {**scope, "root_path": getattr(app, "root_path", "") or scope.get("root_path", "")})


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


def with_links(files: dict[str, str]) -> dict[str, str]:
    """`files`, also under the paths Python knows them by when it imports the project through a symbolic link."""
    out = dict(files)
    for entry in sys.path:
        real = os.path.realpath(entry)
        if entry and real != os.path.abspath(entry):
            for file, shown in files.items():
                if Path(file).is_relative_to(real):
                    out[os.path.join(os.path.abspath(entry), os.path.relpath(file, real))] = shown
    return out


def actual(app, root: Path, api: dict, model: dict) -> dict:
    """`api` with the served routes only, at the paths they are served at."""
    defs: dict = {}
    files = with_links({str(root / f["file"]): f["file"] for f in model["files"]})
    for sid, s in model["scopes"].items():
        if s["kind"] in ("FunctionDef", "AsyncFunctionDef"):
            defs.setdefault((str(root / s["file"]), s["name"]), []).append((s["line"], sid))

    def scope_of(fn) -> str | None:
        at = _where(fn)
        if not at:
            return None
        # the first line includes decorators
        return next((sid for line, sid in sorted(defs.get((at[0], at[2]), [])) if line >= at[1]), None)

    def depends(d) -> list[dict]:
        return [{"text": getattr(x.call, "__name__", type(x.call).__name__), "ids": [i] if (i := scope_of(x.call)) else [],
                 "scheme": None, "library": "", "scopes": []}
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
            found = (next((x for x in same if x["full_path"] == path), None)
                     or next((x for x in same if x["path"] and path.endswith(x["path"])), None)
                     or (same[0] if len(same) == 1 else None))
            # a lambda has no function of its own
            s = model["scopes"][handler] if handler else {"file": files[at[0]], "line": at[1]}
            deps = depends(getattr(r, "dependant", None))
            nested(getattr(r, "dependant", None))
            x = {**found, "depends_on": merged(found["depends_on"], deps)} if found else {
                "method": method, "path": path, "router": None, "app": None, "handler": handler, "file": s["file"],
                "line": s["line"],
                "dependencies": [d["text"] for d in deps], "depends_on": deps,
                "docs": {"tags": [str(t) for t in getattr(r, "tags", None) or []],
                         "summary": getattr(r, "summary", None) or (r.name or "").replace("_", " ").title(),
                         "description": getattr(r, "description", "") or "",
                         "operation_id": "", "deprecated": bool(getattr(r, "deprecated", False)),
                         "in_schema": getattr(r, "include_in_schema", True), "parameters": [], "body": None, "security": [],
                         "responses": [], "extra": None}}
            out.append({**x, "full_path": path, "served": True})
    out.sort(key=lambda r: (r["full_path"], r["method"]))
    return {**api, "routes": out, "sub_dependencies": sub}


def _read_names(d) -> set[str]:
    """The headers and cookies a route asks for, its dependencies included."""
    names = {(getattr(f, "alias", None) or f.name).lower().replace("_", "-") for k in ("header_params", "cookie_params")
             for f in getattr(d, k, None) or []}
    for x in getattr(d, "dependencies", None) or []:
        if any(c.__module__.startswith("fastapi.security") for c in type(x.call).__mro__):      # HTTPBearer, APIKeyHeader...
            names |= {"authorization", str(getattr(getattr(x.call, "model", None), "name", "")
                                           or "authorization").lower().replace("_", "-")}
        names |= _read_names(x)
    return names


def _query(d) -> set[str]:
    """The names a route reads after the ?, its dependencies included."""
    return {getattr(f, "alias", None) or f.name for f in getattr(d, "query_params", None)
            or []}.union(*(_query(x) for x in getattr(d, "dependencies", None) or []))


def _about(r, path: str) -> dict:
    """What the code says a route receives and returns."""
    d = getattr(r, "dependant", None)
    body = getattr(d, "body_params", None) or []
    for x in getattr(d, "dependencies", None) or []:
        body = [*body, *(getattr(x, "body_params", None) or [])]
    info = getattr(body[0], "field_info", None) if len(body) == 1 else None
    return {"socket": not getattr(r, "methods", None), "in_path": "{" in path, "headers": _read_names(d), "query": _query(d),
            "input": of_type(getattr(info, "annotation", None)),
            "output": of_type(getattr(r, "response_model", None)), "function": _where(r.endpoint)}


def own(app, files) -> dict[int, list[tuple[str, str, dict]]]:
    """Like `served`, from the app alone: the routes whose function is written in one of `files`."""
    out: dict = {}
    for r, path in _walk(app.routes):
        if (at := _where(r.endpoint)) and at[0] in files:
            methods = getattr(r, "methods", None) or {"WEBSOCKET"}
            for method in methods - ({"HEAD"} if len(methods) > 1 else set()):
                out.setdefault(id(r.endpoint), []).append((method, path, _about(r, path)))
    return out


def served(app, api: dict) -> dict[int, list[tuple[str, str, dict]]]:
    """The function object behind a route -> [(method, full path, what the code says about it)], for the routes of the map."""
    own, out = {(r["method"], r["full_path"]) for r in api["routes"]}, {}
    for r, path in _walk(app.routes):
        for method in getattr(r, "methods", None) or ["WEBSOCKET"]:
            if (method, path) in own:
                out.setdefault(id(r.endpoint), []).append((method, path, _about(r, path)))
    return out
