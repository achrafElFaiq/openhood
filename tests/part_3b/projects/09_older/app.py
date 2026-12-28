"""The app whose requests were saved by OpenHood 0.2.0 in fixtures/older: a small shop. Its functions must not change."""
import os
from pathlib import Path

from fastapi import FastAPI
from openhood import openhood

app = FastAPI()


def price(copies):
    return copies * 7


def refuse(copies):
    raise ValueError(f"only {copies} left 🙂")


@app.get("/buy/{copies}")
def buy(copies: int, name: str = "ada"):
    if copies > 5:
        refuse(copies)
    return {"name": name, "price": price(copies)}


openhood(app, port=int(os.environ["DASHBOARD_PORT"]), root=Path(__file__).parent)
