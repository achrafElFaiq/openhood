"""Another request puts something in the queue, but it is not a job: a connection given back, an answer, some news.

The one who takes it goes on with its own work: nothing may be missing, and everything is its own."""
import asyncio
import contextlib
import queue
import threading
from typing import Annotated

import httpx
from fastapi import Depends, FastAPI, Request
from fastapi.responses import StreamingResponse
from openhood import openhood
from truth import options, ran

QUESTIONS = asyncio.Queue()


async def answers_questions(caller):
    """Works for all the requests, and gives each answer in the queue of the one who asked."""
    ran("answers_questions", caller)
    while True:
        question, answers = await QUESTIONS.get()
        answers.put_nowait(question)


@contextlib.asynccontextmanager
async def lifespan(app):
    task = asyncio.create_task(answers_questions("startup"))
    yield
    task.cancel()


app = FastAPI(lifespan=lifespan)
openhood(app, **options(__file__))
POOLS = {}


class Connection:
    pass


def leaf(caller):
    return ran("leaf", caller)


@app.get("/inner/{name}")
async def inner(name: str):
    """Another request: takes what is in the queue, if there is something, and puts it back."""
    me = ran("inner", name)
    pool = POOLS[name.rpartition("-")[0]]
    pool.put_nowait(("news" if name.startswith("news") else Connection()) if pool.empty() else pool.get_nowait())
    leaf(me)


client_of = lambda request: httpx.AsyncClient(base_url=str(request.base_url), trust_env=False)  # noqa: E731


async def queries(caller, pool, ready, taken):
    """Three queries, each one with the connection that another request gave back a moment ago."""
    me = ran("queries", caller)
    for _ in range(3):
        await ready.wait()
        ready.clear()
        connection = await pool.get()
        leaf(me)
        pool.put_nowait(connection)
        taken.set()


@app.get("/pool_in_a_task/{name}")
async def pool_in_a_task(name: str, request: Request):
    me = ran("pool_in_a_task", name)
    pool = POOLS[name] = asyncio.LifoQueue()
    pool.put_nowait(Connection())
    ready, taken = asyncio.Event(), asyncio.Event()
    task = asyncio.create_task(queries(me, pool, ready, taken))
    async with client_of(request) as client:
        for number in ("one", "two", "three"):
            await client.get(f"/inner/{name}-{number}")
            ready.set()
            await taken.wait()
            taken.clear()
    await task
    leaf(me)


@app.get("/pool_in_the_route/{name}")
async def pool_in_the_route(name: str, request: Request):
    me = ran("pool_in_the_route", name)
    pool = POOLS[name] = asyncio.Queue()
    pool.put_nowait(Connection())
    async with client_of(request) as client:
        for number in ("one", "two", "three"):
            await client.get(f"/inner/{name}-{number}")
            connection = await pool.get()
            leaf(me)
            pool.put_nowait(connection)


def sync_queries(caller, pool, ready, taken):
    me = ran("sync_queries", caller)
    for _ in range(3):
        ready.wait()
        ready.clear()
        connection = pool.get()
        leaf(me)
        pool.put(connection)
        taken.set()


@app.get("/pool_in_a_thread/{name}")
def pool_in_a_thread(name: str, request: Request):
    me = ran("pool_in_a_thread", name)
    pool = POOLS[name] = queue.Queue()
    pool.put(Connection())
    ready, taken = threading.Event(), threading.Event()
    thread = threading.Thread(target=sync_queries, args=(me, pool, ready, taken))
    thread.start()
    with httpx.Client(base_url=str(request.base_url), trust_env=False) as client:
        for number in ("one", "two", "three"):
            client.get(f"/inner/{name}-{number}")
            ready.set()
            taken.wait()
            taken.clear()
    thread.join()
    leaf(me)


@app.get("/pool_in_a_def/{name}")
def pool_in_a_def(name: str, request: Request):
    """The route takes the connection itself, in its thread of the framework."""
    me = ran("pool_in_a_def", name)
    pool = POOLS[name] = queue.LifoQueue()
    pool.put(Connection())
    with httpx.Client(base_url=str(request.base_url), trust_env=False) as client:
        for number in ("one", "two", "three"):
            client.get(f"/inner/{name}-{number}")
            connection = pool.get()
            leaf(me)
            pool.put(connection)


class Lazy:
    def __init__(self, caller):
        ran("Lazy.__init__", caller)


@app.get("/created_when_needed/{name}")
async def created_when_needed(name: str, request: Request):
    """The pool is full of empty places: a connection is created by the first who takes one."""
    me = ran("created_when_needed", name)
    pool = POOLS[name] = asyncio.LifoQueue()
    for _ in range(3):
        pool.put_nowait([])

    async def query(caller):
        mine = ran("created_when_needed.<locals>.query", caller)
        for _ in range(2):
            connection = await pool.get() or Lazy(mine)
            leaf(mine)
            pool.put_nowait(connection)

    async with client_of(request) as client:
        await client.get(f"/inner/{name}-one")
        await asyncio.create_task(query(me))
        await client.get(f"/inner/{name}-two")
        await client.get(f"/inner/{name}-three")
        await asyncio.create_task(query(me))


async def connection_of(name: str, request: Request):
    me = ran("connection_of", name)
    pool = POOLS[name] = asyncio.Queue()
    pool.put_nowait(Connection())
    async with client_of(request) as client:
        for number in ("one", "two", "three"):
            await client.get(f"/inner/{name}-{number}")
    connection = await pool.get()
    leaf(me)
    yield connection
    leaf(me)
    pool.put_nowait(connection)
    leaf(me)


