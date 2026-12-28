"""One app that has every kind of route. The environment chooses its middlewares and the place of openhood(app).

An address is /{kind}/{ending}/{n}: the kind of route, how the request ends, and its own number.
"""
import hashlib
import os
import sys

from fastapi import APIRouter, BackgroundTasks, Depends, FastAPI, HTTPException, Request, WebSocket
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, PlainTextResponse, RedirectResponse, StreamingResponse
from openhood import openhood
from starlette.applications import Starlette
from starlette.middleware.gzip import GZipMiddleware
from starlette.middleware.trustedhost import TrustedHostMiddleware
from starlette.routing import Route, WebSocketRoute

MIDDLEWARES, PLACE = os.environ["MIDDLEWARES"], os.environ["PLACE"]
METHODS = ["GET", "HEAD", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"]


class OwnError(Exception):
    pass


# --- what every route does


def description(request, body):
    """What the app received: it must be the same with and without OpenHood."""
    scope = request.scope
    facts = {k: str(scope.get(k)) for k in ("type", "http_version", "method", "scheme", "path", "raw_path", "query_string", "root_path", "path_params")}
    return {**facts, "headers": request.headers.items(), "size": len(body), "sha": hashlib.sha256(body).hexdigest()}


async def words(crash):
    yield "one "
    if crash:
        raise RuntimeError("in the middle")
    yield "two"


async def finish(request: Request, tasks=None):
    """End the request in the way its address says."""
    ending = request.path_params["ending"]
    if ending in ("stream", "stream-crash"):
        return StreamingResponse(words(ending == "stream-crash"))
    if ending == "error":
        raise HTTPException(418, "teapot")
    if ending == "own-error":
        raise OwnError
    if ending == "crash":
        raise RuntimeError("crash")
    if ending == "redirect":
        return RedirectResponse("/elsewhere")
    if ending == "empty":
        return PlainTextResponse(status_code=204)
    if ending == "background" and tasks is not None:
        tasks.add_task(sys.stdout.write, "after the answer\n")  # one write: print makes two, others can come between
    return JSONResponse(description(request, await request.body()), background=tasks)


async def talk(websocket: WebSocket):
    ending = websocket.path_params["ending"]
    if ending == "refuse":
        return await websocket.close(1008)
    if ending == "crash-before":
        raise RuntimeError("before")
    await websocket.accept()
    if ending == "crash-after":
        raise RuntimeError("after")
    if ending == "echo":
        await websocket.send_text(await websocket.receive_text())
    await websocket.close()


async def refuse(ending: str):
    if ending == "refused":
        raise HTTPException(401, "a dependency refuses")


# --- the kinds of routes; each place has its own functions


def add_routes(place, path, socket_path):
    """The FastAPI routes of an app or a router."""

    @place.api_route(path, methods=METHODS, dependencies=[Depends(refuse)])
    async def route(ending: str, request: Request, tasks: BackgroundTasks, size: int = 0):
        return await finish(request, tasks)

    @place.websocket(socket_path)
    async def socket(websocket: WebSocket):
        await talk(websocket)


def starlette_routes(path, socket_path):
    async def route(request):
        return await finish(request)

    async def socket(websocket):
        await talk(websocket)

    return [Route(path, route, methods=METHODS), WebSocketRoute(socket_path, socket)]


def own_errors(app):
    app.add_exception_handler(OwnError, lambda request, error: JSONResponse({"own": True}, 409))


def add_everything(app):
    both = "/{ending}/{n}", "/live/{ending}/{n}"
    router, outer, inner = APIRouter(prefix="/router"), APIRouter(prefix="/nested"), APIRouter(prefix="/{level}")
    add_routes(app, "/app" + both[0], "/app" + both[1])
    add_routes(router, *both)
    add_routes(inner, *both)
    outer.include_router(inner)
    app.include_router(router)
    app.include_router(outer)
    add_routes(app, "/converter/{ending}/{n:int}", "/converter/live/{ending}/{n:int}")
    app.router.routes += starlette_routes("/starlette" + both[0], "/starlette" + both[1])
    mounted, tenant = FastAPI(), FastAPI()
    for place in (mounted, tenant):
        add_routes(place, *both)
        own_errors(place)
    app.mount("/mounted/{area}", mounted)
    old = Starlette(routes=starlette_routes(*both))
    own_errors(old)
    app.mount("/old", old)
    app.host("tenant.test", tenant)
    own_errors(app)

    @app.post("/add-late")
    async def add_late():
        add_routes(app, "/late" + both[0], "/late" + both[1])

    @app.get("/last/{n}")
    async def last(n: int):
        return n


# --- the middlewares


class Asgi:
    """A plain ASGI middleware. It refuses .../stopped/..., changes the status of .../changed/..."""

    def __init__(self, app, copy=False, crash=False):
        self.app, self.copy, self.crash = app, copy, crash

    async def __call__(self, scope, receive, send):
        if "/stopped/" in scope.get("path", ""):
            if self.crash:
                raise RuntimeError("the middleware crashes")
            if scope["type"] == "websocket":
                return await send({"type": "websocket.close", "code": 1008, "reason": ""})
            return await PlainTextResponse("stopped", 403)(scope, receive, send)

        async def add_header(message):
            if message["type"] == "http.response.start":
                message["headers"] = [*message.get("headers", []), (b"x-asgi", b"seen")]
                if "/changed/" in scope["path"]:
                    message["status"] = 299
            await send(message)

        await self.app(dict(scope) if self.copy else scope, receive, add_header)


class WithoutLanguage:
    """The visitor asks /fr/...; the routes receive a copy of the request without /fr."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope.get("path", "").startswith("/fr/"):
            path = scope["path"].removeprefix("/fr")
            scope = {**scope, "path": path, "raw_path": path.encode()}
        await self.app(scope, receive, send)


async def http_middleware(request, call_next):
    if "/stopped/" in request.url.path:
        return PlainTextResponse("stopped", 429)
    response = await call_next(request)
    response.headers["x-http"] = "seen"
    if "/changed/" in request.url.path:
        response.status_code = 298
    return response


def add_middlewares(app):
    if MIDDLEWARES == "asgi":
        app.add_middleware(Asgi)
    elif MIDDLEWARES == "asgi-copy":
        app.add_middleware(Asgi, copy=True)
    elif MIDDLEWARES == "asgi-crash":
        app.add_middleware(Asgi, crash=True)
    elif MIDDLEWARES == "http":
        app.middleware("http")(http_middleware)
    elif MIDDLEWARES == "http-twice":
        app.middleware("http")(http_middleware)
        app.middleware("http")(http_middleware)
    elif MIDDLEWARES == "rewrite":
        app.add_middleware(WithoutLanguage)
    elif MIDDLEWARES == "all":
        app.middleware("http")(http_middleware)
        app.add_middleware(GZipMiddleware, minimum_size=1)
        app.add_middleware(CORSMiddleware, allow_origins=["https://good.example"])
        app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "tenant.test"])
        app.add_middleware(Asgi, copy=True)


app = FastAPI()
if PLACE == "first":
    openhood(app)
add_everything(app)
if PLACE == "middle":
    openhood(app)
add_middlewares(app)
if PLACE == "last":
    openhood(app)
