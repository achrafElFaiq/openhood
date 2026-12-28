from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI
from openhood import openhood


@asynccontextmanager
async def lifespan(app):
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://inside") as client:
        await client.get("/books/1")
    yield


app = FastAPI(lifespan=lifespan)


@app.get("/books/{n}")
def book(n: int):
    return n


@app.get("/last/request")
def last():
    return "last"


openhood(app)
