"""Dependencies are called by the framework: nobody of the project."""
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException
from openhood import openhood
from pydantic import BaseModel, field_validator
from truth import options, ran

app = FastAPI()
openhood(app, **options(__file__))


def leaf(caller):
    return ran("leaf", caller)


def sync_one(name: str):
    return leaf(ran("sync_one", name))


async def async_one(name: str):
    return leaf(ran("async_one", name))


@app.get("/simple/{name}")
async def simple(name: str, first: Annotated[str, Depends(sync_one)], second: Annotated[str, Depends(async_one)]):
    return [first, second, leaf(ran("simple", name))]


def sync_yield(name: str):
    me = ran("sync_yield", name)
    yield leaf(me)
    leaf(me)


async def async_yield(name: str):
    me = ran("async_yield", name)
    yield leaf(me)
    leaf(me)


@app.get("/with_yield/{name}")
async def with_yield(name: str, first: Annotated[str, Depends(sync_yield)], second: Annotated[str, Depends(async_yield)]):
    return [first, second, leaf(ran("with_yield", name))]


@app.get("/with_yield_and_def/{name}")
def with_yield_and_def(name: str, first: Annotated[str, Depends(sync_yield)], second: Annotated[str, Depends(async_yield)]):
    return [first, second, leaf(ran("with_yield_and_def", name))]


def base(name: str):
    return ran("base", name)


def middle(name: str, below: Annotated[str, Depends(base)]):
    ran("middle", name)
    return below


def fresh(name: str, below: Annotated[str, Depends(base, use_cache=False)]):
    ran("fresh", name)
    return below


@app.get("/nested/{name}")
async def nested(name: str, one: Annotated[str, Depends(middle)], two: Annotated[str, Depends(base)], three: Annotated[str, Depends(fresh)]):
    """`base` is kept by the framework for one and two, and runs again for three."""
    ran("nested", name)
    return [one, two, three]


class Pager:
    def __init__(self, name: str, page: int = 1):
        self.page = page
        ran("Pager.__init__", name)


class Checker:
    def __call__(self, name: str):
        return ran("Checker.__call__", name)


@app.get("/classes/{name}")
async def classes(name: str, pager: Annotated[Pager, Depends()], checked: Annotated[str, Depends(Checker())]):
    ran("classes", name)
    return [pager.page, checked]


def refuses(name: str):
    ran("refuses", name, fails=True)
    raise HTTPException(403, "planned")


@app.get("/refused/{name}", dependencies=[Depends(sync_one), Depends(refuses)])
async def refused(name: str):
    ran("refused", name)


def told_of_the_error(name: str):
    me = ran("told_of_the_error", name, fails=True)
    try:
        yield
    except ValueError:
        leaf(me)
        raise


@app.get("/error_given_to_the_dependency/{name}", dependencies=[Depends(told_of_the_error)])
async def error_given_to_the_dependency(name: str):
    ran("error_given_to_the_dependency", name, fails=True)
    raise ValueError("planned")


class Book(BaseModel):
    caller: str
    title: str

    @field_validator("title")
    @classmethod
    def check_title(cls, title, info):
        ran("Book.check_title", info.data["caller"])
        return title


@app.post("/body/{name}")
async def body(name: str, book: Book):
    """The first check is made by the framework, the second by the route."""
    me = ran("body", name)
    return Book(caller=me, title=book.title).title
