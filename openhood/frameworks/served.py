"""The routes of the running app: which one a request is for, and what it receives and returns."""

from __future__ import annotations

import functools
import inspect

from ..read_app import methods_of, user_routes
from ..recording.label import of_type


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
    try:
        return _find(fn)
    except Exception:                                              # an object that raises when it is looked at
        return None


def _find(fn):
    while isinstance(fn, functools.partial):
        fn = fn.func
    fn = inspect.unwrap(fn)
    if inspect.isclass(fn):
        fn = fn.__init__
    elif not hasattr(fn, "__code__"):
        fn = getattr(fn, "__func__", None) or getattr(type(fn), "__call__", None)
    code = getattr(getattr(fn, "__func__", fn), "__code__", None)
    return (code.co_filename, code.co_firstlineno, code.co_name) if code else None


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
    return {"socket": methods_of(r) == ["WEBSOCKET"], "in_path": "{" in path, "headers": _read_names(d), "query": _query(d),
            "input": of_type(getattr(info, "annotation", None)),
            "output": of_type(getattr(r, "response_model", None)), "function": _where(r.endpoint)}


def own(app) -> dict[int, list[tuple[str, str, dict]]]:
    """The function object behind a route -> [(method, full path, what the code says about it)], for the routes the page lists."""
    out: dict = {}
    for path, route in user_routes(app):
        for method in methods_of(route):
            out.setdefault(id(route.endpoint), []).append((method, path, _about(route, path)))
    return out
