import asyncio

from fastapi import FastAPI, WebSocket
from openhood import openhood

app = FastAPI()
part = FastAPI()
openhood(app)
arrived, released = {}, {}


def event(events, n):
    return events.setdefault(n, asyncio.Event())


@app.websocket("/live/{n}")
async def live(websocket: WebSocket, n: int):
    await websocket.accept(headers=[(b"x-room", b"1")])
    async for text in websocket.iter_text():
        await websocket.send_text(text)


@part.websocket("/live/{n}")
async def part_live(websocket: WebSocket, n: int):
    await websocket.accept()
    async for text in websocket.iter_text():
        await websocket.send_text(text)


@app.websocket("/talks-first/{n}")
async def talks_first(websocket: WebSocket, n: int):
    await websocket.accept()
    await websocket.send_bytes(b"x" * 70_000)
    await websocket.send_json({"n": n})
    await websocket.close(4000)


@app.websocket("/slow/{n}")
async def slow(websocket: WebSocket, n: int):
    """The visitor is gone before this one decides."""
    event(arrived, n).set()
    await event(released, n).wait()
    await websocket.close()


@app.get("/wait/{n}")
async def wait(n: int):
    await event(arrived, n).wait()


@app.get("/release/{n}")
async def release(n: int):
    event(released, n).set()


@app.get("/page/{n}")
def page(n: int):
    return n


@app.get("/last/request")
def last():
    return "last"


class Guard:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        action = dict(scope.get("headers", [])).get(b"x-do")
        if action == b"crash":
            raise RuntimeError("guard")
        if action == b"close":
            await send({"type": "websocket.close", "code": 1008, "reason": ""})
        elif action == b"deny":
            await send({"type": "websocket.http.response.start", "status": 429, "headers": [(b"content-length", b"4")]})
            await send({"type": "websocket.http.response.body", "body": b"wait"})
        elif action == b"answer":
            await send({"type": "websocket.accept", "subprotocol": None, "headers": []})
            await send({"type": "websocket.send", "text": "from the guard"})
            await send({"type": "websocket.close", "code": 1000, "reason": ""})
        else:
            await self.app(dict(scope) if action == b"copy" else scope, receive, send)


app.mount("/part", part)
app.add_middleware(Guard)
