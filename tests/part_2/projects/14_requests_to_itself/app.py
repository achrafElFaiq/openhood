import asyncio
import contextvars

import httpx
from fastapi import BackgroundTasks, FastAPI, Request, Response
from fastapi.responses import StreamingResponse
from openhood import openhood

app = FastAPI()
openhood(app)


async def ask(path):
    """A request to this app, without the network."""
    transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
    async with httpx.AsyncClient(transport=transport, base_url="http://inside") as client:
        return (await client.get(path)).status_code


def own_address(request):
    host, port = request.scope["server"]
    return f"http://{host}:{port}"


@app.get("/inner/{n}")
async def inner(n: int):
    return n


@app.get("/crash/{n}")
async def crash(n: int):
    raise RuntimeError("inside")


@app.get("/one/{n}")
async def one(n: int):
    return await ask(f"/inner/{n}")


@app.get("/five/{n}")
async def five(n: int):
    return await asyncio.gather(*(ask(f"/inner/{n * 10 + i}") for i in range(5)))


@app.get("/deep/{n}")
async def deep(n: int):
    return await ask(f"/deep/{n - 1}") if n else "bottom"


@app.get("/unknown-inside/{n}")
async def unknown_inside(n: int):
    return await ask(f"/nothing/{n}")


@app.get("/crash-inside/{n}")
async def crash_inside(n: int):
    return await ask(f"/crash/{n}")


@app.get("/network/{n}")
async def network(n: int, request: Request):
    async with httpx.AsyncClient(trust_env=False) as client:
        return (await client.get(f"{own_address(request)}/inner/{n}")).json()


@app.get("/network-sync/{n}")
def network_sync(n: int, request: Request):
    return httpx.get(f"{own_address(request)}/inner/{n}", trust_env=False).json()


@app.get("/background/{n}")
async def background(n: int, tasks: BackgroundTasks):
    tasks.add_task(ask, f"/inner/{n}")
    return n


@app.get("/task/{n}")
async def task(n: int):
    """The inner request is sent by a task that outlives this one, with an empty context."""
    app.state.task = asyncio.create_task(ask(f"/inner/{n}"), context=contextvars.Context())
    return n


class Forward(Response):
    """The answer is the one of another route of the same app."""

    def __init__(self, path):
        super().__init__()
        self.path = path

    async def __call__(self, scope, receive, send):
        clean = {k: scope[k] for k in ("type", "asgi", "http_version", "method", "scheme", "query_string", "headers", "client", "server")}
        await app({**clean, "path": self.path, "raw_path": self.path.encode(), "root_path": ""}, receive, send)


@app.get("/forward/{n}")
async def forward(n: int):
    return Forward(f"/inner/{n}")


@app.get("/while-streaming/{n}")
async def while_streaming(n: int):
    async def words():
        yield "a"
        yield str(await ask(f"/inner/{n}"))

    return StreamingResponse(words())


@app.get("/from-middleware/{n}")
async def from_middleware(n: int):
    return n


@app.middleware("http")
async def asks_first(request: Request, call_next):
    if "x-ask" in request.headers:
        await ask(f"/inner/{request.headers['x-ask']}")
    return await call_next(request)


@app.get("/last/request")
def last():
    return "last"
