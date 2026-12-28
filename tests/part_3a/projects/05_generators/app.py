"""Generators: one call each, however many items they give. The caller is the function that makes them start."""
import contextlib
import itertools

from fastapi import FastAPI
from openhood import openhood
from truth import did, options, ran

app = FastAPI()
openhood(app, **options(__file__))


def leaf(caller):
    return ran("leaf", caller)


def numbers(caller, count=3):
    me = ran("numbers", caller)
    for _ in range(count):
        yield leaf(me)


def guarded(caller, fails):
    """Calls leaf at its end, whatever the end is."""
    me = ran("guarded", caller, fails=fails)
    try:
        while True:
            yield me
    finally:
        leaf(me)


@app.get("/all_items/{name}")
async def all_items(name: str):
    return list(numbers(ran("all_items", name), 50))


@app.get("/interleaved/{name}")
async def interleaved(name: str):
    me = ran("interleaved", name)
    return list(itertools.chain.from_iterable(zip(numbers(me), numbers(me), numbers(me))))


@app.get("/never_started/{name}")
async def never_started(name: str):
    me = ran("never_started", name)
    waiting = numbers(me)
    waiting.close()
    return leaf(me)


@app.get("/closed/{name}")
async def closed(name: str):
    me = ran("closed", name)
    items = guarded(me, fails=None)  # the spec does not say if being closed is an error
    next(items)
    items.close()
    return leaf(me)


@app.get("/thrown_away/{name}")
async def thrown_away(name: str):
    """Python closes it when nobody has it any more."""
    me = ran("thrown_away", name)
    next(guarded(me, fails=None))
    return leaf(me)


@app.get("/thrown_into/{name}")
async def thrown_into(name: str):
    me = ran("thrown_into", name)
    items = guarded(me, fails=True)
    next(items)
    with contextlib.suppress(KeyError):
        items.throw(KeyError("planned"))
    return leaf(me)


def adder(caller):
    me = ran("adder", caller)
    total = 0
    while (number := (yield total)) is not None:
        leaf(me)
        total += number
    return total


def delegate(caller):
    me = ran("delegate", caller)
    total = yield from adder(me)
    leaf(me)
    yield total


@app.get("/sent_to/{name}")
async def sent_to(name: str):
    me = ran("sent_to", name)
    items = delegate(me)
    return [next(items), items.send(2), items.send(3), items.send(None)]


def late(starter):
    """`starter` is empty when the generator is created, and filled by the function that starts it."""
    me = ran("late", starter[0])
    yield leaf(me)
    yield leaf(me)


def create(caller, starter):
    ran("create", caller)
    return late(starter)


def start(caller, items, starter):
    me = ran("start", caller)
    starter.append(me)
    return next(items)


def finish(caller, items):
    ran("finish", caller)
    return next(items)


@app.get("/created_started_finished_elsewhere/{name}")
async def created_started_finished_elsewhere(name: str):
    me = ran("created_started_finished_elsewhere", name)
    starter = []
    items = create(me, starter)
    return [start(me, items, starter), finish(me, items)]


def tree(caller, depth):
    me = ran("tree", caller)
    if depth:
        yield from tree(me, depth - 1)
        yield me
        yield from tree(me, depth - 1)


@app.get("/recursive/{name}")
async def recursive(name: str):
    return list(tree(ran("recursive", name), 4))


@contextlib.contextmanager
def opened(caller, fails=False):
    me = ran("opened", caller, fails=fails)
    try:
        yield me
    finally:
        did(me, "closed")
        leaf(me)


@contextlib.contextmanager
def forgiving(caller):
    me = ran("forgiving", caller)
    try:
        yield
    except ValueError:
        leaf(me)


@app.get("/context_managers/{name}")
async def context_managers(name: str):
    me = ran("context_managers", name)
    with opened(me) as first, opened(me) as second:
        leaf(me)
    with forgiving(me):
        with opened(me, fails=True):
            raise ValueError("planned")
    return [first, second]


@app.get("/through_a_generator_expression/{name}")
async def through_a_generator_expression(name: str):
    """A generator expression is not noted: numbers is started by the route, which consumes it."""
    me = ran("through_a_generator_expression", name)
    return sum(1 for items in (numbers(me) for _ in range(2)) for _ in items)
