"""An app whose routes are chosen at each start: the names in ROUTES."""
import os

from fastapi import FastAPI
from openhood import openhood

app = FastAPI(title="Changing")
openhood(app)


def answer():
    return {}


for name in os.environ["ROUTES"].split():
    app.get(f"/{name}")(answer)
