"""Writes an app that has one function for each combination: kind of caller x way of starting x kind of callee x way of ending.

Always the same text for the same version of this file. To read it: python combinations.py"""

# How the route calls a caller of each kind, and how this caller is written. START is replaced by a way of starting a callee.
CATCH = """
{s}me = ran({name!r}, caller)
{s}try:
{s}    START
{s}except Exception:
{s}    pass"""
SYNC_CALLERS = {
    "function": ("def {n}(caller):" + CATCH, "{n}(me)", "{n}", 1),
    "method": ("class {n}:\n    def go(self, caller):" + CATCH, "{n}().go(me)", "{n}.go", 2),
    "init": ("class {n}:\n    def __init__(self, caller):" + CATCH, "{n}(me)", "{n}.__init__", 2),
    "nested": ("def {n}(caller):\n    me = ran({n!r}, caller)\n\n    def inner(caller):" + CATCH + "\n    inner(me)", "{n}(me)", "{n}.<locals>.inner", 2),
    "generator": ("def {n}(caller):" + CATCH + "\n    yield", "list({n}(me))", "{n}", 1),
    "context_manager": ("@contextlib.contextmanager\ndef {n}(caller):" + CATCH + "\n    yield", "enter({n}, me)", "{n}", 1),
}
ASYNC_CALLERS = {
    "coroutine": ("async def {n}(caller):" + CATCH, "await {n}(me)", "{n}", 1),
    "async_method": ("class {n}:\n    async def go(self, caller):" + CATCH, "await {n}().go(me)", "{n}.go", 2),
    "async_nested": ("async def {n}(caller):\n    me = ran({n!r}, caller)\n\n    async def inner(caller):" + CATCH + "\n    await inner(me)", "await {n}(me)", "{n}.<locals>.inner", 2),
    "async_generator": ("async def {n}(caller):" + CATCH + "\n    yield", "await read_all_async({n}, me)", "{n}", 1),
    "async_context_manager": ("@contextlib.asynccontextmanager\nasync def {n}(caller):" + CATCH + "\n    yield", "await enter_async({n}, me)", "{n}", 1),
    "task": ("async def {n}(caller):" + CATCH, "await asyncio.create_task({n}(me))", "{n}", 1),
}

# {f} is the callee
SYNC_STARTS = {"direct": "{f}(me, {end!r})"} | {
    way: way + "({f}, me, {end!r})"
    for way in ("through_a_library", "in_a_copied_context", "in_an_empty_context", "in_a_thread", "in_a_shared_pool", "in_a_new_pool")
}
THREAD_STARTS = {way: "await " + way + "({f}, me, {end!r})" for way in ("to_thread", "in_the_executor")}
ASYNC_STARTS = {"awaited": "await {f}(me, {end!r})"} | {
    way: "await " + way + "({f}, me, {end!r})"
    for way in ("gathered", "as_a_task", "in_a_task_group", "with_a_timeout", "shielded", "as_an_eager_task", "as_a_task_in_an_empty_context", "in_another_loop")
}
CANCELLED_START = {"cancelled": "await cancelled({f}, me, {end!r})"}
# Generators and context managers need a library to go through them: read_all, enter
SYNC_CALLEES = {
    "function": "callee", "method": "Callee(me).method", "class": "CalleeClass", "decorated": "decorated", "closure": "make_closure(me)",
    "generator": "partial(read_all, callee_generator)", "context_manager": "partial(enter, callee_manager)",
}
ASYNC_CALLEES = {
    "coroutine": "async_callee", "async_method": "Callee(me).async_method", "async_decorated": "async_decorated",
    "async_generator": "partial(read_all_async, async_callee_generator)", "async_context_manager": "partial(enter_async, async_callee_manager)",
}

