"""Functions of the project called by less common parts of Python, asyncio, Pydantic and the framework."""
import abc
import asyncio
import collections
import contextlib
import copy
import enum
import functools
import json
import pickle
import sqlite3
import threading
import types
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field

import anyio
import anyio.from_thread
from fastapi import FastAPI
from openhood import openhood
from pydantic import BaseModel, computed_field, field_serializer, model_validator
from starlette.concurrency import run_in_threadpool
from truth import options, ran

app = FastAPI()
openhood(app, **options(__file__))


def leaf(caller):
    return ran("leaf", caller)


async def async_leaf(caller):
    return ran("async_leaf", caller)


def work(caller):
    leaf(ran("work", caller))


async def async_work(caller):
    me = ran("async_work", caller)
    await asyncio.sleep(0)
    leaf(me)


# Classes

class Base:
    caller = None

    def __init_subclass__(cls, caller=None, **options):
        cls.caller = ran("Base.__init_subclass__", caller)

    def __class_getitem__(cls, caller):
        return ran("Base.__class_getitem__", caller)


class Named(str):
    """Its text is the caller."""

    def __set_name__(self, owner, name):
        ran("Named.__set_name__", self)


class Meta(abc.ABCMeta):
    @classmethod
    def __prepare__(meta, name, bases, caller=None):
        ran("Meta.__prepare__", caller)
        return {}

    def __new__(meta, name, bases, members, caller=None):
        me = ran("Meta.__new__", caller)
        leaf(me)
        return super().__new__(meta, name, bases, members)

    def __init__(cls, name, bases, members, caller=None):
        ran("Meta.__init__", caller)


@app.get("/classes_made_in_a_request/{name}")
async def classes_made_in_a_request(name: str):
    """The body of a class is not noted: what runs in it is called by the route."""
    me = ran("classes_made_in_a_request", name)

    class Child(Base, caller=me):
        pass

    class Owner:
        first = Named(me)

    class Made(metaclass=Meta, caller=me):
        pass
    types.new_class("Dynamic", (Base,), {"caller": me})
    Base[me]


class Shape(abc.ABC):
    def __init__(self, caller):
        self.caller = caller
        ran("Shape.__init__", caller)

    @functools.singledispatchmethod
    def add(self, value):
        return ran("Shape.add", self.caller)

    @add.register
    def add_number(self, value: int):
        return ran("Shape.add_number", self.caller)

    def scale(self, times, caller):
        return leaf(ran("Shape.scale", caller))

    double = functools.partialmethod(scale, 2)

    def __copy__(self):
        ran("Shape.__copy__", self.caller)
        return self

    def __deepcopy__(self, known):
        ran("Shape.__deepcopy__", self.caller)
        return self

    def __getstate__(self):
        ran("Shape.__getstate__", self.caller)
        return {"caller": self.caller}

    def __setstate__(self, state):
        self.caller = state["caller"]
        ran("Shape.__setstate__", self.caller)

    def __iadd__(self, other):
        ran("Shape.__iadd__", self.caller)
        return self

    def __index__(self):
        ran("Shape.__index__", self.caller)
        return 1

    def __reversed__(self):
        me = ran("Shape.__reversed__", self.caller)
        yield leaf(me)


@app.get("/methods_called_by_python/{name}")
async def methods_called_by_python(name: str):
    me = ran("methods_called_by_python", name)
    shape = Shape(me)
    shape.add(1)
    shape.add("one")
    shape.double(me)
    copy.copy(shape)
    copy.deepcopy([shape])
    pickle.loads(pickle.dumps(shape))
    shape += 1
    list(reversed(shape))
    return ["a", "b"][shape]


def default(caller):
    return ran("default", caller)


