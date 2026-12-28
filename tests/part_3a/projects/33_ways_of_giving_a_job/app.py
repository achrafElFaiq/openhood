"""The jobs come in the queue in other ways than `jobs.put_nowait(job)`, or the worker runs elsewhere than in a task or a thread of its own.

Each time: one job of the first request, one of another request, one of the first again."""
import asyncio
import queue
import threading
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace

import httpx
from fastapi import FastAPI, Request
from openhood import openhood
from truth import caller_of_a_job, options, ran

app = FastAPI()
openhood(app, **options(__file__))
SHOPS = {}


def leaf(caller):
    return ran("leaf", caller)


def do_job(caller):
    leaf(ran("do_job", caller))


async def task_worker(caller, jobs):
    me = ran("task_worker", caller)
    while job := await jobs.get():
        do_job(caller_of_a_job(me, job.owner))
        job.done.set()


def thread_worker(caller, jobs):
    me = ran("thread_worker", caller)
    while job := jobs.get():
        do_job(caller_of_a_job(me, job.owner))
        job.done.set()


async def worker_that_tries_twice(caller, jobs):
    """The first time, it puts the job back in the queue."""
    me = ran("worker_that_tries_twice", caller)
    while job := await jobs.get():
        do_job(caller_of_a_job(me, job.owner))
        if job.tried:
            job.done.set()
        else:
            job.tried = True
            jobs.put_nowait(job)


async def directly(caller, jobs, job):
    ran("directly", caller)
    jobs.put_nowait(job)


async def by_a_task(caller, jobs, job):
    ran("by_a_task", caller)
    await asyncio.create_task(jobs.put(job))


async def by_a_timer(caller, jobs, job):
    ran("by_a_timer", caller)
    asyncio.get_running_loop().call_later(0.001, jobs.put_nowait, job)


async def by_a_thread(caller, jobs, job):
    ran("by_a_thread", caller)
    await asyncio.to_thread(asyncio.get_running_loop().call_soon_threadsafe, jobs.put_nowait, job)


async def by_a_thread_that_waits(caller, jobs, job):
    ran("by_a_thread_that_waits", caller)
    loop = asyncio.get_running_loop()
    await asyncio.to_thread(lambda: asyncio.run_coroutine_threadsafe(jobs.put(job), loop).result())


GIVES = {f.__name__: f for f in (directly, by_a_task, by_a_timer, by_a_thread, by_a_thread_that_waits)}


async def give_and_wait(caller, give, jobs):
    me = ran("give_and_wait", caller)
    job = SimpleNamespace(owner=me, done=threading.Event(), tried=False)
    await give(me, jobs, job)
    while not job.done.is_set():
        await asyncio.sleep(0.001)


@app.get("/inner/{name}")
async def inner(name: str):
    await give_and_wait(ran("inner", name), *SHOPS[name.rpartition("-")[0]])


async def mine_another_mine(caller, request, give, jobs):
    """Gives the three jobs, then tells the worker to stop."""
    me = ran("mine_another_mine", caller)
    name = me.partition("#")[0]
    SHOPS[name] = give, jobs
    async with httpx.AsyncClient(base_url=str(request.base_url), trust_env=False) as client:
        await give_and_wait(me, give, jobs)
        (await client.get(f"/inner/{name}-one")).raise_for_status()
        await give_and_wait(me, give, jobs)
    jobs.put_nowait(None)


@app.get("/given/{way}/{name}")
async def given(way: str, name: str, request: Request):
    me, jobs = ran("given", name), asyncio.Queue()
    worker = asyncio.create_task(task_worker(me, jobs))
    await mine_another_mine(me, request, GIVES[way], jobs)
    await worker


@app.get("/tried_twice/{name}")
async def tried_twice(name: str, request: Request):
    me, jobs = ran("tried_twice", name), asyncio.Queue()
    worker = asyncio.create_task(worker_that_tries_twice(me, jobs))
    await mine_another_mine(me, request, directly, jobs)
    await worker


@app.get("/pool_of_threads/{name}")
async def pool_of_threads(name: str, request: Request):
    """The worker is a function given to a pool."""
    me, jobs = ran("pool_of_threads", name), queue.Queue()
    with ThreadPoolExecutor(1) as pool:
        worker = pool.submit(thread_worker, me, jobs)
        await mine_another_mine(me, request, directly, jobs)
        worker.result()


@app.get("/to_thread/{name}")
async def to_thread(name: str, request: Request):
    me, jobs = ran("to_thread", name), queue.Queue()
    await asyncio.gather(asyncio.to_thread(thread_worker, me, jobs), mine_another_mine(me, request, directly, jobs))


