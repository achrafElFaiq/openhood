"""Routes that last as long as they are asked to, so that runs are spread over time and times are known."""
import time

from fastapi import FastAPI
from openhood import openhood

app = FastAPI(title="Pace")
openhood(app)


@app.get("/wait")
def wait(seconds: float = 0):
    time.sleep(seconds)
    return {}


@app.get("/fail")
def fail(seconds: float = 0):
    time.sleep(seconds)
    raise ValueError("too slow")


@app.get("/never")
def never():
    return {}
