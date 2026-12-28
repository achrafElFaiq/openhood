"""The same with async generators."""
import asyncio
import contextlib

from fastapi import FastAPI
from openhood import openhood
from truth import options, ran

app = FastAPI()
openhood(app, **options(__file__))


async def leaf(caller):
    return ran("leaf", caller)


async def numbers(caller, count=3):
    me = ran("numbers", caller)
    for _ in range(count):
        await asyncio.sleep(0)
        yield await leaf(me)


async def guarded(caller, fails):
    me = ran("guarded", caller, fails=fails)
    try:
        while True:
            yield me
    finally:
        await leaf(me)


@app.get("/all_items/{name}")
async def all_items(name: str):
    me = ran("all_items", name)
    return [item async for item in numbers(me, 50)]


@app.get("/never_started/{name}")
async def never_started(name: str):
    me = ran("never_started", name)
    await numbers(me).aclose()
    return await leaf(me)


@app.get("/closed/{name}")
async def closed(name: str):
    me = ran("closed", name)
    async with contextlib.aclosing(guarded(me, fails=None)) as items:
        await anext(items)
    return await leaf(me)


@app.get("/thrown_into/{name}")
async def thrown_into(name: str):
    me = ran("thrown_into", name)
    items = guarded(me, fails=True)
    await anext(items)
    with contextlib.suppress(KeyError):
        await items.athrow(KeyError("planned"))
    return await leaf(me)


async def adder(caller):
    me = ran("adder", caller)
    total = 0
    while (number := (yield total)) is not None:
        await leaf(me)
        total += number


@app.get("/sent_to/{name}")
async def sent_to(name: str):
    items = adder(ran("sent_to", name))
    answers = [await anext(items), await items.asend(2), await items.asend(3)]
    with contextlib.suppress(StopAsyncIteration):
        await items.asend(None)
    return answers


@app.get("/thrown_away/{name}")
async def thrown_away(name: str):
    """The event loop closes it, in a task of its own: the end of `guarded` still belongs to `guarded`."""
    me = ran("thrown_away", name)
    closed = asyncio.Event()

    async def abandoned(caller):
        mine = ran("thrown_away.<locals>.abandoned", caller, fails=None)
        try:
            yield mine
        finally:
            await leaf(mine)
            closed.set()

    await anext(abandoned(me))
    await closed.wait()
    return await leaf(me)


async def consume(caller, items, starter):
    me = ran("consume", caller)
    starter.append(me)
    return [item async for item in items]


async def late(starter):
    me = ran("late", starter[0])
    yield await leaf(me)


@app.get("/created_here_started_in_a_task/{name}")
async def created_here_started_in_a_task(name: str):
    me = ran("created_here_started_in_a_task", name)
    starter = []
    return await asyncio.create_task(consume(me, late(starter), starter))


@contextlib.asynccontextmanager
async def opened(caller, fails=False):
    me = ran("opened", caller, fails=fails)
    try:
        yield me
    finally:
        await leaf(me)


@app.get("/context_managers/{name}")
async def context_managers(name: str):
    me = ran("context_managers", name)
    with contextlib.suppress(ValueError):
        async with opened(me, fails=True), opened(me, fails=True):
            await leaf(me)
            async with opened(me, fails=True):
                raise ValueError("planned")
    return me
