"""Two watched apps in one process, on two ports. They share a router, a function and a mounted app, and have the same title."""
import asyncio
import os
import signal
import threading

import httpx
import uvicorn
from fastapi import APIRouter, FastAPI, WebSocket
from openhood import openhood

TOGETHER = os.environ["TOGETHER"]  # "one loop", or "two threads": each app has its own event loop
shared_router = APIRouter()
shared_part = FastAPI()


@shared_router.get("/shared/{n}")
async def shared(n: int):
    return n


@shared_part.get("/items/{n}")
async def item(n: int):
    return n


async def same_function(n: int):
    return n


def make_app():
    app = FastAPI(title="Twin")
    openhood(app)
    app.include_router(shared_router)
    app.mount("/part", shared_part)
    app.add_api_route("/same/{n}", same_function)

    @app.websocket("/live/{n}")
    async def live(websocket: WebSocket, n: int):
        await websocket.accept()
        await websocket.close()

    @app.get("/last/{n}")
    async def last(n: int):
        return n

    return app


one, two = make_app(), make_app()


@one.get("/asks-two/{n}")
async def asks_two(n: int):
    """The other app is called without the network."""
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=two), base_url="http://inside") as client:
        return (await client.get(f"/shared/{n}")).json()


@two.get("/only-two/{n}")
async def only_two(n: int):
    return n


servers = [
    uvicorn.Server(uvicorn.Config(app, port=int(os.environ[port])))
    for app, port in ((one, "PORT"), (two, "SECOND_PORT"))
]


def stop(*_):
    for server in servers:
        server.should_exit = True


async def one_loop():
    await asyncio.gather(*(server.serve() for server in servers))


if TOGETHER == "one loop":
    signal.signal(signal.SIGTERM, stop)
    asyncio.run(one_loop())
else:
    threads = [threading.Thread(target=server.run) for server in servers]
    signal.signal(signal.SIGTERM, stop)
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