TOP = '''"""Written by combinations.py."""
import asyncio
import contextlib
import functools
from functools import partial

from fastapi import FastAPI
from openhood import openhood
from starting import *
from truth import options, ran

app = FastAPI()
openhood(app, **options(__file__))


def leaf(caller):
    ran("leaf", caller)


def callee(caller, end):
    me = ran("callee", caller, fails=end == "raises")
    leaf(me)
    if end == "raises":
        raise ValueError("planned")


class Callee:
    def __init__(self, caller):
        ran("Callee.__init__", caller)

    def method(self, caller, end):
        me = ran("Callee.method", caller, fails=end == "raises")
        leaf(me)
        if end == "raises":
            raise ValueError("planned")

    async def async_method(self, caller, end):
        me = ran("Callee.async_method", caller, fails=end == "raises")
        await ending(me, end)


class CalleeClass:
    def __init__(self, caller, end):
        me = ran("CalleeClass.__init__", caller, fails=end == "raises")
        leaf(me)
        if end == "raises":
            raise ValueError("planned")


def watched(function):
    @functools.wraps(function)
    def wrapper(caller, end):
        function(ran("watched.<locals>.wrapper", caller, fails=end == "raises"), end)
    return wrapper


@watched
def decorated(caller, end):
    callee(ran("decorated", caller, fails=end == "raises"), end)


def make_closure(caller):
    ran("make_closure", caller)

    def closure(caller, end):
        callee(ran("make_closure.<locals>.closure", caller, fails=end == "raises"), end)
    return closure


def callee_generator(caller, end):
    me = ran("callee_generator", caller, fails=end == "raises")
    yield leaf(me)
    yield leaf(me)
    if end == "raises":
        raise ValueError("planned")


@contextlib.contextmanager
def callee_manager(caller, end):
    me = ran("callee_manager", caller, fails=end == "raises")
    yield leaf(me)
    leaf(me)
    if end == "raises":
        raise ValueError("planned")


async def ending(caller, end):
    me = ran("ending", caller, fails=end == "raises")
    leaf(me)
    if end == "is_cancelled":
        await asyncio.Event().wait()
    await asyncio.sleep(0)
    leaf(me)
    if end == "raises":
        raise ValueError("planned")


async def async_callee(caller, end):
    await ending(ran("async_callee", caller, fails=end == "raises"), end)


def async_watched(function):
    @functools.wraps(function)
    async def wrapper(caller, end):
        await function(ran("async_watched.<locals>.wrapper", caller, fails=end == "raises"), end)
    return wrapper


@async_watched
async def async_decorated(caller, end):
    await ending(ran("async_decorated", caller, fails=end == "raises"), end)


async def async_callee_generator(caller, end):
    me = ran("async_callee_generator", caller, fails=end == "raises")
    yield leaf(me)
    await ending(me, end)


@contextlib.asynccontextmanager
async def async_callee_manager(caller, end):
    me = ran("async_callee_manager", caller, fails=end == "raises")
    yield leaf(me)
    await ending(me, end)


@app.get("/combination/{number}/{name}")
async def combination(number: int, name: str):
    await ROUTES[number](ran("combination", name))
'''


def combinations():
    """(caller, way of starting, callee, way of ending) in words, with the text of the start."""
    ends = ("returns", "raises")
    for caller in [*SYNC_CALLERS, *ASYNC_CALLERS]:
        groups = [(SYNC_STARTS, SYNC_CALLEES, ends)]
        if caller in ASYNC_CALLERS:
            groups += [(THREAD_STARTS, SYNC_CALLEES, ends), (ASYNC_STARTS, ASYNC_CALLEES, ends),
                       (CANCELLED_START, ASYNC_CALLEES, ("is_cancelled",))]
        for starts, callees, group_ends in groups:
            for start, text in starts.items():
                for callee, callee_text in callees.items():
                    for end in group_ends:
                        yield (caller, start, callee, end), text.format(f=callee_text, end=end)


def write_app():
    """The text of the app. The number of a combination is its place in the list."""
    parts, routes = [TOP], []
    for number, ((caller, *_), start) in enumerate(combinations()):
        template, call, qualname, level = (SYNC_CALLERS | ASYNC_CALLERS)[caller]
        name = f"caller_{number}"
        parts.append(template.format(n=name, name=qualname.format(n=name), s="    " * level).replace("START", start))
        parts.append(f"async def run_{number}(caller):\n    me = ran('run_{number}', caller)\n    {call.format(n=name)}")
        routes.append(f"    {number}: run_{number},")
    return "\n\n\n".join(parts) + "\n\n\nROUTES = {\n" + "\n".join(routes) + "\n}\n"


if __name__ == "__main__":
    print(write_app())
