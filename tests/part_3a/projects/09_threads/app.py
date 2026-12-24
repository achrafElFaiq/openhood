"""Threads: the caller is the function that gave the work to the thread."""
import asyncio
import threading
from concurrent.futures import ThreadPoolExecutor

import anyio.to_thread
from fastapi import FastAPI
from openhood import openhood
from truth import options, ran

app = FastAPI()
openhood(app, **options(__file__))
SHARED = ThreadPoolExecutor(3)  # its threads are created by the first requests, and work for all of them


def leaf(caller):
    return ran("leaf", caller)


def work(caller):
    me = ran("work", caller)
    return leaf(me)


def broken(caller):
    ran("broken", caller, fails=True)
    raise ValueError("planned")


async def async_work(caller):
    me = ran("async_work", caller)
    await asyncio.sleep(0)
    return leaf(me)


@app.get("/to_thread/{name}")
async def to_thread(name: str):
    me = ran("to_thread", name)
    return [await asyncio.to_thread(work, me), await anyio.to_thread.run_sync(work, me), leaf(me)]


@app.get("/run_in_executor/{name}")
async def run_in_executor(name: str):
    me = ran("run_in_executor", name)
    loop = asyncio.get_running_loop()
    return [await loop.run_in_executor(None, work, me), await loop.run_in_executor(SHARED, work, me)]


@app.get("/submit/{name}")
def submit(name: str):
    me = ran("submit", name)
    with ThreadPoolExecutor(1) as pool:
        futures = [pool.submit(work, me) for _ in range(3)]
        results = [future.result() for future in futures]
        return [*results, str(pool.submit(broken, me).exception())]


@app.get("/submit_to_the_shared_pool/{name}")
def submit_to_the_shared_pool(name: str):
    me = ran("submit_to_the_shared_pool", name)
    return [SHARED.submit(work, me).result() for _ in range(5)]


def submits(caller):
    me = ran("submits", caller)
    return SHARED.submit(work, me).result()


@app.get("/map/{name}")
def map_(name: str):
    """At the same time, in several threads."""
    me = ran("map_", name)
    submits(me)
    return len(list(SHARED.map(work, [me] * 8)))


def prepare(caller):
    ran("prepare", caller)


@app.get("/pool_with_an_initializer/{name}")
def pool_with_an_initializer(name: str):
    me = ran("pool_with_an_initializer", name)
    with ThreadPoolExecutor(1, initializer=prepare, initargs=(me,)) as pool:
        return pool.submit(work, me).result()


@app.get("/raw_thread/{name}")
def raw_thread(name: str):
    me = ran("raw_thread", name)
    for _ in range(2):
        thread = threading.Thread(target=work, args=(me,))
        thread.start()
        thread.join()
    timer = threading.Timer(0, work, (me,))
    timer.start()
    timer.join()
    return leaf(me)


def starts_a_thread(caller, depth):
    me = ran("starts_a_thread", caller)
    thread = threading.Thread(target=starts_a_thread if depth else work, args=(me, depth - 1) if depth else (me,))
    thread.start()
    thread.join()


@app.get("/thread_starting_threads/{name}")
def thread_starting_threads(name: str):
    starts_a_thread(ran("thread_starting_threads", name), 4)


class Robot(threading.Thread):
    def __init__(self, caller):
        ran("Robot.__init__", caller)
        super().__init__()
        self.caller = caller

    def run(self):
        work(ran("Robot.run", self.caller))


@app.get("/thread_class/{name}")
def thread_class(name: str):
    robot = Robot(ran("thread_class", name))
    robot.start()
    robot.join()


@app.get("/thread_started_elsewhere/{name}")
def thread_started_elsewhere(name: str):
    """The thread is made by the route and started by `start`: that one gave the work to it."""
    me = ran("thread_started_elsewhere", name)
    starter = []
    thread = threading.Thread(target=lambda: work(starter[0]))
    starts_it(me, thread, starter)
    thread.join()


def starts_it(caller, thread, starter):
    starter.append(ran("starts_it", caller))
    thread.start()


def loop_in_a_thread(caller):
    me = ran("loop_in_a_thread", caller)
    return asyncio.run(async_work(me))


@app.get("/another_event_loop/{name}")
def another_event_loop(name: str):
    me = ran("another_event_loop", name)
    asyncio.run(async_work(me))
    thread = threading.Thread(target=loop_in_a_thread, args=(me,))
    thread.start()
    thread.join()
    direct = threading.Thread(target=lambda: asyncio.run(async_work(me)))
    direct.start()
    direct.join()


def back_to_the_loop(caller, loop):
    me = ran("back_to_the_loop", caller)
    return asyncio.run_coroutine_threadsafe(async_work(me), loop).result()


@app.get("/thread_giving_work_to_the_loop/{name}")
async def thread_giving_work_to_the_loop(name: str):
    me = ran("thread_giving_work_to_the_loop", name)
    return await asyncio.to_thread(back_to_the_loop, me, asyncio.get_running_loop())


def takes_turns(caller, mine, other):
    me = ran("takes_turns", caller)
    for _ in range(3):
        mine.acquire()
        leaf(me)
        other.release()


@app.get("/threads_taking_turns/{name}")
def threads_taking_turns(name: str):
    """Two threads, one after the other at each step: each leaf must go to its own thread."""
    me = ran("threads_taking_turns", name)
    first, second = threading.Semaphore(0), threading.Semaphore(0)
    threads = [threading.Thread(target=takes_turns, args=(me, *pair)) for pair in ((first, second), (second, first))]
    for thread in threads:
        thread.start()
    first.release()
    for thread in threads:
        thread.join()


def items(caller):
    me = ran("items", caller)
    for _ in range(3):
        yield leaf(me)


@app.get("/generator_moving_between_threads/{name}")
async def generator_moving_between_threads(name: str):
    me = ran("generator_moving_between_threads", name)
    moving = items(me)
    return [await asyncio.to_thread(next, moving), next(moving), await asyncio.to_thread(next, moving)]
