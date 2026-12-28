"""Functions of one file that have the same name: written twice, in two classes, a property and its setter, wrappers, lambdas."""
import functools
import os
from pathlib import Path

from fastapi import FastAPI
from notebook import noted
from openhood import openhood

app = FastAPI()


def same(n):
    return noted(n + 1, n=n)


old_same = same


def same(n):  # noqa: F811
    return noted(n + 100, n=n)


class Cat:
    def talk(self, n):
        return noted("meow" * n, n=n)


class Dog:
    def talk(self, n):
        return noted("woof" * n, n=n)


class Box:
    _size = 0

    @property
    def size(self):
        return noted(self._size)

    @size.setter
    def size(self, value):
        self._size = value
        noted(None, value=value)


def twice(function):
    @functools.wraps(function)
    def wrapper(n):
        return noted(function(n) * 2, n=n)
    return wrapper


@twice
def plus_one(n):
    return noted(n + 1, n=n)


@twice
def plus_ten(n):
    return noted(n + 10, n=n)


def make(kind):
    if kind == "short":
        def made(n):
            return noted("s" * n, n=n)
    else:
        def made(n):
            return noted("long" * n, n=n)
    return made


@app.get("/same/{n}")
def everything(n: int):
    box = Box()
    box.size = n
    results = [old_same(n), same(n), Cat().talk(n), Dog().talk(n), box.size, plus_one(n), plus_ten(n), make("short")(n), make("long")(n)]
    return noted(len(results), n=n)


openhood(app, port=int(os.environ["DASHBOARD_PORT"]), root=Path(__file__).parent)