@app.get("/pool_in_a_dependency/{name}")
async def pool_in_a_dependency(name: str, connection: Annotated[Connection, Depends(connection_of)]):
    leaf(ran("pool_in_a_dependency", name))


def sync_connection_of(name: str, request: Request):
    me = ran("sync_connection_of", name)
    pool = POOLS[name] = queue.Queue()
    pool.put(Connection())
    with httpx.Client(base_url=str(request.base_url), trust_env=False) as client:
        for number in ("one", "two", "three"):
            client.get(f"/inner/{name}-{number}")
    connection = pool.get()
    leaf(me)
    yield connection
    leaf(me)
    pool.put(connection)
    leaf(me)


@app.get("/pool_in_a_sync_dependency/{name}")
def pool_in_a_sync_dependency(name: str, connection: Annotated[Connection, Depends(sync_connection_of)]):
    leaf(ran("pool_in_a_sync_dependency", name))


async def asks(caller, times):
    me = ran("asks", caller)
    answers = asyncio.Queue()
    for number in range(times):
        QUESTIONS.put_nowait((number, answers))
        await answers.get()
        leaf(me)


@app.get("/question_and_answer/{name}")
async def question_and_answer(name: str):
    """Asked in two tasks. The one who answers was started with the app."""
    me = ran("question_and_answer", name)
    await asyncio.gather(asks(me, 2), asks(me, 2))
    leaf(me)


async def news(name, request):
    me = ran("news", name)
    mine = POOLS[name] = asyncio.Queue()
    async with client_of(request) as client:
        for number in ("one", "two", "three"):
            await client.get(f"/inner/{name}-{number}")
            yield await mine.get() + leaf(me)


@app.get("/news_in_a_stream/{name}")
async def news_in_a_stream(name: str, request: Request):
    ran("news_in_a_stream", name)
    return StreamingResponse(news(name, request))


async def numbers(caller, results, count):
    me = ran("numbers", caller)
    for number in range(count):
        await results.put(number)
        leaf(me)
    await results.put(None)


@app.get("/stream_fed_by_a_task/{name}")
async def stream_fed_by_a_task(name: str):
    """The queue has one place: the task and the generator wait for each other."""
    me = ran("stream_fed_by_a_task", name)
    results = asyncio.Queue(maxsize=1)
    task = asyncio.create_task(numbers(me, results, 5))

    async def parts():
        mine = ran("stream_fed_by_a_task.<locals>.parts", name)
        while (number := await results.get()) is not None:
            yield f"{number}"
            leaf(mine)
        await task
    return StreamingResponse(parts())


@app.get("/created_by_another/{where}/{name}")
async def created_by_another(where: str, name: str, request: Request):
    """The pool was empty: the other request created the connection, and gives it back for the first time."""
    me = ran("created_by_another", name)
    accepted = "" if where == "route" else "?"  # a new connection looks like a job: what follows may be absent
    pool = POOLS[name] = queue.Queue() if where == "thread" else asyncio.Queue()

    async def query(caller):
        mine = ran("created_by_another.<locals>.query", caller)
        connection = await pool.get()
        leaf(mine + accepted)
        pool.put_nowait(connection)
        leaf(mine + accepted)

    def sync_query(caller):
        mine = ran("created_by_another.<locals>.sync_query", caller)
        connection = pool.get()
        leaf(mine + accepted)
        pool.put_nowait(connection)
        leaf(mine + accepted)

    async with client_of(request) as client:
        await client.get(f"/inner/{name}-one")
    if where == "thread":
        await asyncio.to_thread(sync_query, me)
    elif where == "task":
        await asyncio.create_task(query(me))
    else:
        await query(me)
    leaf(me)


@app.get("/asks_the_worker_of_another/{name}")
async def asks_the_worker_of_another(name: str, request: Request):
    """The answers come from a worker started by another request."""
    me = ran("asks_the_worker_of_another", name)
    async with client_of(request) as client:
        await client.get(f"/starts_a_worker/{name}-one")

    async def asks(caller):
        mine, answers = ran("asks_the_worker_of_another.<locals>.asks", caller), asyncio.Queue()
        for number in range(2):
            POOLS[f"{name}-one"].put_nowait((number, answers))
            await answers.get()
            leaf(mine)

    await asyncio.create_task(asks(me))
    leaf(me)
    POOLS[f"{name}-one"].put_nowait(None)


@app.get("/starts_a_worker/{name}")
async def starts_a_worker(name: str):
    ran("starts_a_worker", name)
    questions = POOLS[name] = asyncio.Queue()

    async def answers_all():
        while question := await questions.get():
            question[1].put_nowait(question[0])
    POOLS[f"{name} worker"] = asyncio.create_task(answers_all())


@app.get("/created_and_used_by_others/{name}")
async def created_and_used_by_others(name: str, request: Request):
    """One request creates the connection, two others take it and give it back, then comes the task of this one."""
    me = ran("created_and_used_by_others", name)
    pool = POOLS[name] = asyncio.Queue()

    async def query(caller):
        mine = ran("created_and_used_by_others.<locals>.query", caller)
        for _ in range(2):
            connection = await pool.get()
            leaf(mine)
            pool.put_nowait(connection)
            leaf(mine)

    async with client_of(request) as client:
        for number in ("one", "two", "three"):
            await client.get(f"/inner/{name}-{number}")
    await asyncio.create_task(query(me))
    leaf(me)
