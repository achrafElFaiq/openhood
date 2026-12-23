import httpx
from fastapi import FastAPI, Request, WebSocket
from fastapi.responses import PlainTextResponse
from openhood import openhood

app = FastAPI()
shop = FastAPI()
openhood(app)


@app.get("/books/{n}")
def book(n: int):
    return n


@app.delete("/books/{n}")
def remove(n: int):
    return -n


@app.post("/upper/{n}")
async def upper(n: int, request: Request):
    return (await request.body()).decode()


@app.get("/first-elsewhere/{n}")
def first_elsewhere(n: int):
    return n


@app.get("/crash/{n}")
def crash(n: int):
    raise RuntimeError("crash")


@app.get("/café/{n}")
def coffee(n: int):
    return n


@app.get("/calls/{n}")
async def calls(n: int):
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://inside") as client:
        return (await client.get(f"/fr/books/{n}")).json()


@app.websocket("/live/{n}")
async def live(websocket: WebSocket, n: int):
    await websocket.accept()
    await websocket.close()


@shop.get("/items/{n}")
def item(n: int):
    return n


app.mount("/shop", shop)


@app.get("/last/request")
def last():
    return "last"


class InnerRefusal:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if b"x-inner-refuse" in dict(scope.get("headers", [])):
            return await PlainTextResponse("no", 403)(scope, receive, send)
        await self.app(scope, receive, send)


class Change:
    """Always passes on a copy: the request it was given is not touched."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        headers, path = dict(scope.get("headers", [])), scope.get("path", "")
        if path.startswith("/fr/"):
            scope = with_path(scope, path.removeprefix("/fr"))
        if b"x-head-as-get" in headers:
            scope = {**scope, "method": "GET"}
        if b"x-method" in headers:
            scope = {**scope, "method": headers[b"x-method"].decode()}
        if b"x-root" in headers:
            scope = {**scope, "root_path": headers[b"x-root"].decode()}
        if b"x-upper" in headers:
            receive = in_capitals(receive)
        if path.startswith("/second-chance/"):
            return await self.two(scope, path, path.removeprefix("/second-chance"), receive, send)
        if path.startswith("/first-elsewhere/"):
            return await self.two(scope, "/nowhere", path, receive, send)
        await self.app(scope, receive, send)

    async def two(self, scope, first, second, receive, send):
        """Try an address that has no route, forget its answer, then use the other one."""

        async def forget(message):
            pass

        await self.app(with_path(scope, first), receive, forget)
        await self.app(with_path(scope, second), receive, send)


def with_path(scope, path):
    return {**scope, "path": path, "raw_path": path.encode()}


def in_capitals(receive):
    async def changed():
        message = await receive()
        return {**message, "body": message.get("body", b"").upper()}

    return changed


app.add_middleware(InnerRefusal)
app.add_middleware(Change)


@app.middleware("http")
async def without_http(request: Request, call_next):
    """The same change, written with FastAPI's decorator."""
    if request.scope["path"].startswith("/http/"):
        request.scope["path"] = request.scope["path"].removeprefix("/http")
    return await call_next(request)
