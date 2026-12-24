"""Exceptions: the calls stay in place, and `error_no` is given only to those an exception came out of."""
import contextlib

from fastapi import FastAPI, HTTPException
from openhood import openhood
from truth import options, ran

app = FastAPI()
openhood(app, **options(__file__))


def leaf(caller):
    return ran("leaf", caller)


def broken(caller, message="planned"):
    ran("broken", caller, fails=True)
    raise ValueError(message)


def crossed(caller, depth):
    """The exception goes through it."""
    me = ran("crossed", caller, fails=True)
    return crossed(me, depth - 1) if depth else broken(me)


@app.get("/handled/{name}")
async def handled(name: str):
    me = ran("handled", name)
    try:
        crossed(me, 3)
    except ValueError as error:
        return [str(error), leaf(me)]


def raised_again(caller):
    me = ran("raised_again", caller, fails=True)
    try:
        broken(me)
    except ValueError:
        leaf(me)
        raise


def chained(caller):
    me = ran("chained", caller, fails=True)
    try:
        raised_again(me)
    except ValueError as error:
        raise KeyError("second") from error


@app.get("/again_and_chained/{name}")
async def again_and_chained(name: str):
    me = ran("again_and_chained", name)
    try:
        chained(me)
    except KeyError as error:
        return [repr(error), repr(error.__cause__), leaf(me)]


def calls_in_finally(caller):
    me = ran("calls_in_finally", caller, fails=True)
    try:
        broken(me)
    finally:
        leaf(me)
        with contextlib.suppress(ValueError):
            broken(me, "inside finally")


def hides_it(caller):
    me = ran("hides_it", caller)
    try:
        broken(me)
    finally:
        return leaf(me)  # noqa: B012  the exception is lost, on purpose


@app.get("/in_finally/{name}")
async def in_finally(name: str):
    me = ran("in_finally", name)
    with contextlib.suppress(ValueError):
        calls_in_finally(me)
    return hides_it(me)


def group(caller):
    me = ran("group", caller, fails=True)
    errors = []
    for number in range(3):
        try:
            broken(me, f"number {number}")
        except ValueError as error:
            errors.append(error)
    raise ExceptionGroup("several", [*errors, KeyError("other")])


@app.get("/groups/{name}")
async def groups(name: str):
    me = ran("groups", name)
    told = []
    try:
        group(me)
    except* ValueError as some:
        told += [str(e) for e in some.exceptions] + [leaf(me)]
    except* KeyError:
        told += [leaf(me)]
    return told


class ShopError(Exception):
    def __init__(self, caller):
        me = ran("ShopError.__init__", caller)
        super().__init__(leaf(me))


@app.get("/exception_of_the_project/{name}")
async def exception_of_the_project(name: str):
    me = ran("exception_of_the_project", name)
    try:
        raise ShopError(me)
    except ShopError as error:
        return error.args


@app.get("/unhandled/{name}")
async def unhandled(name: str):
    me = ran("unhandled", name, fails=True)
    crossed(me, 1)


@app.get("/http_error/{name}")
def http_error(name: str):
    me = ran("http_error", name, fails=True)
    leaf(me)
    raise HTTPException(418, "planned")


def exits(caller):
    ran("exits", caller, fails=True)
    raise SystemExit(3)


def stops(caller):
    ran("stops", caller, fails=True)
    raise StopIteration(4)


@app.get("/not_ordinary/{name}")
async def not_ordinary(name: str):
    me = ran("not_ordinary", name)
    told = []
    for function in (exits, stops):
        try:
            function(me)
        except (SystemExit, StopIteration) as error:
            told.append(repr(error))
    return told
