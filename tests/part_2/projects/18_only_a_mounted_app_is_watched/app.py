from fastapi import FastAPI
from openhood import openhood

served = FastAPI()
other = FastAPI()
app = FastAPI()  # the part that is watched


@app.get("/books/{n}")
def book(n: int):
    return n


@app.get("/last/request")
def last():
    return "last"


@served.get("/books/{n}")
def served_book(n: int):
    return n


@other.get("/books/{n}")
def other_book(n: int):
    return n


openhood(app)
served.mount("/part", app)
served.mount("/other", other)
app = served
