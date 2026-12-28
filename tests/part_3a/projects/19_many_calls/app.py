"""More calls than what is noted: the first 5,000 are kept, the others are counted."""
import asyncio

from fastapi import FastAPI
from openhood import openhood
from truth import options, ran

app = FastAPI()
openhood(app, **options(__file__))


def leaf(caller):
    ran("leaf", caller)


def branch(caller):
    me = ran("branch", caller)
    leaf(me)
    leaf(me)


async def async_branch(caller):
    me = ran("async_branch", caller)
    for _ in range(1000):
        leaf(me)
        await asyncio.sleep(0)


def deep(caller, depth):
    me = ran("deep", caller)
    if depth:
        deep(me, depth - 1)


@app.get("/exactly_5000/{name}")
def exactly_5000(name: str):
    me = ran("exactly_5000", name)
    for _ in range(4999):
        leaf(me)


@app.get("/one_too_many/{name}")
def one_too_many(name: str):
    me = ran("one_too_many", name)
    for _ in range(5000):
        leaf(me)


@app.get("/branches/{name}")
def branches(name: str):
    """5,000 ends in the middle of a branch."""
    me = ran("branches", name)
    for _ in range(3000):
        branch(me)


@app.get("/tasks/{name}")
async def tasks(name: str):
    me = ran("tasks", name)
    await asyncio.gather(*(async_branch(me) for _ in range(7)))


@app.get("/deep/{name}")
def deep_(name: str):
    deep(ran("deep_", name), 700)
