from pathlib import Path

from fastapi import FastAPI
from openhood import openhood

app = FastAPI(title="Farm")


@app.get("/fields")
def fields():
    return []


openhood(app, root=Path(__file__).parents[2])
