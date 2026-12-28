"""Objects that go through a queue: destroyed once the request is saved, and not looked at. The app says it itself, in its answer."""
import asyncio
import contextlib
import contextvars
import gc
import queue
import threading
import weakref

import httpx
from fastapi import FastAPI, Request
from openhood import openhood
from truth import options

app = FastAPI()
openhood(app, **options(__file__))
WAYS, ALIVE, KEPT = {}, {}, []
VARIABLE = contextvars.ContextVar("VARIABLE")
WORKER_JOBS = asyncio.Queue()


class Thing:
    pass


def way(function):
    WAYS[function.__name__] = function
    return function


async def takes(jobs):
    await jobs.get()


@way
async def taken_by_a_task(thing):
    jobs = asyncio.Queue()
    task = asyncio.create_task(takes(jobs))
    await jobs.put(thing)
    await task


@way
async def taken_by_a_thread(thing):
    jobs = queue.Queue()
    jobs.put(thing)
    await asyncio.to_thread(jobs.get)


async def works_for_ever():
    while True:
        thing, done = await WORKER_JOBS.get()
        done.set()
        del thing, done


@app.get("/starts_the_worker")
async def starts_the_worker():
    if not KEPT:
        KEPT.append(asyncio.create_task(works_for_ever()))


@way
async def taken_by_the_worker_of_another(thing):
    done = asyncio.Event()
    WORKER_JOBS.put_nowait((thing, done))
    await done.wait()


@way
async def queue_thrown_away(thing):
    asyncio.Queue().put_nowait(thing)


@way
async def given_back_twice(thing):
    pool = asyncio.LifoQueue()
    for _ in range(3):
        pool.put_nowait(thing)
        await pool.get()


@way
async def in_a_context(thing):
    VARIABLE.set(thing)


@way
async def asked_by_a_future(thing):
    future = asyncio.get_running_loop().create_future()
    asyncio.get_running_loop().call_soon(future.set_result, thing)
    await future


@app.get("/does/{what}/{name}")
async def does(what: str, name: str):
    thing = Thing()
    ALIVE[name] = freed = threading.Event()
    weakref.finalize(thing, freed.set)
    await WAYS[what](thing)


@app.get("/freed/{what}/{name}")
async def freed(what: str, name: str, request: Request):
    """The worker is of another request, that is over."""
    async with httpx.AsyncClient(base_url=str(request.base_url), trust_env=False, headers={"Connection": "close"}) as client:
        (await client.get("/starts_the_worker")).raise_for_status()
        (await client.get(f"/does/{what}/{name}")).raise_for_status()
    with contextlib.suppress(TimeoutError):
        async with asyncio.timeout(8):
            while not ALIVE[name].is_set():
                gc.collect()
                await asyncio.sleep(0.05)
    return "destroyed" if ALIVE[name].is_set() else "still alive after 8 seconds"


LOOKED_AT = []


class Shy:
    """Says how it is looked at. Being ordered is what a PriorityQueue does itself."""

    __slots__ = ("place",)  # no weak reference to it, no other attribute

    def __init__(self, place):
        self.place = place

    def __eq__(self, other):
        LOOKED_AT.append("eq")
        return True

    def __hash__(self):
        LOOKED_AT.append("hash")
        raise TypeError("planned")

    def __bool__(self):
        LOOKED_AT.append("bool")
        raise TypeError("planned")

    def __len__(self):
        LOOKED_AT.append("len")
        return -1

    def __lt__(self, other):
        LOOKED_AT.append("lt")
        return self.place < other.place


class Refusal(Exception):
    def __str__(self):
        LOOKED_AT.append("str")
        return "planned"


def refuses():
    raise Refusal


@app.get("/gives/{name}")
async def gives(name: str):
    for place in (2, 1):
        KEPT[-1].put_nowait(Shy(place))


@app.get("/looked_at/{how}/{name}")
async def looked_at(how: str, name: str, request: Request):
    """Two objects given by another request, and taken in a task or a thread."""
    LOOKED_AT.clear()
    if how == "as_an_argument":
        receives(Shy(1), more=[Shy(2)])
        return LOOKED_AT
    if how == "as_an_error":
        with contextlib.suppress(Refusal):
            refuses()
        return len(LOOKED_AT) <= 1  # its text is asked once, as Python does to print it
    jobs = asyncio.PriorityQueue() if how == "in_a_queue" else queue.PriorityQueue()
    KEPT.append(jobs)
    async with httpx.AsyncClient(base_url=str(request.base_url), trust_env=False) as client:
        (await client.get(f"/gives/{name}")).raise_for_status()
    KEPT.pop()
    for _ in range(2):
        await (asyncio.create_task(jobs.get()) if how == "in_a_queue" else asyncio.to_thread(jobs.get))
    return LOOKED_AT


def receives(thing, more):
    return thing
