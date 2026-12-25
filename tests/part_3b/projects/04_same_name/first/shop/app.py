"""The first of two projects whose folders have the same name."""
import os
from pathlib import Path

from fastapi import FastAPI
from openhood import openhood

app = FastAPI()


@app.get("/first/{n}")
def first(n: int):
    return n


openhood(app, port=int(os.environ["DASHBOARD_PORT"]), root=Path(__file__).parent)
