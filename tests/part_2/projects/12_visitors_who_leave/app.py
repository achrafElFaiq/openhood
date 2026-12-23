"""The visitor goes away: while the answer is written, before it, or while sending the body."""
import asyncio

from fastapi import APIRouter, FastAPI, Request
from fastapi.responses import StreamingResponse
from openhood import openhood

app = FastAPI()
through = FastAPI()
arrived, released = {}, {}


def event(events, n):
    return events.setdefault(n, asyncio.Event())


def make_routes():
    """Each app gets its own functions."""
    routes = APIRouter()

    @routes.get("/endless/{n}")
    async def endless(n: int):
        async def lines():
            while True:
                yield "line\n"
                await asyncio.sleep(0.005)

        return StreamingResponse(lines(), 206)

    @routes.get("/endless-sync/{n}")
    def endless_sync(n: int):
        def lines():
            while True:
                yield "line\n" * 1000

        return StreamingResponse(lines())

    @routes.get("/slow/{n}")
    async def slow(n: int):
        event(arrived, n).set()
        await event(released, n).wait()
        return n

    @routes.post("/upload/{n}")
    async def upload(n: int, request: Request):
        async for piece in request.stream():
            event(arrived, n).set()
        return n

    @routes.get("/wait/{n}")
    async def wait(n: int):
        """Answers once the request n is inside its route."""
        await event(arrived, n).wait()
        return "it is there"

    @routes.get("/release/{n}")
    async def release(n: int):
        event(released, n).set()
        return "go on"

    return routes


@app.get("/last/request")
def last():
    return "last"


@through.middleware("http")
async def pass_on(request, call_next):
    return await call_next(request)


app.include_router(make_routes())
through.include_router(make_routes())
app.mount("/through", through)
openhood(app)
