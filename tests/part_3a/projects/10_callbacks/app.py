"""Libraries call functions of the project: the caller is the function that called the library."""
import asyncio
import functools
import heapq
import json
import logging
import re
import weakref
from concurrent.futures import Future

from fastapi import FastAPI
from openhood import openhood
from truth import options, ran

app = FastAPI()
openhood(app, **options(__file__))


def key(caller, value):
    ran("key", caller)
    return -value


def compare(caller, a, b):
    ran("compare", caller)
    return a - b


@app.get("/builtins/{name}")
async def builtins(name: str):
    me = ran("builtins", name)
    mine = functools.partial(key, me)
    return [sorted([1, 2, 3], key=mine), max([1, 2], key=mine), list(map(mine, [1, 2])), list(filter(mine, [1, 2])),
            functools.reduce(functools.partial(compare, me), [1, 2, 3]),
            sorted([2, 1], key=functools.cmp_to_key(functools.partial(compare, me)))]


@functools.lru_cache
def remembered(caller, value):
    ran("remembered", caller)
    return value


@functools.singledispatch
def describe(value, caller):
    return ran("describe", caller)


@describe.register
def describe_int(value: int, caller):
    return ran("describe_int", caller)


@app.get("/functools/{name}")
async def functools_(name: str):
    """The second call of `remembered` is answered by the cache: the function does not run."""
    me = ran("functools_", name)
    return [remembered(me, 1), remembered(me, 1), remembered(me, 2), describe(1, me), describe("one", me)]


def replace(caller, match):
    ran("replace", caller)
    return match[0].upper()


def to_json(caller, value):
    ran("to_json", caller)
    return sorted(value)


class Priority:
    def __init__(self, caller, value):
        self.caller, self.value = caller, value
        ran("Priority.__init__", caller)

    def __lt__(self, other):
        ran("Priority.__lt__", self.caller)
        return self.value < other.value


class Told(logging.Handler):
    caller = None

    def emit(self, record):
        ran("Told.emit", self.caller)


@app.get("/standard_library/{name}")
async def standard_library(name: str):
    me = ran("standard_library", name)
    heap = [Priority(me, 2)]
    heapq.heappush(heap, Priority(me, 1))
    logger, handler = logging.Logger("test"), Told()
    handler.caller = me
    logger.addHandler(handler)
    logger.warning("hello")
    return [re.sub("[ab]", functools.partial(replace, me), "abc"), json.dumps({2, 1}, default=functools.partial(to_json, me))]


class Thing:
    pass


def forgotten(caller, reference=None):
    ran("forgotten", caller)


@app.get("/object_thrown_away/{name}")
async def object_thrown_away(name: str):
    me = ran("object_thrown_away", name)
    thing = Thing()
    weakref.finalize(thing, forgotten, me)
    del thing
    return me


def on_result(caller, future):
    ran("on_result", caller)


@app.get("/finished_future/{name}")
async def finished_future(name: str):
    """A library calls on_result at once, in the same thread."""
    me = ran("finished_future", name)
    future = Future()
    future.add_done_callback(functools.partial(on_result, me))
    future.set_result(1)
    return me


def on_turn(caller, done):
    ran("on_turn", caller)
    done.set()


@app.get("/call_soon/{name}")
async def call_soon(name: str):
    """The event loop calls on_turn later: it was given to it by the route."""
    me = ran("call_soon", name)
    loop = asyncio.get_running_loop()
    for give in (loop.call_soon, loop.call_soon_threadsafe, functools.partial(loop.call_later, 0)):
        done = asyncio.Event()
        give(on_turn, me, done)
        await done.wait()
    return me


async def nothing(caller):
    ran("nothing", caller)


@app.get("/done_callback_of_a_task/{name}")
async def done_callback_of_a_task(name: str):
    me = ran("done_callback_of_a_task", name)
    task = asyncio.create_task(nothing(me))
    task.add_done_callback(functools.partial(on_result, me))
    await task
    await asyncio.sleep(0)
    return me
