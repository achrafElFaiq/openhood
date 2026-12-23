"""Each request writes what it saw; /seen/{n} gives it back once the request n is completely over."""
import asyncio
import re

import anyio
from fastapi import Depends, FastAPI, Request, WebSocket
from fastapi.responses import PlainTextResponse, StreamingResponse
from openhood import openhood

app = FastAPI()
seen, inside, over = {}, {}, {}
NEVER = asyncio.Event()
ADDRESS = re.compile(r"\b[0-9a-f]{7,}\b.*")  # an address in memory, and the description of the task


def event(events, n):
    return events.setdefault(int(n), asyncio.Event())


def note(n, text):
    seen.setdefault(int(n), []).append(text)


class Watch:
    """Notes the error that crosses this place of the code, and lets it go on."""

    def __init__(self, n, place):
        self.n, self.place = n, place

    def __enter__(self):
        note(self.n, f"{self.place}: in")

    def __exit__(self, kind, error, trace):
        note(self.n, f"{self.place}: {ADDRESS.sub('...', repr(error))}")


async def dependency(n: int):
    with Watch(n, "dependency"):
        yield


@app.get("/never/{n}", dependencies=[Depends(dependency)])
async def never(n: int):
    with Watch(n, "route"):
        await NEVER.wait()


@app.get("/endless/{n}")
async def endless(n: int):
    async def lines():
        with Watch(n, "stream"):
            while True:
                yield "line\n"
                await asyncio.sleep(0.005)

    return StreamingResponse(lines())


@app.get("/disconnect/{n}")
async def disconnect(n: int, request: Request):
    event(inside, n).set()
    while not await request.is_disconnected():
        await asyncio.sleep(0.005)
    note(n, "the visitor left")


@app.post("/upload/{n}")
async def upload(n: int, request: Request):
    with Watch(n, "route"):
        async for piece in request.stream():
            event(inside, n).set()


@app.get("/crash/{n}", dependencies=[Depends(dependency)])
async def crash(n: int):
    raise RuntimeError(f"crash {n}")


@app.get("/stream-crash/{n}")
async def stream_crash(n: int):
    async def lines():
        with Watch(n, "stream"):
            yield "line"
            raise RuntimeError(f"crash {n}")

    return StreamingResponse(lines())


@app.websocket("/live/{n}")
async def live(websocket: WebSocket, n: int):
    await websocket.accept()
    with Watch(n, "route"):
        while True:
            note(n, await websocket.receive_text())


@app.websocket("/live-crash/{n}")
async def live_crash(websocket: WebSocket, n: int):
    await websocket.accept()
    raise RuntimeError(f"crash {n}")


@app.websocket("/live-crash-before/{n}")
async def live_crash_before(websocket: WebSocket, n: int):
    raise RuntimeError(f"crash {n}")


@app.websocket("/live-never/{n}")
async def live_never(websocket: WebSocket, n: int):
    with Watch(n, "route"):
        await NEVER.wait()


@app.get("/inside/{n}")
async def is_inside(n: int):
    await event(inside, n).wait()


@app.get("/seen/{n}")
async def what_was_seen(n: int):
    await event(over, n).wait()
    return seen[n]


@app.get("/last/request")
def last():
    return "last"


async def inside_the_route(n):
    """Wait until the route has begun: a slow machine must not change what is stopped."""
    while "route: in" not in seen.get(int(n), []):
        await asyncio.sleep(0)


async def cancel_from_inside(limit, n):
    await inside_the_route(n)
    limit.cancel()


class Stop:
    """Stops the work in the way the header x-stop says, then answers itself."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        how = dict(scope.get("headers", [])).get(b"x-stop", b"").decode()
        if not how:
            return await self.app(scope, receive, send)
        n, work = scope["path"].split("/")[-1], self.app(scope, receive, send)
        if how == "time limit":
            task = asyncio.create_task(work)
            await inside_the_route(n)
            try:
                await asyncio.wait_for(task, 0.01)
            except TimeoutError:
                note(n, "stopped by the time limit")
        elif how == "cancel scope":
            with anyio.CancelScope() as limit:
                stopper = asyncio.create_task(cancel_from_inside(limit, n))
                await work
            await stopper
            note(n, f"stopped by the scope: {limit.cancelled_caught}")
        else:
            task = asyncio.create_task(work)
            await inside_the_route(n)
            task.cancel("enough")
            await asyncio.wait([task])
            note(n, f"task cancelled: {task.cancelled()}")
        if scope["type"] == "http":
            return await PlainTextResponse("stopped", 503)(scope, receive, send)
        await send({"type": "websocket.close", "code": 1013, "reason": ""})


class Around:
    """A layer around the app: what it sees is what the server sees."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        n = scope.get("path", "").split("/")[-1]
        if not n.isdigit() or scope["path"].startswith(("/seen/", "/inside/")):
            return await self.app(scope, receive, send)
        try:
            with Watch(n, "server"):
                await self.app(scope, receive, send)
        finally:
            event(over, n).set()


app.add_middleware(Stop)
openhood(app)
app = Around(app)
