"""A worker started by a request takes its jobs in other ways than `job = await jobs.get()`.

Each time: one job of the first request, one of another request, one of the first again."""
import asyncio
import queue
import threading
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


async def with_wait_for(caller, jobs):
    me = ran("with_wait_for", caller)
    while job := await asyncio.wait_for(jobs.get(), 30):
        do_job(caller_of_a_job(me, job.owner))
        job.done.set()


async def with_impatience(caller, jobs):
    """Stops waiting and tries again, as often as needed."""
    me = ran("with_impatience", caller)
    while True:
        try:
            job = await asyncio.wait_for(jobs.get(), 0.001)
        except TimeoutError:
            continue
        if not job:
            return
        do_job(caller_of_a_job(me, job.owner))
        job.done.set()


async def without_waiting(caller, jobs):
    me = ran("without_waiting", caller)
    while True:
        try:
            job = jobs.get_nowait()
        except asyncio.QueueEmpty:
            await asyncio.sleep(0.001)
            continue
        if not job:
            return
        do_job(caller_of_a_job(me, job.owner))
        job.done.set()


async def in_a_task_for_get(caller, jobs):
    """Waits for a job or for the end, whichever comes first: `get` runs in a task of its own."""
    me = ran("in_a_task_for_get", caller)
    never = asyncio.create_task(asyncio.Event().wait())
    while True:
        getting = asyncio.create_task(jobs.get())
        await asyncio.wait([getting, never], return_when=asyncio.FIRST_COMPLETED)
        job = getting.result()
        if not job:
            never.cancel()
            return
        do_job(caller_of_a_job(me, job.owner))
        job.done.set()


async def in_a_thread_for_get(caller, jobs):
    """A task that waits for a queue.Queue without blocking the event loop."""
    me = ran("in_a_thread_for_get", caller)
    while job := await asyncio.to_thread(jobs.get):
        do_job(caller_of_a_job(me, job.owner))
        job.done.set()


async def take(caller, jobs):
    ran("take", caller, may_miss=True)
    return await jobs.get()


async def with_a_function(caller, jobs):
    me = ran("with_a_function", caller)
    while job := await take(me, jobs):
        do_job(caller_of_a_job(me, job.owner))
        job.done.set()


async def all_jobs(caller, jobs):
    ran("all_jobs", caller)
    while job := await jobs.get():
        yield job


async def with_a_generator(caller, jobs):
    me = ran("with_a_generator", caller)
    async for job in all_jobs(me, jobs):
        do_job(caller_of_a_job(me, job.owner))
        job.done.set()


async def one_job(caller, job):
    me = ran("one_job", caller)
    await asyncio.sleep(0)
    do_job(me)
    job.done.set()


async def a_task_for_each_job(caller, jobs):
    me = ran("a_task_for_each_job", caller)
    async with asyncio.TaskGroup() as group:
        while job := await jobs.get():
            group.create_task(one_job(caller_of_a_job(me, job.owner), job))


async def second_worker(caller, jobs):
    me = ran("second_worker", caller)
    while job := await jobs.get():
        do_job(caller_of_a_job(me, job.owner))
        job.done.set()


async def through_a_second_queue(caller, jobs):
    """Gives the jobs to a worker of its own."""
    me = ran("through_a_second_queue", caller)
    inside = asyncio.Queue(maxsize=1)
    second = asyncio.create_task(second_worker(me, inside))
    while job := await jobs.get():
        await inside.put(job)
    await inside.put(None)
    await second


def with_iter(caller, jobs):
    me = ran("with_iter", caller)
    for job in iter(jobs.get, None):
        do_job(caller_of_a_job(me, job.owner))
        job.done.set()


def with_join(caller, jobs):
    me = ran("with_join", caller)
    while job := jobs.get(timeout=30):
        do_job(caller_of_a_job(me, job.owner))
        job.done.set()
        jobs.task_done()


def polling(caller, jobs):
    me = ran("polling", caller)
    while True:
        try:
            job = jobs.get(timeout=0.001)
        except queue.Empty:
            continue
        if not job:
            return
        do_job(caller_of_a_job(me, job.owner))
        job.done.set()


TASKS = [with_wait_for, with_impatience, without_waiting, in_a_task_for_get, in_a_thread_for_get, with_a_function, with_a_generator,
         a_task_for_each_job, through_a_second_queue]
THREADS = [with_iter, with_join, polling]


