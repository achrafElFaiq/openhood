"""Reads what a FastAPI app says about itself: its name, its documentation and its routes."""

import functools
import inspect

import fastapi.routing
from fastapi.encoders import jsonable_encoder


def read_app(app, project_files):
    try:
        openapi, problem = app.openapi(), None
    except Exception as error:
        openapi, problem = {}, str(error)

    return {
        "name": app.title,
        "version": app.version,
        "summary": app.summary,
        "description": app.description,
        "routes": read_routes(app, project_files),
        "openapi": openapi,
        "problem": problem,
    }


def read_routes(app, project_files):
    """The routes written in the project: not /docs, nor those of a library."""
    routes = []
    for path, route in all_routes(app.routes):
        code = code_of(route.endpoint)
        if code is None or code.co_filename not in project_files:
            continue
        methods = getattr(route, "methods", None) or {"WEBSOCKET"}
        if len(methods) > 1:
            methods = methods - {"HEAD"}  # a GET route often answers HEAD too
        for method in sorted(methods):
            routes.append({
                "method": method,
                "path": path,
                "function": code.co_name,
                "file": project_files[code.co_filename],
                "line": code.co_firstlineno,
                "tags": jsonable_encoder(getattr(route, "tags", [])),  # a tag can be an Enum
                "parameters": read_parameters(getattr(route, "dependant", None)),
            })
    return routes


def all_routes(routes, prefix=""):
    """Every route with its full path, also inside routers and mounted apps."""
    if hasattr(fastapi.routing, "iter_route_contexts"):  # recent FastAPI keeps a router as one entry
        routes = fastapi.routing.iter_route_contexts(routes)
    for route in routes:
        path = prefix + getattr(route, "path", "")
        if getattr(route, "endpoint", None):
            yield path, route
        elif getattr(route, "routes", None):
            yield from all_routes(route.routes, path)


def code_of(endpoint):
    """The code of a route's function, also behind a decorator, a partial or an object that can be called."""
    while isinstance(endpoint, functools.partial):
        endpoint = endpoint.func
    endpoint = inspect.unwrap(endpoint)
    if not hasattr(endpoint, "__code__"):
        endpoint = type(endpoint).__call__
    return getattr(endpoint, "__code__", None)


def read_parameters(dependant):
    """What a route asks for, its dependencies included."""
    if dependant is None:
        return []
    parameters = []
    for place in ["path", "query", "header", "cookie", "body"]:
        for field in getattr(dependant, place + "_params"):
            parameters.append({"in": place, "name": field.alias, "required": field.field_info.is_required()})
    for dependency in dependant.dependencies:
        parameters += read_parameters(dependency)
    return parameters
