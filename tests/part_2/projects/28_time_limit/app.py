import asyncio

from fastapi import FastAPI, HTTPException
from fastapi.responses import PlainTextResponse
from openhood import openhood

app = FastAPI()
NEVER = asyncio.Event()


@app.get("/stuck/{n}")
async def stuck(n: int):
    await NEVER.wait()


@app.get("/patient/{n}")
async def patient(n: int):
    try:
        await asyncio.wait_for(NEVER.wait(), 0.05)
    except TimeoutError:
        raise HTTPException(503) from None


@app.get("/last/request")
def last():
    return "last"


class Limit:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if not scope.get("path", "").startswith("/stuck/"):
            return await self.app(scope, receive, send)
        try:
            await asyncio.wait_for(self.app(scope, receive, send), 0.5)
        except TimeoutError:
            await PlainTextResponse("too slow", 504)(scope, receive, send)


app.add_middleware(Limit)
openhood(app)