async def give_and_wait(caller, jobs):
    me = ran("give_and_wait", caller)
    job = SimpleNamespace(owner=me, done=threading.Event())
    jobs.put_nowait(job)
    while not job.done.is_set():
        await asyncio.sleep(0.001)


@app.get("/inner/{name}")
async def inner(name: str):
    me, base = ran("inner", name), name.rpartition("-")[0]
    await (give_a_slot(me, base) if base.startswith("slots") else give_and_wait(me, SHOPS[base]))


@app.get("/worker/{way}/{name}")
async def worker(way: str, name: str, request: Request):
    me = ran("worker", name)
    function = next(f for f in TASKS + THREADS if f.__name__ == way)
    jobs = SHOPS[name] = queue.Queue() if function in THREADS or function is in_a_thread_for_get else asyncio.Queue()
    if function in TASKS:
        working = asyncio.create_task(function(me, jobs))
    else:
        working = threading.Thread(target=function, args=(me, jobs))
        working.start()
    await give_and_wait(me, jobs)
    async with httpx.AsyncClient(base_url=str(request.base_url), trust_env=False) as client:
        (await client.get(f"/inner/{name}-one")).raise_for_status()
    await give_and_wait(me, jobs)
    jobs.put_nowait(None)
    await (working if function in TASKS else asyncio.to_thread(working.join))
    leaf(me)


@app.get("/one_job_only/{name}")
async def one_job_only(name: str, request: Request):
    """The first worker takes the job of the other request and ends; the second one takes the job of this one."""
    me = ran("one_job_only", name)
    jobs = SHOPS[name] = asyncio.Queue()

    async def takes_one(caller):
        mine = ran("one_job_only.<locals>.takes_one", caller)
        job = await jobs.get()
        do_job(caller_of_a_job(mine, job.owner))
        job.done.set()

    first = asyncio.create_task(takes_one(me))
    async with httpx.AsyncClient(base_url=str(request.base_url), trust_env=False) as client:
        (await client.get(f"/inner/{name}-one")).raise_for_status()
    second = asyncio.create_task(takes_one(me))
    await give_and_wait(me, jobs)
    await asyncio.gather(first, second)
    leaf(me)


@app.get("/several_then_work/{order}/{name}")
async def several_then_work(order: str, name: str, request: Request):
    """Takes all the jobs first, and works afterwards."""
    me = ran("several_then_work", name)
    jobs = SHOPS[name] = asyncio.Queue()

    async def takes_all(caller):
        mine = ran("several_then_work.<locals>.takes_all", caller)
        taken = [await jobs.get() for _ in order]
        for job in taken:
            do_job(caller_of_a_job(mine, job.owner).rstrip("?") + "?")  # nobody can tell which job it does: all may be absent
            job.done.set()

    async with httpx.AsyncClient(base_url=str(request.base_url), trust_env=False) as client, asyncio.TaskGroup() as group:
        for place, who in enumerate(order, 1):
            group.create_task(give_and_wait(me, jobs) if who == "m" else client.get(f"/inner/{name}-one"))
            while jobs.qsize() < place:
                await asyncio.sleep(0.001)
        group.create_task(takes_all(me))
    leaf(me)


OWNERS = {}


async def give_a_slot(caller, base):
    """The free places are kept in a queue: the job is the number of a place, or an object that goes round."""
    me = ran("give_a_slot", caller)
    free, jobs = SHOPS[base]
    slot, done = await free.get(), asyncio.Event()
    OWNERS[base] = me, done
    jobs.put_nowait(slot)
    await done.wait()


@app.get("/slots/{kind}/{name}")
async def slots(kind: str, name: str, request: Request):
    """The one who gives the job took the same item from another queue just before."""
    me = ran("slots", name)
    free, jobs = SHOPS[name] = asyncio.Queue(), asyncio.Queue()
    free.put_nowait(1 if kind == "number" else SimpleNamespace(place=1))

    async def fills(caller):
        mine = ran("slots.<locals>.fills", caller)
        while slot := await jobs.get():
            owner, done = OWNERS[name]
            do_job(caller_of_a_job(mine, owner))
            free.put_nowait(slot)
            done.set()

    working = asyncio.create_task(fills(me))
    await give_a_slot(me, name)
    async with httpx.AsyncClient(base_url=str(request.base_url), trust_env=False) as client:
        (await client.get(f"/inner/{name}-one")).raise_for_status()
    await give_a_slot(me, name)
    jobs.put_nowait(None)
    await working
    leaf(me)
