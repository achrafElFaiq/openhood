"""Many requests at once: every answer and every line of the list must have its own number."""
import asyncio
import os
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI, HTTPException, Request
from openhood import openhood

TOGETHER = int(os.environ.get("TOGETHER", "0"))
inside = 0
gate = asyncio.Event()


@asynccontextmanager
async def lifespan(app):
    yield
    if "CALL_AT_THE_END" in os.environ:  # the app calls itself while it stops
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://inside") as client:
            await client.post("/numbers/" + os.environ["CALL_AT_THE_END"])


app = FastAPI(lifespan=lifespan)
openhood(app)


@app.get("/together/{n}")
async def together(n: int):
    """Nobody is answered before TOGETHER requests are inside: they really are all there at the same time."""
    global inside
    inside += 1
    if inside == TOGETHER:
        gate.set()
    await gate.wait()
    return n


@app.post("/numbers/{n}")
async def number(n: int, request: Request):
    body = await request.body()
    await asyncio.sleep(0)
    if n % 3 == 0:
        raise HTTPException(404, n)
    return {"n": n, "body": body.decode()}


@app.get("/last/{n}")
def last(n: int):
    return n
