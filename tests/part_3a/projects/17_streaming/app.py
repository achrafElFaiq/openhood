"""Streaming: the generator is started by the framework, after the end of the route."""
import asyncio

from fastapi import FastAPI
from fastapi.responses import StreamingResponse
from openhood import openhood
from truth import options, ran

app = FastAPI()
openhood(app, **options(__file__))


def leaf(caller):
    return ran("leaf", caller)


async def async_parts(name):
    me = ran("async_parts", name)
    for _ in range(5):
        await asyncio.sleep(0)
        yield leaf(me)


def sync_parts(name):
    """Each part is asked in a thread, not always the same."""
    me = ran("sync_parts", name)
    for _ in range(5):
        yield leaf(me)


def broken_parts(name):
    me = ran("broken_parts", name, fails=True)
    yield leaf(me)
    raise ValueError("planned")


@app.get("/async_generator/{name}")
async def async_generator(name: str):
    leaf(ran("async_generator", name))
    return StreamingResponse(async_parts(name))


@app.get("/sync_generator/{name}")
def sync_generator(name: str):
    leaf(ran("sync_generator", name))
    return StreamingResponse(sync_parts(name))


@app.get("/broken_generator/{name}")
def broken_generator(name: str):
    ran("broken_generator", name)
    return StreamingResponse(broken_parts(name))


@app.get("/route_that_yields/{name}")
async def route_that_yields(name: str):
    """FastAPI sends one JSON line for each item."""
    me = ran("route_that_yields", name)
    for _ in range(3):
        yield {"part": leaf(me)}