@app.get("/class_with_ready_made_methods/{name}")
async def class_with_ready_made_methods(name: str):
    me = ran("class_with_ready_made_methods", name)

    @dataclass
    class Point:
        x: str = field(default_factory=functools.partial(default, me))

    class Colour(enum.Enum):
        RED = 1

        @classmethod
        def _missing_(cls, value):
            ran("class_with_ready_made_methods.<locals>.Colour._missing_", me)
            return cls.RED

    counts = collections.defaultdict(functools.partial(default, me))
    counts["one"], counts["one"], counts["two"]
    return [Point().x, Colour(3).value]


# Libraries in C or in Python that call back

@app.get("/callbacks_of_libraries/{name}")
async def callbacks_of_libraries(name: str):
    me = ran("callbacks_of_libraries", name)

    def on_row(value):
        ran("callbacks_of_libraries.<locals>.on_row", me)
        return value + 1

    def on_object(value):
        ran("callbacks_of_libraries.<locals>.on_object", me)
        return value

    with contextlib.closing(sqlite3.connect(":memory:")) as base:
        base.create_function("on_row", 1, on_row)
        rows = base.execute("select on_row(1), on_row(2)").fetchall()
    return [rows, json.loads('{"a": {"b": 1}}', object_hook=on_object)]


def undo(caller):
    ran("undo", caller)


async def async_undo(caller):
    ran("async_undo", caller)


@contextlib.contextmanager
def opened(caller):
    me = ran("opened", caller)
    yield me
    leaf(me)


@contextlib.asynccontextmanager
async def async_opened(caller):
    me = ran("async_opened", caller)
    yield me
    leaf(me)


@app.get("/exit_stacks/{name}")
async def exit_stacks(name: str):
    me = ran("exit_stacks", name)
    with contextlib.ExitStack() as stack:
        stack.callback(undo, me)
        stack.enter_context(opened(me))
        kept = stack.pop_all()
    kept.close()
    async with contextlib.AsyncExitStack() as stack:
        stack.push_async_callback(async_undo, me)
        await stack.enter_async_context(async_opened(me))
        stack.callback(undo, me)


@app.get("/manager_as_a_decorator/{name}")
async def manager_as_a_decorator(name: str):
    me = ran("manager_as_a_decorator", name)
    opened(me)(work)(me)
    await async_opened(me)(async_work)(me)


# Functions made without `def` at that place

@app.get("/copied_functions/{name}")
async def copied_functions(name: str):
    """The same code in another function object, and a method made from a function."""
    me = ran("copied_functions", name)
    types.FunctionType(work.__code__, globals(), "another_name")(me)
    types.MethodType(work, me)()
    work.__get__(me)()


@types.coroutine
def old_coroutine(caller):
    me = ran("old_coroutine", caller)
    yield
    leaf(me)


async def awaits_the_old_one(caller):
    me = ran("awaits_the_old_one", caller)
    await old_coroutine(me)


@app.get("/coroutines_moved_by_hand/{name}")
async def coroutines_moved_by_hand(name: str):
    """Without the event loop: `send` makes them go on."""
    me = ran("coroutines_moved_by_hand", name)
    await old_coroutine(me)
    first, second = awaits_the_old_one(me), awaits_the_old_one(me)
    first.send(None)
    second.send(None)
    for coroutine in (first, second):
        with contextlib.suppress(StopIteration):
            coroutine.send(None)


# Tasks and threads

@app.get("/tasks_of_anyio/{name}")
async def tasks_of_anyio(name: str):
    me = ran("tasks_of_anyio", name)

    async def ready(caller, *, task_status):
        ran("tasks_of_anyio.<locals>.ready", caller)
        task_status.started()

    async with anyio.create_task_group() as group:
        group.start_soon(async_work, me)
        await group.start(ready, me)
    with anyio.move_on_after(30):
        await async_work(me)


def back_to_the_loop(caller):
    me = ran("back_to_the_loop", caller)
    anyio.from_thread.run(async_work, me)
    anyio.from_thread.run_sync(work, me)


