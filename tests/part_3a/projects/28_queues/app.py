"""Queues read by the request itself, or used as a pool: nothing may be missing."""
import asyncio

from fastapi import FastAPI
from openhood import openhood
from truth import options, ran

app = FastAPI()
openhood(app, **options(__file__))


def leaf(caller):
    return ran("leaf", caller)


class Connection:
    pass


POOL = asyncio.Queue()
for _ in range(2):
    POOL.put_nowait(Connection())


async def fetch(caller):
    """Takes a connection that another request gave back a moment ago."""
    me = ran("fetch", caller)
    connection = await POOL.get()
    try:
        await asyncio.sleep(0.001)
        leaf(me)
    finally:
        POOL.put_nowait(connection)


@app.get("/own_pool/{name}")
async def own_pool(name: str):
    me = ran("own_pool", name)
    await asyncio.gather(*(fetch(me) for _ in range(4)))


NEWS = asyncio.Queue()


@app.get("/reads_from_others/{name}")
async def reads_from_others(name: str):
    """What another request put in the queue is read by the route: it goes on with its own work."""
    me = ran("reads_from_others", name)
    leaf(me)
    await NEWS.put("mine")
    await NEWS.get()
    leaf(me)
    leaf(me)


@app.get("/gives_to_others/{name}")
async def gives_to_others(name: str):
    me = ran("gives_to_others", name)
    NEWS.put_nowait("from another request")
    await NEWS.get()
    leaf(me)


@app.get("/with_a_timeout/{name}")
async def with_a_timeout(name: str):
    me, jobs = ran("with_a_timeout", name), asyncio.Queue()

    async def reads(caller):
        mine = ran("with_a_timeout.<locals>.reads", caller)
        await asyncio.wait_for(jobs.get(), 5)
        leaf(mine)
        try:
            await asyncio.wait_for(jobs.get(), 0.01)
        except TimeoutError:
            leaf(mine)

    task = asyncio.create_task(reads(me))
    await jobs.put("job")
    await task
    leaf(me)


@app.get("/full_queue/{name}")
async def full_queue(name: str):
    me, jobs = ran("full_queue", name), asyncio.Queue(maxsize=1)
    jobs.put_nowait(1)
    try:
        jobs.put_nowait(2)
    except asyncio.QueueFull:
        leaf(me)
    jobs.get_nowait()
    await asyncio.create_task(waits(me, jobs))


async def waits(caller, jobs):
    me = ran("waits", caller)
    jobs.put_nowait(3)
    await jobs.get()
    leaf(me)
