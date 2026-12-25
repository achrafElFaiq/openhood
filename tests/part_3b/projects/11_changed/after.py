"""The next day: `second` has the place of `first` and takes one more argument, `forgotten` is gone, and another function
handles /both. Everything moved."""
import os
from pathlib import Path

from fastapi import FastAPI
from openhood import openhood

app = FastAPI()


def second(n, more=""):
    return f"new second {n}{more}"


def helper(n):
    return first(n)


def first(n):
    return f"new first {n}"


@app.get("/fails/{n}")
def fails(n: int):
    return "nothing fails any more"


@app.get("/both/{n}")
async def both_of_them(n: int):
    return [helper(n), second(n, more="!")]


openhood(app, port=int(os.environ["DASHBOARD_PORT"]), root=Path(__file__).parent)
