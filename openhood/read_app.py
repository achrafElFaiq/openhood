"""Reads what a FastAPI app says about itself: its name, its documentation and its routes."""

import functools
import inspect
import json
import types
import typing

import fastapi.routing
from fastapi.encoders import jsonable_encoder
from pydantic import AliasChoices, BaseModel
from starlette.routing import WebSocketRoute


def read_app(app, project_files):
    """`project_files[path]` is the path to show, None for a file of a library."""
    openapi, problem = read_openapi(app)
    return {
        "name": to_json(app.title),
        "version": to_json(app.version),
        "summary": to_json(app.summary),
        "description": to_json(app.description),
        "tags": [to_json(tag) for tag in app.openapi_tags or []],
        "routes": read_routes(app, project_files),
        "openapi": openapi,
        "problem": problem,
    }


def read_openapi(app):
    """The OpenAPI document of the app, or why it cannot be made."""
    # the app keeps the first document it makes, and which routes it was made for: ours must leave no trace
    kept = {name: value for name, value in dict(vars(app)).items() if "openapi" in name}
    try:
        openapi = app.openapi()
        if not isinstance(openapi, dict):
            raise TypeError(f"app.openapi() returned {type(openapi).__name__}, not a dict")
        return json.loads(json.dumps(openapi), parse_constant=str), None
    except (Exception, SystemExit) as error:
        return {}, reason_of(error)
    finally:
        vars(app).update(kept)


# ------------------------------------------------------------------ routes
def read_routes(app, project_files):
    routes = []
    for path, route in user_routes(app):
        file, line, name = place_of(route.endpoint)
        for method in methods_of(route):
            routes.append({
                "method": method,
                "path": path,
                "function": name,
                "file": project_files[file] or library_of(route.endpoint, file),
                "line": line,
                "summary": getattr(route, "summary", None),
                "description": getattr(route, "description", None) or docstring_of(route.endpoint),
                "tags": [to_json(tag) for tag in getattr(route, "tags", None) or []],
                "deprecated": getattr(route, "deprecated", None),
                "in_schema": getattr(route, "include_in_schema", True),
                "openapi_extra": to_json(getattr(route, "openapi_extra", None)),
                "parameters": read_parameters(getattr(route, "dependant", None)),
                "parameters_known": getattr(route, "dependant", None) is not None,  # not for a route made without FastAPI
            })
    return routes


def user_routes(app):
    """(path, route) of every route a user can call, those that come from a library too."""
    for path, route in all_routes(app.routes):
        if not is_fastapi_page(route.endpoint):
            yield path, route


def is_fastapi_page(endpoint):
    """/docs, /redoc and /openapi.json, which FastAPI adds by itself."""
    return module_of(endpoint) == "fastapi.applications"


def module_of(function):
    try:
        module = function.__module__
    except Exception:  # an object without it, or that raises when it is looked at
        return ""
    return module if isinstance(module, str) else ""


def library_of(endpoint, file):
    """The module of a route's function when it is not in the project: "auth_library.router"."""
    if not file or file.startswith("<"):  # made by a program, or not written in Python
        return ""
    return module_of(function_of(endpoint))


def all_routes(routes, prefix="", parents=()):
    """Every route with its full path, also inside routers and mounted apps."""
    if any(routes is parent for parent in parents):  # an app mounted in itself
        return
    parents = (*parents, routes)
    if hasattr(fastapi.routing, "iter_route_contexts"):  # recent FastAPI keeps a router as one entry
        routes = fastapi.routing.iter_route_contexts(routes)
    for route in routes:
        path = prefix + (getattr(route, "path", None) or "")
        if getattr(route, "endpoint", None):
            yield path, route
        else:
            yield from all_routes(routes_inside(route), path, parents)


def routes_inside(mount):
    """The routes of a mounted app, also when the app is behind middlewares."""
    mount = getattr(mount, "original_route", mount)
    for _ in range(20):
        if getattr(mount, "routes", None):
            return mount.routes
        mount = getattr(mount, "app", None)
    return []


def methods_of(route):
    if isinstance(getattr(route, "original_route", route), WebSocketRoute):
        return ["WEBSOCKET"]
    methods = set(getattr(route, "methods", None) or [])
    if not methods:  # a class with one function per method: get(), post()...
        methods = {name.upper() for name in ["get", "post", "put", "patch", "delete", "options"] if hasattr(route.endpoint, name)}
    if len(methods) > 1:
        methods.discard("HEAD")  # a GET route often answers HEAD too
    return sorted(methods) or ["ANY"]


def function_of(endpoint):
    """The function behind partials and decorators."""
    while isinstance(endpoint, functools.partial):
        endpoint = endpoint.func
    return inspect.unwrap(endpoint)


