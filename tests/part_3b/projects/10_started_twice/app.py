"""The same process starts this app several times. The other files here are the scripts that do it."""
import os
from pathlib import Path

from fastapi import FastAPI
from openhood import openhood

app = FastAPI()


def add_one(n):
    return n + 1


@app.get("/add/{n}")
def add(n: int):
    return add_one(n)


openhood(app, port=int(os.environ["DASHBOARD_PORT"]), root=Path(__file__).parent)
