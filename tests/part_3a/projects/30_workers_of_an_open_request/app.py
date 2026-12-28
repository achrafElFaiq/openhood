"""A request starts a worker and stays open: the worker does jobs for it, for another request, then for it again.

Its own jobs must all be there, under the worker. The jobs of the others may be absent, but never in the first one."""
import asyncio
import collections
import queue
import threading
from types import SimpleNamespace

import httpx
from fastapi import FastAPI, Request
from openhood import openhood
from truth import caller_of_a_job, options, ran

app = FastAPI()
openhood(app, **options(__file__))

QUEUES = {
    "tasks": {"fifo": asyncio.Queue, "lifo": asyncio.LifoQueue, "priority": asyncio.PriorityQueue},
    "threads": {"fifo": queue.Queue, "lifo": queue.LifoQueue, "priority": queue.PriorityQueue},
}
ITEMS = {"none": None, "number": 1, "text": "wake up"}
SHOPS = {}


# A queue whose items say nothing: whose job it is stands in `owners`, in the order the worker takes them.
# These two are lambdas, which are never noted
new_shop = lambda jobs, item: SimpleNamespace(jobs=jobs, item=item, owners=collections.deque(), closed=False)  # noqa: E731
client_of = lambda request: httpx.AsyncClient(base_url=str(request.base_url), trust_env=False)  # noqa: E731


def leaf(caller):
    return ran("leaf", caller)


def do_job(caller):
    leaf(ran("do_job", caller))


def give(caller, shop):
    ran("give", caller)
    done = threading.Event()
    shop.owners.append((caller, done))
    shop.jobs.put_nowait(shop.item)
    return done


async def task_worker(caller, shop):
    me = ran("task_worker", caller)
    while True:
        await shop.jobs.get()
        if shop.closed:
            return
        owner, done = shop.owners.popleft()
        do_job(caller_of_a_job(me, owner))
        done.set()


def thread_worker(caller, shop):
    me = ran("thread_worker", caller)
    while True:
        shop.jobs.get()
        if shop.closed:
            return
        owner, done = shop.owners.popleft()
        do_job(caller_of_a_job(me, owner))
        done.set()


@app.get("/inner/{name}")
async def inner(name: str, wait: bool = True):
    """Another request, that gives one job to the worker of the first one."""
    me = ran("inner", name)
    done = give(me, SHOPS[name.rpartition("-")[0]])
    if wait:
        while not done.is_set():
            await asyncio.sleep(0.001)


@app.get("/one_by_one/{where}/{kind}/{item}/{name}")
async def one_by_one(where: str, kind: str, item: str, name: str, request: Request):
    """Mine, another's, another's, mine, mine: each one is done before the next one is given."""
    me = ran("one_by_one", name)
    shop = SHOPS[name] = new_shop(QUEUES[where][kind](), ITEMS[item])
    if where == "tasks":
        worker = asyncio.create_task(task_worker(me, shop))
    else:
        worker = threading.Thread(target=thread_worker, args=(me, shop))
        worker.start()
    async with client_of(request) as client:
        for who in ("me", "one", "two", "me", "me"):
            if who == "me":
                done = give(me, shop)
                while not done.is_set():
                    await asyncio.sleep(0.001)
            else:
                (await client.get(f"/inner/{name}-{who}")).raise_for_status()
    shop.closed = True
    shop.jobs.put_nowait(shop.item)
    await (worker if where == "tasks" else asyncio.to_thread(worker.join))
    leaf(me)


@app.get("/all_waiting/{where}/{item}/{name}")
async def all_waiting(where: str, item: str, name: str, request: Request):
    """The five jobs are in the queue before the worker starts."""
    me = ran("all_waiting", name)
    shop = SHOPS[name] = new_shop(QUEUES[where]["fifo"](), ITEMS[item])
    async with client_of(request) as client:
        for who in ("me", "one", "two", "me", "me"):
            if who == "me":
                last = give(me, shop)
            else:
                (await client.get(f"/inner/{name}-{who}?wait=false")).raise_for_status()
    if where == "tasks":
        worker = asyncio.create_task(task_worker(me, shop))
    else:
        worker = threading.Thread(target=thread_worker, args=(me, shop))
        worker.start()
    while not last.is_set():
        await asyncio.sleep(0.001)
    shop.closed = True
    shop.jobs.put_nowait(shop.item)
    await (worker if where == "tasks" else asyncio.to_thread(worker.join))
    leaf(me)
