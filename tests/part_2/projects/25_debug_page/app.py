from fastapi import FastAPI
from openhood import openhood

app = FastAPI(debug=True)


@app.get("/books/{n}")
def book(n: int):
    return n


@app.get("/crash/{n}")
def crash(n: int):
    raise RuntimeError("crash")


@app.get("/last/request")
def last():
    return "last"


openhood(app)