@app.get("/threads_of_the_framework/{name}")
async def threads_of_the_framework(name: str):
    me = ran("threads_of_the_framework", name)
    await run_in_threadpool(back_to_the_loop, me)
    await run_in_threadpool(work, me)


@app.get("/from_def_to_the_loop/{name}")
def from_def_to_the_loop(name: str):
    back_to_the_loop(ran("from_def_to_the_loop", name))


def starts_a_task(caller, tasks):
    me = ran("starts_a_task", caller)
    tasks.append(asyncio.ensure_future(async_work(me)))


@app.get("/tasks_started_by_callbacks/{name}")
async def tasks_started_by_callbacks(name: str):
    me = ran("tasks_started_by_callbacks", name)
    tasks = []
    asyncio.get_running_loop().call_soon(starts_a_task, me, tasks)
    await asyncio.sleep(0)
    await asyncio.gather(*tasks)


def on_done(caller, future):
    leaf(ran("on_done", caller))


@app.get("/callback_of_a_future_of_a_pool/{name}")
def callback_of_a_future_of_a_pool(name: str):
    """Called in the thread of the pool, after its work."""
    me = ran("callback_of_a_future_of_a_pool", name)
    gate, called = threading.Event(), threading.Event()
    with ThreadPoolExecutor(1) as pool:
        future = pool.submit(gate.wait)
        future.add_done_callback(functools.partial(on_done, me))
        future.add_done_callback(lambda _: called.set())
        gate.set()
        called.wait()


@app.get("/eager_tasks_for_all/{name}")
def eager_tasks_for_all(name: str):
    """Another event loop, where all the tasks start inside create_task."""
    me = ran("eager_tasks_for_all", name)

    async def inside():
        mine = ran("eager_tasks_for_all.<locals>.inside", me)
        asyncio.get_running_loop().set_task_factory(asyncio.eager_task_factory)
        async with asyncio.TaskGroup() as group:
            group.create_task(async_work(mine))
            group.create_task(async_leaf(mine))
            leaf(mine)
    asyncio.run(inside())


async def slow_items(caller):
    me = ran("slow_items", caller)
    try:
        for _ in range(3):
            await asyncio.sleep(0)
            yield leaf(me)
    finally:
        await async_leaf(me)


@app.get("/async_generator_read_by_several_tasks/{name}")
async def async_generator_read_by_several_tasks(name: str):
    me = ran("async_generator_read_by_several_tasks", name)
    items = slow_items(me)
    await anext(items)
    await asyncio.create_task(anext(items))
    await asyncio.wait_for(anext(items), 30)
    await asyncio.create_task(items.aclose())


# Pydantic

class Order(BaseModel):
    caller: str

    @model_validator(mode="before")
    @classmethod
    def check_before(cls, data):
        ran("Order.check_before", data["caller"])
        return data

    @model_validator(mode="after")
    def check_after(self):
        ran("Order.check_after", self.caller)
        return self

    @computed_field
    @property
    def total(self) -> int:
        ran("Order.total", self.caller)
        return 3

    @field_serializer("caller")
    def write_caller(self, value):
        ran("Order.write_caller", self.caller)
        return "somebody"

    def model_post_init(self, context):
        ran("Order.model_post_init", self.caller)


@app.get("/pydantic/{name}")
async def pydantic(name: str):
    return Order(caller=ran("pydantic", name)).model_dump_json()


@app.get("/groups_of_errors/{name}")
async def groups_of_errors(name: str):
    me = ran("groups_of_errors", name)

    async def broken(kind):
        ran("groups_of_errors.<locals>.broken", me, fails=True)
        raise kind("planned")
    try:
        try:
            async with asyncio.TaskGroup() as group:
                for kind in (ValueError, KeyError):
                    group.create_task(broken(kind))
        except* ValueError:
            leaf(me)
            raise RuntimeError("again")
    except* (KeyError, RuntimeError) as errors:
        leaf(me)
        told = repr(errors)
    return told
