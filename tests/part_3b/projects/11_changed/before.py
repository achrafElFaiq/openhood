"""The code as it was on the first day. The test copies one of these files as app.py, always in the same folder."""
import os
from pathlib import Path

from fastapi import FastAPI
from openhood import openhood

app = FastAPI()


def first(n):
    return f"first {n}"


def second(n):
    return f"second {n}"


def forgotten(n):
    raise LookupError(f"forgotten {n}")


@app.get("/both/{n}")
def both(n: int):
    return [first(n), second(n)]


@app.get("/fails/{n}")
def fails(n: int):
    try:
        forgotten(n)
    except LookupError:
        return "caught"


openhood(app, port=int(os.environ["DASHBOARD_PORT"]), root=Path(__file__).parent)
