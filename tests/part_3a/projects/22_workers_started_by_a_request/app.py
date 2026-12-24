"""Workers started by the first request, that work for the next ones too. Nothing of the others may be put in the first."""
import asyncio
import queue
import threading

from fastapi import FastAPI
from openhood import openhood
from truth import caller_of_a_job, options, ran

app = FastAPI()
openhood(app, **options(__file__))
QUEUES, KEPT = {}, []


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


@app.get("/tasks/{how}/{size}/{name}")
async def tasks(how: str, size: int, name: str):
    """The first request starts `size` workers."""
    me = ran("tasks", name)
    if (how, size) not in QUEUES:
        jobs = QUEUES[how, size] = asyncio.Queue()
        KEPT.extend(asyncio.create_task(task_worker(me, jobs, how)) for _ in range(size))
    done = asyncio.Event()
    QUEUES[how, size].put_nowait((me, done))
    await done.wait()


LOCK = threading.Lock()


@app.get("/threads/{how}/{size}/{name}")
def threads(how: str, size: int, name: str):
    me = ran("threads", name)
    with LOCK:
        if ("threads", how, size) not in QUEUES:
            jobs = QUEUES["threads", how, size] = queue.Queue()
            for _ in range(size):
                threading.Thread(target=thread_worker, args=(me, jobs, how), daemon=True).start()
    done = threading.Event()
    QUEUES["threads", how, size].put((me, done))
    done.wait()


HELD = {}


@app.get("/holds_a_task/{how}/{name}")
async def holds_a_task(how: str, name: str):
    """The first request stays open until the job of the second one is done by its worker."""
    me = ran("holds_a_task", name)
    first = how not in HELD
    if first:
        HELD[how] = asyncio.Queue(), asyncio.Event()
        KEPT.append(asyncio.create_task(task_worker(me, HELD[how][0], how)))
    jobs, second_is_done = HELD[how]
    done = asyncio.Event()
    jobs.put_nowait((me, done))
    await done.wait()
    if first:
        leaf(me)
        await second_is_done.wait()
        leaf(me)
    second_is_done.set()


@app.get("/holds_a_thread/{how}/{name}")
def holds_a_thread(how: str, name: str):
    me = ran("holds_a_thread", name)
    first = ("thread", how) not in HELD
    if first:
        HELD["thread", how] = queue.Queue(), threading.Event()
        threading.Thread(target=thread_worker, args=(me, HELD["thread", how][0], how), daemon=True).start()
    jobs, second_is_done = HELD["thread", how]
    done = threading.Event()
    jobs.put((me, done))
    done.wait()
    if first:
        leaf(me)
        second_is_done.wait()
        leaf(me)
    second_is_done.set()


SHARED = {}


async def compute(caller, second_came):
    me = ran("compute", caller)
    leaf(me)
    await second_came.wait()
    return leaf(me)


@app.get("/computed_once/{name}")
async def computed_once(name: str):
    """The first request starts the work, the second one only waits for the same result."""
    me = ran("computed_once", name)
    if not SHARED:
        SHARED["came"] = asyncio.Event()
        SHARED["task"] = asyncio.create_task(compute(me, SHARED["came"]))
    else:
        SHARED["came"].set()
    result = await SHARED["task"]
    leaf(me)
    return result
