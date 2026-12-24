"""Requests that meet without a queue: one finishes what another waits for, thirty are in the same place at the same time."""
import asyncio
import functools
import threading
from concurrent.futures import ThreadPoolExecutor

import httpx
from fastapi import FastAPI, Request
from openhood import openhood
from truth import options, ran

app = FastAPI()
openhood(app, **options(__file__))
WAITING, POOL = {}, ThreadPoolExecutor(4)
VISITORS = 30
client_of = lambda request: httpx.AsyncClient(base_url=str(request.base_url), trust_env=False, timeout=30)  # noqa: E731


def leaf(caller):
    return ran("leaf", caller)


def work(caller):
    leaf(ran("work", caller))


async def async_work(caller):
    me = ran("async_work", caller)
    await asyncio.sleep(0)
    leaf(me)


@app.get("/inner/{name}")
def inner(name: str):
    """A `def`: runs in a thread of the framework."""
    me, waiting = ran("inner", name), WAITING[name.rpartition("-")[0]]
    if isinstance(waiting, threading.Barrier):
        return works_with_the_others(me, waiting)
    waiting.get_loop().call_soon_threadsafe(waiting.set_result, "done")
    leaf(me)


def works_with_the_others(caller, barrier):
    """Goes on when all the visitors are at the same place."""
    me = ran("works_with_the_others", caller)
    for _ in range(3):
        barrier.wait(30)
        work(me)
    POOL.submit(work, me).result()
    thread = threading.Thread(target=work, args=(me,))
    thread.start()
    thread.join()
    asyncio.run(async_work(me))


def on_done(caller, future):
    leaf(ran("on_done", caller))


async def waits(caller, future):
    me = ran("waits", caller)
    await future
    leaf(me)


@app.get("/future_finished_by_another/{name}")
async def future_finished_by_another(name: str, request: Request):
    me = ran("future_finished_by_another", name)
    future = WAITING[name] = asyncio.get_running_loop().create_future()
    future.add_done_callback(functools.partial(on_done, me))
    task = asyncio.create_task(waits(me, future))
    async with client_of(request) as client:
        await client.get(f"/inner/{name}-one")
    await task
    leaf(me)


@app.get("/thirty_at_once/{name}")
async def thirty_at_once(name: str, request: Request):
    me = ran("thirty_at_once", name)
    WAITING[name] = threading.Barrier(VISITORS)
    async with client_of(request) as client:
        await asyncio.gather(*(client.get(f"/inner/{name}-{number}") for number in range(VISITORS)))
    leaf(me)
