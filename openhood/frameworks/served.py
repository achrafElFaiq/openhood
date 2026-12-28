"""The routes of the running app: which one a request is for, and what it receives and returns."""

from __future__ import annotations

import functools
import inspect
import re

from fastapi.routing import iter_route_contexts
from starlette.routing import Match, compile_path, get_route_path

from ..read_app import is_fastapi_page, methods_of, user_routes
from ..storage.kind_of_data import of_type


class Route:
    """One route a user can call: its full path, the methods it accepts, and what the code says about it."""

    def __init__(self, path: str, route):
        self.path, self.endpoint, self.about = path, route.endpoint, _about(route, path)
        self.shown = methods_of(route)
        self.methods = {*self.shown, *(getattr(route, "methods", None) or [])}
        if "GET" in self.methods and not getattr(route, "methods", None):      # a class that answers HEAD with its get()
            self.methods.add("HEAD")
        self.pattern = _pattern(path)

    def accepts(self, method: str) -> bool:
        return method in self.methods or "ANY" in self.methods


class Routes:
    """The routes of the app, to find the one a request was for."""

    def __init__(self, app):
        self.app = app
        self._read()

    def _read(self) -> None:
        self.by_function: dict[int, list[Route]] = {}
        for path, route in user_routes(self.app):
            self.by_function.setdefault(id(route.endpoint), []).append(Route(path, route))

    def about(self) -> dict:
        return {(method, route.path): route.about for routes in self.by_function.values() for route in routes for method in route.shown}

    def of(self, watched) -> Route | None:
        """The route a request was for, None when it is not a route of the user. Notes the address on the run."""
        run, request = watched.run, watched.sent_to_routes or watched.arrived
        run.request["path"] = self._address(watched.arrived)
        if route := self._find((watched.at_routes or {}).get("endpoint"), request):
            return route
        function, values = routed(self.app, request)               # a middleware answered, or the route is new
        if function is None or is_fastapi_page(function):
            return None
        run.request["params"] = run.request.get("params") or values
        if not self._find(function, request):                      # added while the app runs
            self._read()
        return self._find(function, request)

    def _find(self, function, request: dict) -> Route | None:
        """One function can be behind several routes: the address tells which one."""
        method, path = request.get("method", "WEBSOCKET"), get_route_path(request)
        return next((route for route in self.by_function.get(id(function), [])
                     if route.accepts(method) and route.pattern.match(path)), None)

    def _address(self, arrived: dict) -> str:
        """The address the visitor sent. `uvicorn --root-path /api` adds /api in front of it; the place of a mounted app is part of it."""
        if self.app.root_path:
            return arrived["path"]
        return get_route_path({"path": arrived["path"], "root_path": arrived.get("app_root_path", arrived.get("root_path", ""))})


def _pattern(path: str):
    try:
        return compile_path(path)[0]
    except (ValueError, AssertionError):                           # the same name twice: in a mount and in its route
        return re.compile("^" + re.sub(r"\\{[^{}]*\\}", lambda m: ".*" if ":path" in m[0] else "[^/]+", re.escape(path)) + "$")


def routed(app, scope: dict):
    """(function, values in the path) of the route a request is for, found as the app's router finds it; (None, {}) when it has none."""
    def find(routes, scope):
        for r in routes:
            match, child = r.matches(dict(scope))
            if match != Match.FULL:
                continue
            if inner := getattr(r, "routes", None):                # an app mounted in this one
                return find(inner, {**scope, **child})
            if child.get("endpoint"):
                return child["endpoint"], {k: str(v) for k, v in child.get("path_params", {}).items()}
            for c in iter_route_contexts([r]):                     # an included router says only that one of its routes matches
                methods = getattr(c, "methods", None)
                if ((scope["type"] == "websocket") == (not methods) and (not methods or scope["method"] in methods)
                    and (m := compile_path(c.path)[0].match(get_route_path(scope)))):
                    return getattr(c, "endpoint", None), m.groupdict()
            return None, {}
        return None, {}
    return find(app.routes, scope)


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
