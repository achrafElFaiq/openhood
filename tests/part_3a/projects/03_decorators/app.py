"""A decorator's wrapper is a function like the others, between the caller and the decorated one.

The wrapper gives its own name to the decorated function, so it receives `caller` first, like everybody."""
import functools

from fastapi import FastAPI
from openhood import openhood
from truth import options, ran

app = FastAPI()
openhood(app, **options(__file__))


def timed(function):
    @functools.wraps(function)
    def wrapper(caller, *args):
        me = ran("timed.<locals>.wrapper", caller)
        return function(me, *args)
    return wrapper


def without_wraps(function):
    def hidden(caller):
        me = ran("without_wraps.<locals>.hidden", caller)
        return function(me)
    return hidden


def repeated(times):
    def decorate(function):
        @functools.wraps(function)
        def repeat(caller):
            me = ran("repeated.<locals>.decorate.<locals>.repeat", caller)
            return [function(me) for _ in range(times)]
        return repeat
    return decorate


def async_timed(function):
    @functools.wraps(function)
    async def wrapper(caller):
        me = ran("async_timed.<locals>.wrapper", caller)
        return await function(me)
    return wrapper


class Logged:
    def __init__(self, function):
        self.function = function

    def __call__(self, caller):
        me = ran("Logged.__call__", caller)
        return self.function(me)


@timed
def simple(caller):
    return ran("simple", caller)


@timed
@without_wraps
@repeated(2)
def stacked(caller):
    return ran("stacked", caller)


@Logged
def by_a_class(caller):
    return ran("by_a_class", caller)


@async_timed
async def asynchronous(caller):
    return ran("asynchronous", caller)


def checked(route):
    @functools.wraps(route)
    async def wrapper(name):
        me = ran("checked.<locals>.wrapper", name)
        return await route(me)
    return wrapper


@app.get("/one/{name}")
async def one(name: str):
    return simple(ran("one", name))


@app.get("/three/{name}")
async def three(name: str):
    return stacked(ran("three", name))


@app.get("/a_class/{name}")
async def a_class(name: str):
    return by_a_class(ran("a_class", name))


@app.get("/async_wrapper/{name}")
async def async_wrapper(name: str):
    return await asynchronous(ran("async_wrapper", name))


@app.get("/on_the_fly/{name}")
async def on_the_fly(name: str):
    """The decorator itself runs during the request."""
    me = ran("on_the_fly", name)

    def told(function):
        ran("on_the_fly.<locals>.told", me)
        return function

    @told
    def fresh(caller):
        return ran("on_the_fly.<locals>.fresh", caller)

    return fresh(me)


@app.get("/decorated_route/{name}")
@checked
async def decorated_route(name: str):
    return ran("decorated_route", name)
