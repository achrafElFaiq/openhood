"""Middlewares written as plain ASGI classes: the route runs in the same task, below them."""
from fastapi import FastAPI, Request
from openhood import openhood
from truth import options, ran

app = FastAPI()
openhood(app, **options(__file__))


def leaf(caller):
    return ran("leaf", caller)


class Outer:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        me = ran("Outer.__call__", scope["path"].rpartition("/")[2])

        async def watched_send(message):
            """Called while `Refuses` is still running, below: it is the closest function above."""
            leaf(ran("Outer.__call__.<locals>.watched_send", scope["refuses"]))
            await send(message)

        scope["caller"] = me
        await self.app(scope, receive, watched_send)
        leaf(me)


class Refuses:
    """Answers some requests by itself."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http":
            scope["caller"] = scope["refuses"] = ran("Refuses.__call__", scope["caller"])
            if scope["path"].startswith(("/refused/", "/no_route/")):
                await send({"type": "http.response.start", "status": 403, "headers": []})
                return await send({"type": "http.response.body", "body": b"no"})
        await self.app(scope, receive, send)


app.add_middleware(Refuses)
app.add_middleware(Outer)


@app.get("/refused/{name}")
async def refused(name: str):
    ran("refused", name)


@app.get("/async_route/{name}")
async def async_route(name: str, request: Request):
    return leaf(ran("async_route", request.scope["caller"]))


@app.get("/sync_route/{name}")
def sync_route(name: str, request: Request):
    return leaf(ran("sync_route", request.scope["caller"]))
