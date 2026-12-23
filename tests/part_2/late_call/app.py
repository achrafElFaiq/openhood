"""openhood(app) is called too late. MOMENT says when; the answer of /late is the error it raised."""
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from openhood import openhood

MOMENT = os.environ["MOMENT"]


@asynccontextmanager
async def lifespan(app):
    if MOMENT == "lifespan":
        openhood(app)
    yield


app = FastAPI(lifespan=lifespan)


@app.get("/late")
def late():
    try:
        openhood(app)
    except Exception as error:
        return {"error": str(error)}
    return {"error": None}
