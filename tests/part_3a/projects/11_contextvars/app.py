"""The app uses contextvars itself, and even runs functions in an empty context."""
import asyncio
import contextvars
import threading

from fastapi import FastAPI
from openhood import openhood
from truth import options, ran

app = FastAPI()
openhood(app, **options(__file__))
USER = contextvars.ContextVar("USER", default="nobody")


def leaf(caller):
    ran("leaf", caller)
    return USER.get()


def become(caller, user):
    me = ran("become", caller)
    USER.set(user)
    return leaf(me)


async def async_become(caller, user):
    me = ran("async_become", caller)
    USER.set(user)
    await asyncio.sleep(0)
    return leaf(me)


@app.get("/own_variable/{name}")
async def own_variable(name: str):
    me = ran("own_variable", name)
    token = USER.set("route")
    seen = [leaf(me), *await asyncio.gather(async_become(me, "first"), async_become(me, "second")), leaf(me)]
    USER.reset(token)
    return [*seen, leaf(me)]


@app.get("/copied_context/{name}")
async def copied_context(name: str):
    me = ran("copied_context", name)
    context = contextvars.copy_context()
    return [context.run(become, me, "inside"), leaf(me), context.run(leaf, me)]


@app.get("/empty_context/{name}")
async def empty_context(name: str):
    """Nothing of the request is in the context, but the route is still the function above."""
    me = ran("empty_context", name)
    return [contextvars.Context().run(become, me, "inside"), leaf(me)]


@app.get("/task_in_an_empty_context/{name}")
async def task_in_an_empty_context(name: str):
    me = ran("task_in_an_empty_context", name)
    return [await asyncio.create_task(async_become(me, "inside"), context=contextvars.Context()), leaf(me)]


@app.get("/thread_with_a_copied_context/{name}")
def thread_with_a_copied_context(name: str):
    me = ran("thread_with_a_copied_context", name)
    for context in (contextvars.copy_context(), contextvars.Context()):
        thread = threading.Thread(target=context.run, args=(become, me, "inside"))
        thread.start()
        thread.join()
    return leaf(me)


OLD = {}


def keep_context(caller, name):
    ran("keep_context", caller)
    OLD[name] = contextvars.copy_context()


@app.get("/keeps_its_context/{name}")
async def keeps_its_context(name: str):
    keep_context(ran("keeps_its_context", name), name)


@app.get("/uses_an_old_context/{name}/{old}")
async def uses_an_old_context(name: str, old: str):
    """The context of another request, finished: what runs in it is caused by this one."""
    me = ran("uses_an_old_context", name)
    context = OLD.pop(old)
    return [context.run(become, me, "inside"), await asyncio.create_task(async_become(me, "task"), context=context), leaf(me)]
