"""Nothing is kept alive once the request is saved. Python says itself when each object is destroyed."""
import asyncio
import threading

from fastapi import FastAPI
from openhood import openhood
from truth import options, ran, tell_when_freed

app = FastAPI()
openhood(app, **options(__file__))


class Thing:
    def __init__(self, caller, what):
        ran("Thing.__init__", caller)
        tell_when_freed(self, caller, what)

    def method(self, caller):
        ran("Thing.method", caller)


class ThingError(Exception):
    pass


def take(caller, thing):
    ran("take", caller)
    local = [thing, {"again": thing}]
    return len(local)


def make(caller, what):
    return Thing(ran("make", caller), what)


@app.get("/arguments_and_results/{name}")
async def arguments_and_results(name: str):
    me = ran("arguments_and_results", name)
    thing = make(me, "thing")
    take(me, thing)
    take(me, [thing, {"in": (thing,)}])
    thing.method(me)


def fail(caller, thing):
    ran("fail", caller, fails=True)
    raise ThingError(thing)


@app.get("/errors/{name}")
def errors(name: str):
    me = ran("errors", name)
    try:
        fail(me, make(me, "in the error"))
    except ThingError as error:
        tell_when_freed(error, me, "error")


def items(caller, thing):
    ran("items", caller, fails=None)
    yield thing
    yield thing


@app.get("/generators/{name}")
def generators(name: str):
    """One is finished, one is abandoned."""
    me = ran("generators", name)
    list(items(me, make(me, "in a finished generator")))
    next(items(me, make(me, "in an abandoned generator")))


async def use(caller, thing):
    me = ran("use", caller)
    await asyncio.sleep(0)
    take(me, thing)
    return thing


@app.get("/tasks_and_threads/{name}")
async def tasks_and_threads(name: str):
    me = ran("tasks_and_threads", name)
    await asyncio.gather(use(me, make(me, "in a task")), use(me, make(me, "in another task")))
    await asyncio.to_thread(take, me, make(me, "in to_thread"))
    thread = threading.Thread(target=take, args=(me, make(me, "in a thread")))
    thread.start()
    await asyncio.to_thread(thread.join)


@app.get("/unhandled/{name}")
async def unhandled(name: str):
    me = ran("unhandled", name, fails=True)
    fail(me, make(me, "in an error nobody handles"))


class Loud:
    caller = None

    def __del__(self):
        ran("Loud.__del__", self.caller)


@app.get("/del_of_a_variable/{name}")
async def del_of_a_variable(name: str):
    """__del__ is a function of the project, called by the one that throws the object away."""
    me = ran("del_of_a_variable", name)
    loud = Loud()
    loud.caller = me
    del loud
    take(me, 1)
