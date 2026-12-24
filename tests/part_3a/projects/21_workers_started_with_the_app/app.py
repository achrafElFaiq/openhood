"""Workers started with the app, before any request: nothing of them belongs to a request but the jobs, which may be absent."""
import asyncio
import contextlib
import queue
import threading

from fastapi import FastAPI
from openhood import openhood
from truth import caller_of_a_job, options, ran

TASK_JOBS, THREAD_JOBS = {}, {}


@contextlib.asynccontextmanager
async def lifespan(app):
    """Three workers for each way of working."""
    tasks = []
    for how in ("direct", "task", "thread"):
        TASK_JOBS[how] = asyncio.Queue()
        tasks += [asyncio.create_task(task_worker("startup", TASK_JOBS[how], how)) for _ in range(3)]
    for how in ("direct", "thread"):
        THREAD_JOBS[how] = queue.Queue()
        for _ in range(3):
            threading.Thread(target=thread_worker, args=("startup", THREAD_JOBS[how], how), daemon=True).start()
    yield
    for task in tasks:
        task.cancel()


app = FastAPI(lifespan=lifespan)
openhood(app, **options(__file__))


def leaf(caller):
    return ran("leaf", caller)


def do_job(caller):
    leaf(ran("do_job", caller))


async def async_job(caller):
    me = ran("async_job", caller)
    await asyncio.sleep(0)
    leaf(me)


async def in_a_task(caller):
    await asyncio.create_task(async_job(ran("in_a_task", caller)))


async def in_a_thread(caller):
    await asyncio.to_thread(do_job, ran("in_a_thread", caller))


def in_a_raw_thread(caller):
    thread = threading.Thread(target=do_job, args=(ran("in_a_raw_thread", caller),))
    thread.start()
    thread.join()


async def task_worker(caller, jobs, how):
    """Works for whoever puts a job in the queue, for ever."""
    me = ran("task_worker", caller)
    while True:
        job, done = await jobs.get()
        await {"direct": async_job, "task": in_a_task, "thread": in_a_thread}[how](caller_of_a_job(me, job))
        done.set()


def thread_worker(caller, jobs, how):
    me = ran("thread_worker", caller)
    while True:
        job, done = jobs.get()
        {"direct": do_job, "thread": in_a_raw_thread}[how](caller_of_a_job(me, job))
        done.set()


@app.get("/tasks/{how}/{name}")
async def tasks(how: str, name: str):
    me = ran("tasks", name)
    done = asyncio.Event()
    TASK_JOBS[how].put_nowait((me, done))
    await done.wait()


@app.get("/threads/{how}/{name}")
def threads(how: str, name: str):
    me = ran("threads", name)
    done = threading.Event()
    THREAD_JOBS[how].put((me, done))
    done.wait()
