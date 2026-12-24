"""Functions written inside functions, and what is not noted: lambdas, comprehensions, bodies of classes."""
from fastapi import FastAPI
from openhood import openhood
from truth import options, ran

app = FastAPI()
openhood(app, **options(__file__))


def leaf(caller):
    return ran("leaf", caller)


def make_counter(caller):
    ran("make_counter", caller)
    count = 0

    def add(caller):
        nonlocal count
        me = ran("make_counter.<locals>.add", caller)
        count += 1
        return [leaf(me), count]
    return add


@app.get("/closure/{name}")
async def closure(name: str):
    me = ran("closure", name)
    first, second = make_counter(me), make_counter(me)
    return [first(me), first(me), second(me)]


@app.get("/three_levels/{name}")
async def three_levels(name: str):
    """level_1 only creates level_2: the route is the one that starts it."""
    me = ran("three_levels", name)

    def level_1():
        ran("three_levels.<locals>.level_1", me)

        async def level_2(caller):
            return leaf(ran("three_levels.<locals>.level_1.<locals>.level_2", caller))
        return level_2

    return await level_1()(me)


@app.get("/through_a_lambda/{name}")
async def through_a_lambda(name: str):
    """A lambda is not noted: what it calls was called by the function above it."""
    me = ran("through_a_lambda", name)
    twice = lambda function: [function(me), function(me)]  # noqa: E731
    return twice(leaf)


@app.get("/through_comprehensions/{name}")
async def through_comprehensions(name: str):
    me = ran("through_comprehensions", name)
    return [[leaf(me) for _ in range(2)], sorted({leaf(me) for _ in range(2)}), {i: leaf(me) for i in range(2)}, list(leaf(me) for _ in range(2))]


@app.get("/through_a_class_body/{name}")
async def through_a_class_body(name: str):
    me = ran("through_a_class_body", name)

    class Config:
        value = leaf(me)

        def read(self, caller):
            return ran("through_a_class_body.<locals>.Config.read", caller)

    return [Config.value, Config().read(me)]


class Registered:
    caller = None

    def __init_subclass__(cls, caller):
        ran("Registered.__init_subclass__", caller)


@app.get("/class_made_in_a_request/{name}")
async def class_made_in_a_request(name: str):
    me = ran("class_made_in_a_request", name)

    class Child(Registered, caller=me):
        pass

    return Child.__name__
