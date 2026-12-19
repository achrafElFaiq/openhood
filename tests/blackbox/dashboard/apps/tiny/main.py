import os
from fastapi import FastAPI
from openhood import openhood
app = FastAPI()

def inner():
    raise KeyError("x")

@app.get("/a")
def a():
    try:
        inner()
    except KeyError:
        return 1

openhood(app, port=int(os.environ["DASH_PORT"]))
