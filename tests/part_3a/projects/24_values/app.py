"""Values that are hard to turn into text. The answer tells the methods of the objects that somebody else called."""
import asyncio

from fastapi import FastAPI
from openhood import openhood
from strange_values import HOSTILE, LAZY, ORDINARY, TOUCHED
from truth import options, ran

app = FastAPI()
openhood(app, **options(__file__))


def take(caller, value):
    ran("take", caller)


def give(caller, value):
    ran("give", caller)
    return value


def keep(caller, box):
    ran("keep", caller)
    inside = box[0]
    return [inside]


class Project:
    """A class of the project whose text costs something."""

    def __init__(self, caller):
        ran("Project.__init__", caller)
        self.request = caller.partition("#")[0]

    def __repr__(self):
        TOUCHED[self.request].append("__repr__")
        return "a project"

    def __len__(self):
        TOUCHED[self.request].append("__len__")
        return 3


@app.get("/class_of_the_project/{name}")
def class_of_the_project(name: str):
    me = ran("class_of_the_project", name)
    value = Project(me)
    take(me, value)
    give(me, value)
    keep(me, [value])
    return TOUCHED.pop(name, [])


@app.get("/hostile/{kind}/{name}")
def hostile_(kind: str, name: str):
    me = ran("hostile_", name)
    value = HOSTILE[kind](name)
    take(me, value)
    give(me, value)
    keep(me, [value])
    touched = TOUCHED.pop(name, [])  # read before doing anything else with the value
    base = type(value).__mro__[1]
    left = base.__len__(value) if base in (list, dict) else None
    return {"touched": touched, "left": left}


@app.get("/ordinary/{kind}/{name}")
def ordinary(kind: str, name: str):
    me = ran("ordinary", name)
    value = ORDINARY[kind]()
    take(me, value)
    give(me, value)
    keep(me, [value])


@app.get("/lazy/{kind}/{name}")
def lazy(kind: str, name: str):
    """What was given to the functions can still be read, whole."""
    me = ran("lazy", name)
    value = LAZY[kind]()
    take(me, value)
    give(me, value)
    keep(me, [value])
    return [int(item) for item in value]


@app.get("/never_awaited/{name}")
def never_awaited(name: str):
    me = ran("never_awaited", name)
    value = asyncio.sleep(0)
    take(me, value)
    give(me, value)
    value.close()


class BadError(Exception):
    def __str__(self):
        raise ValueError("no text")

    __repr__ = __str__


def fail(caller, error):
    ran("fail", caller, fails=True)
    raise error


@app.get("/error_without_a_text/{name}")
def error_without_a_text(name: str):
    me = ran("error_without_a_text", name)
    try:
        fail(me, BadError())
    except BadError:
        take(me, 1)


# What is shown is the value of the moment


def grow(caller, items):
    ran("grow", caller)
    items.append("added-by-grow")
    items[0]["deep"] = "changed-by-grow"
    return items


@app.get("/changed_later/{name}")
async def changed_later(name: str):
    me = ran("changed_later", name)
    items = grow(me, [{"deep": "original"}, "first"])
    items.append("added-by-the-route")
    return items


class Counter:
    def __init__(self, caller, start):
        ran("Counter.__init__", caller)
        self.value = start

    def move(self, caller, *steps, times=2, **options):
        ran("Counter.move", caller)
        self.value += sum(steps) * times
        return self.value

    @classmethod
    def make(cls, caller, start=41):
        return cls(ran("Counter.make", caller), start)


@app.get("/names_of_the_arguments/{name}")
async def names_of_the_arguments(name: str):
    me = ran("names_of_the_arguments", name)
    return Counter.make(me).move(me, 7, 8, colour="blue")


def rebinds(caller, text):
    ran("rebinds", caller)
    text = text.upper() + "-REBOUND"
    return "done"


def three(caller):
    ran("three", caller)
    yield "item-of-three"


@app.get("/other_values/{name}")
async def other_values(name: str):
    me = ran("other_values", name)
    rebinds(me, "original-text")
    return list(three(me))
