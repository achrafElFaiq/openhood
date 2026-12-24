"""Functions calling functions, nothing else."""
from fastapi import FastAPI
from openhood import openhood
from truth import options, ran

app = FastAPI()
openhood(app, **options(__file__))


def leaf(caller):
    return ran("leaf", caller)


def middle(caller):
    me = ran("middle", caller)
    return leaf(me)


async def async_leaf(caller):
    return ran("async_leaf", caller)


async def async_middle(caller):
    me = ran("async_middle", caller)
    return [leaf(me), await async_leaf(me)]


def count_down(caller, number):
    me = ran("count_down", caller)
    return count_down(me, number - 1) if number else me


def is_even(caller, number):
    me = ran("is_even", caller)
    return is_odd(me, number - 1) if number else True


def is_odd(caller, number):
    me = ran("is_odd", caller)
    return is_even(me, number - 1) if number else False


def fibonacci(caller, number):
    me = ran("fibonacci", caller)
    return number if number < 2 else fibonacci(me, number - 1) + fibonacci(me, number - 2)


def joined(caller, *parts, **named):
    ran("joined", caller)
    return [*parts, *named.values()]


@app.get("/async_route/{name}")
async def async_route(name: str):
    me = ran("async_route", name)
    return [middle(me), await async_middle(me)]


@app.get("/sync_route/{name}")
def sync_route(name: str):
    me = ran("sync_route", name)
    return [middle(me), leaf(me)]


@app.get("/loop/{name}")
async def loop(name: str):
    me = ran("loop", name)
    return [middle(me) for _ in range(5)]


@app.get("/recursion/{name}")
async def recursion(name: str):
    me = ran("recursion", name)
    return [count_down(me, 30), is_even(me, 7), fibonacci(me, 7)]


@app.get("/arguments/{name}")
async def arguments(name: str):
    """The arguments are calculated first, by the route: leaf, middle, leaf, then joined."""
    me = ran("arguments", name)
    return joined(me, leaf(me), middle(me), last=leaf(me))