@app.get("/waiting_for_a_place/{name}")
async def waiting_for_a_place(name: str, request: Request):
    """The queue has one place: the job of the other request waits to enter it, then the last one of this request."""
    me, jobs = ran("waiting_for_a_place", name), asyncio.Queue(maxsize=1)
    SHOPS[name] = waits_to_put, jobs
    async with httpx.AsyncClient(base_url=str(request.base_url), trust_env=False) as client, asyncio.TaskGroup() as group:
        for place, work in enumerate((give_and_wait(me, waits_to_put, jobs), client.get(f"/inner/{name}-one"), give_and_wait(me, waits_to_put, jobs)), 1):
            group.create_task(work)
            while len(WAITING.get(jobs, ())) < place:
                await asyncio.sleep(0.001)
        for _ in range(3):  # the last one is in `jobs.put` now
            await asyncio.sleep(0)
        worker = group.create_task(task_worker(me, jobs))
        while not all(job.done.is_set() for job in WAITING[jobs]):
            await asyncio.sleep(0.001)
        await jobs.put(None)
        await worker


WAITING = {}


async def waits_to_put(caller, jobs, job):
    ran("waits_to_put", caller)
    WAITING.setdefault(jobs, []).append(job)
    await jobs.put(job)


async def takes_one_then_gives_one(caller, jobs, job):
    """This request does the job that waits, whoever gave it, then gives its own. All the items are the same number."""
    ran("takes_one_then_gives_one", caller)
    jobs.get_nowait()
    OWNERS[jobs] = job
    jobs.put_nowait(1)


OWNERS = {}


@app.get("/same_item_after_a_get/{name}")
async def same_item_after_a_get(name: str, request: Request):
    me, jobs = ran("same_item_after_a_get", name), asyncio.Queue()

    async def works_once(caller):
        mine = ran("same_item_after_a_get.<locals>.works_once", caller)
        await jobs.get()
        job = OWNERS[jobs]
        do_job(caller_of_a_job(mine, job.owner))
        job.done.set()

    SHOPS[name] = takes_one_then_gives_one, jobs
    jobs.put_nowait(1)
    async with httpx.AsyncClient(base_url=str(request.base_url), trust_env=False) as client:
        other = asyncio.create_task(client.get(f"/inner/{name}-one"))
        while jobs not in OWNERS:
            await asyncio.sleep(0.001)
        await asyncio.create_task(works_once(me))
        await other
    leaf(me)


async def takes_and_puts_back(caller, jobs, job):
    """Puts its job, takes it to change it, and puts it back."""
    ran("takes_and_puts_back", caller)
    jobs.put_nowait(job)
    assert jobs.get_nowait() is job
    job.tried = True
    jobs.put_nowait(job)


@app.get("/changed_in_the_queue/{name}")
async def changed_in_the_queue(name: str, request: Request):
    me, jobs = ran("changed_in_the_queue", name), asyncio.Queue()
    worker = asyncio.create_task(task_worker(me, jobs))
    await mine_another_mine(me, request, takes_and_puts_back, jobs)
    await worker


async def worker_that_puts_back(caller, jobs):
    """Leaves each job to the other worker: puts it back, and waits until it is done."""
    ran("worker_that_puts_back", caller)
    while job := await jobs.get():
        jobs.put_nowait(job)
        job.tried = True
        while not job.done.is_set():
            await asyncio.sleep(0.001)


async def worker_of_the_others(caller, jobs):
    """Waits for its turn: only takes jobs that were put back."""
    me = ran("worker_of_the_others", caller)
    while True:
        while not (jobs.qsize() and TO_DO[jobs].tried):
            await asyncio.sleep(0.001)
        if not (job := jobs.get_nowait()):
            return
        do_job(caller_of_a_job(me, job.owner))
        job.done.set()


TO_DO = {}


async def known_to_all(caller, jobs, job):
    ran("known_to_all", caller)
    TO_DO[jobs] = job
    jobs.put_nowait(job)


@app.get("/put_back_for_another_worker/{name}")
async def put_back_for_another_worker(name: str, request: Request):
    me, jobs = ran("put_back_for_another_worker", name), asyncio.Queue()
    first = asyncio.create_task(worker_that_puts_back(me, jobs))
    second = asyncio.create_task(worker_of_the_others(me, jobs))
    await mine_another_mine(me, request, known_to_all, jobs)
    jobs.put_nowait(None)
    await asyncio.gather(first, second)
