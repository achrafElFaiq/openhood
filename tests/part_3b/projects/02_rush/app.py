"""Thousands of requests at once, on routes that call 2, 25 and 1,000 functions. The answer is always known in advance."""
import os
from pathlib import Path

from fastapi import FastAPI
from openhood import openhood
from steps import STEPS

app = FastAPI()


@app.get("/few/{n}")
async def few(n: int):
    return STEPS[0](n)


@app.get("/some/{n}")
async def some(n: int):
    return sum(step(n) for step in STEPS)


@app.get("/many/{n}")
def many(n: int):
    return sum(STEPS[i % 24](i) for i in range(999))


@app.get("/worker/{n}")
def worker(n: int):
    return os.getpid()


if "WITHOUT_OPENHOOD" not in os.environ:
    openhood(app, port=int(os.environ["DASHBOARD_PORT"]), root=Path(__file__).parent)
