"""A function given to a pool does one job of another request, and ends. What the same thread does next is ordinary work."""
import asyncio
import contextvars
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
client_of = lambda request: httpx.AsyncClient(base_url=str(request.base_url), trust_env=False)  # noqa: E731


def leaf(caller):
    return ran("leaf", caller)


def do_job(caller):
    leaf(ran("do_job", caller))


async def async_job(caller):
    me = ran("async_job", caller)
    await asyncio.sleep(0)
    leaf(me)


def one_job(caller, jobs):
    me, job = ran("one_job", caller), jobs.get()
    do_job(caller_of_a_job(me, job.owner))
    job.done.set()


@app.get("/inner/{name}")
async def inner(name: str):
    """`-one` gives a job, `-two` gives ordinary work to the thread."""
    me, shop = ran("inner", name), SHOPS[name.rpartition("-")[0]]
    if name.endswith("-two"):
        return await asyncio.get_running_loop().run_in_executor(shop.pool, do_job, me)
    job = SimpleNamespace(owner=me, done=threading.Event())
    shop.jobs.put(job)
    while not job.done.is_set():
        await asyncio.sleep(0.001)


async def job_of_another(caller, name, request, pool):
    """The only thread of the pool does a job of another request, and is free again."""
    me = ran("job_of_another", caller)
    shop = SHOPS[name] = SimpleNamespace(pool=pool, jobs=queue.Queue())
    worker = asyncio.get_running_loop().run_in_executor(pool, one_job, me, shop.jobs)
    async with client_of(request) as client:
        (await client.get(f"/inner/{name}-one")).raise_for_status()
    await worker


@app.get("/submit/{name}")
async def submit(name: str, request: Request):
    me = ran("submit", name)
    with ThreadPoolExecutor(1) as pool:
        await job_of_another(me, name, request, pool)
        for _ in range(3):
            pool.submit(do_job, me).result()


@app.get("/run_in_executor/{name}")
async def run_in_executor(name: str, request: Request):
    me = ran("run_in_executor", name)
    with ThreadPoolExecutor(1) as pool:
        await job_of_another(me, name, request, pool)
        await asyncio.get_running_loop().run_in_executor(pool, do_job, me)


@app.get("/with_its_context/{name}")
async def with_its_context(name: str, request: Request):
    me = ran("with_its_context", name)
    with ThreadPoolExecutor(1) as pool:
        await job_of_another(me, name, request, pool)
        pool.submit(contextvars.copy_context().run, do_job, me).result()


@app.get("/a_third_request/{name}")
async def a_third_request(name: str, request: Request):
    me = ran("a_third_request", name)
    with ThreadPoolExecutor(1) as pool:
        await job_of_another(me, name, request, pool)
        async with client_of(request) as client:
            (await client.get(f"/inner/{name}-two")).raise_for_status()


@app.get("/another_loop/{name}")
async def another_loop(name: str, request: Request):
    me = ran("another_loop", name)
    with ThreadPoolExecutor(1) as pool:
        await job_of_another(me, name, request, pool)
        pool.submit(lambda: asyncio.run(async_job(me))).result()
