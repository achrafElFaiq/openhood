"""The framework itself starts tasks and threads: under a BaseHTTPMiddleware the route runs in a task, a `def` runs in a thread.

They are not workers. What they take from a queue is for them, even when another request put it there for the first time."""
import asyncio
import queue
from typing import Annotated

import httpx
from fastapi import Depends, FastAPI, Request
from openhood import openhood
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import StreamingResponse
from truth import options, ran

app = FastAPI()
POOLS = {}
client_of = lambda request: httpx.AsyncClient(base_url=str(request.base_url), trust_env=False)  # noqa: E731


app.add_middleware(BaseHTTPMiddleware, dispatch=lambda request, call_next: call_next(request))  # a lambda is never noted
openhood(app, **options(__file__))


def leaf(caller):
    return ran("leaf", caller)


@app.get("/inner/{name}")
async def inner(name: str):
    """Creates the connection and puts it in the pool."""
    ran("inner", name)
    POOLS[name.rpartition("-")[0]].put_nowait(object())


async def filled_pool(name: str, request: Request):
    """Runs first: the other request comes and goes."""
    ran("filled_pool", name)
    pool = POOLS[name] = queue.Queue() if "_def" in request.url.path else asyncio.Queue()
    async with client_of(request) as client:
        (await client.get(f"/inner/{name}-one")).raise_for_status()
    return pool


Pool = Annotated[asyncio.Queue | queue.Queue, Depends(filled_pool)]


@app.get("/route/{name}")
async def route(name: str, pool: Pool):
    me = ran("route", name)
    connection = await pool.get()
    leaf(me)
    pool.put_nowait(connection)
    leaf(me)


@app.get("/route_def/{name}")
def route_def(name: str, pool: Pool):
    me = ran("route_def", name)
    connection = pool.get()
    leaf(me)
    pool.put(connection)
    leaf(me)


async def connection_of(name: str, pool: Pool):
    me = ran("connection_of", name)
    connection = await pool.get()
    leaf(me)
    yield connection
    leaf(me)
    pool.put_nowait(connection)


@app.get("/dependency/{name}")
async def dependency(name: str, connection: Annotated[object, Depends(connection_of)]):
    leaf(ran("dependency", name))


def sync_connection_of(name: str, pool: Pool):
    me = ran("sync_connection_of", name)
    connection = pool.get()
    leaf(me)
    yield connection
    leaf(me)
    pool.put(connection)


@app.get("/dependency_def/{name}")
def dependency_def(name: str, connection: Annotated[object, Depends(sync_connection_of)]):
    leaf(ran("dependency_def", name))


@app.get("/stream/{name}")
async def stream(name: str, pool: Pool):
    ran("stream", name)

    async def parts():
        me = ran("stream.<locals>.parts", name)
        await pool.get()
        yield "one"
        leaf(me)
    return StreamingResponse(parts())
