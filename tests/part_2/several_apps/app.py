"""An app and the app mounted in it are both watched: each has its own list."""
from fastapi import FastAPI
from openhood import openhood

app = FastAPI(title="Whole")
part = FastAPI(title="Part")
openhood(app)
openhood(part)


@app.get("/books/{n}")
def book(n: int):
    return n


@app.get("/last/{n}")
def last(n: int):
    return n


@part.get("/items/{n}")
def item(n: int):
    return n


app.mount("/part", part)
