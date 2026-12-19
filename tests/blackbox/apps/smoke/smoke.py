import os
from fastapi import FastAPI
from openhood import openhood
app = FastAPI()
def double(n):
    x = 5
    x = 7
    return n * 2 + x
@app.get("/hello/{n}")
def hello(n: int, q: str = "a"):
    r = double(n)
    return {"r": r, "q": q}
openhood(app, port=int(os.environ.get("DASH_PORT", "9101")))
