"""The app sends a request to itself while it answers: they are two requests."""
import asyncio

import httpx
from fastapi import FastAPI, Request
from openhood import openhood
from truth import options, ran

app = FastAPI()
openhood(app, **options(__file__))


def leaf(caller):
    return ran("leaf", caller)


@app.get("/inner/{name}")
async def inner(name: str):
    return leaf(ran("inner", name))


async def ask(caller, base, other):
    me = ran("ask", caller)
    async with httpx.AsyncClient(base_url=base, trust_env=False) as client:
        answer = (await client.get(f"/inner/{other}")).json()
    return [answer, leaf(me)]


@app.get("/async_client/{name}")
async def async_client(name: str, request: Request):
    me = ran("async_client", name)
    base = str(request.base_url)
    return await asyncio.gather(ask(me, base, f"{name}-one"), ask(me, base, f"{name}-two"))


@app.get("/sync_client/{name}")
def sync_client(name: str, request: Request):
    me = ran("sync_client", name)
    answer = httpx.get(f"{request.base_url}inner/{name}-one", trust_env=False).json()
    return [answer, leaf(me)]


@app.get("/without_network/{name}")
async def without_network(name: str):
    """The app is called directly, in the task of the first request."""
    me = ran("without_network", name)
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app), base_url="http://inside") as client:
        answer = (await client.get(f"/inner/{name}-one")).json()
    return [answer, leaf(me)]