def docstring_of(endpoint):
    """For the routes whose docstring FastAPI does not read: WebSockets, and those made with Starlette."""
    try:
        return inspect.cleandoc(function_of(endpoint).__doc__ or "")
    except Exception:  # an object that raises when it is looked at, or a mock
        return ""


def place_of(endpoint):
    """(file, line, name) of a route's function, also behind a decorator, a partial or an object that can be called."""
    try:
        return find_place(function_of(endpoint))
    except Exception:  # an object that raises when it is looked at
        return None, None, None


def find_place(endpoint):
    if inspect.isclass(endpoint):
        try:
            return inspect.getsourcefile(endpoint), inspect.getsourcelines(endpoint)[1], endpoint.__name__
        except (OSError, TypeError):
            return None, None, None
    if not hasattr(endpoint, "__code__"):
        endpoint = type(endpoint).__call__
    code = getattr(endpoint, "__code__", None)
    if type(code) is not types.CodeType:  # not written in Python; a mock passes isinstance
        return None, None, None
    return code.co_filename, code.co_firstlineno, code.co_name


# ------------------------------------------------------------------ parameters
def read_parameters(dependant):
    """What a route asks for, its dependencies included."""
    if dependant is None:
        return []
    parameters = {}
    for place in ["path", "query", "header", "cookie", "body"]:
        fields = getattr(dependant, place + "_params")
        media_types = [getattr(field.field_info, "media_type", None) for field in fields]
        for field in fields:
            for name, info in names_in(field, place):
                parameters[place, name] = {
                    "in": place,
                    "name": name,
                    "type": type_name(info.annotation),
                    "required": info.is_required(),
                    "default": default_of(info),
                    # one for the whole body: a form that has a file is sent as multipart
                    "media_type": "multipart/form-data" if "multipart/form-data" in media_types else media_types[0],
                }
    for dependency in dependant.dependencies:
        for parameter in read_parameters(dependency):  # two dependencies can ask for the same header
            parameters.setdefault((parameter["in"], parameter["name"]), parameter)
    return list(parameters.values())


def names_in(field, place):
    """[(name in the request, information)]: one, or one per field when a model holds all the parameters."""
    info = field.field_info
    model = model_in(info.annotation)
    if not model or (place == "body" and "form" not in info.media_type):
        return [(alias_of(info) or field.alias, info)]
    names = []
    for name, inner in model.model_fields.items():
        if place == "header":
            name = name.replace("_", "-")
        names.append((alias_of(inner) or name, inner))
    return names


def model_in(annotation):
    """The Pydantic model of `Page` or `Page | None`."""
    kinds = [kind for kind in typing.get_args(annotation) if kind is not types.NoneType] or [annotation]
    if typing.get_origin(annotation) not in (None, typing.Union, types.UnionType) or len(kinds) > 1:
        return None
    return kinds[0] if inspect.isclass(kinds[0]) and issubclass(kinds[0], BaseModel) else None


def alias_of(info):
    """The name a request uses, when it is not the name of the argument."""
    alias = info.validation_alias
    if isinstance(alias, AliasChoices):
        alias = alias.choices[0]
    return alias if isinstance(alias, str) else info.alias


def default_of(info):
    default = info.get_default()
    if info.is_required() or info.default_factory or default is None:
        return None
    return to_text(default)


def type_name(annotation):
    """int -> "int", list[shop.models.Line] | None -> "list[Line] | None"."""
    origin, inside = typing.get_origin(annotation), typing.get_args(annotation)
    if annotation is types.NoneType:
        return "None"
    if origin in (typing.Union, types.UnionType):
        return " | ".join(type_name(kind) for kind in inside)
    if origin is typing.Annotated:
        return type_name(inside[0])
    if inspect.isclass(origin) and inside:
        return f"{origin.__name__}[{', '.join(type_name(kind) for kind in inside)}]"
    if inspect.isclass(annotation) or isinstance(annotation, (typing.NewType, typing.TypeAliasType)):
        return annotation.__name__
    return "..." if annotation is ... else to_text(annotation).replace("typing.", "")


# ------------------------------------------------------------------ values an author can put anywhere
def to_json(value):
    """The value, or its text when JSON cannot hold it."""
    try:
        return json.loads(json.dumps(jsonable_encoder(value)), parse_constant=str)
    except Exception:
        return to_text(value)


def reason_of(error):
    try:
        return str(error) or type(error).__name__
    except Exception:
        return type(error).__name__


def to_text(value):
    try:
        return repr(value)
    except Exception:
        return type(value).__name__
