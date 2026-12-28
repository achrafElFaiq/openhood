"""Middlewares of Starlette's BaseHTTPMiddleware: the rest of the app runs in a task that `call_next` starts."""
from fastapi import FastAPI, Request
from openhood import openhood
from starlette.middleware.base import BaseHTTPMiddleware
from truth import options, ran

app = FastAPI()
openhood(app, **options(__file__))


def leaf(caller):
    return ran("leaf", caller)


class Inner(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        me = ran("Inner.dispatch", request.state.caller)
        request.state.caller = me
        response = await call_next(request)
        leaf(me)
        return response


app.add_middleware(Inner)


@app.middleware("http")
async def outer(request: Request, call_next):
    """The last one added is the first to run."""
    me = ran("outer", request.url.path.rpartition("/")[2])
    leaf(me)
    request.state.caller = me
    return await call_next(request)


@app.get("/async_route/{name}")
async def async_route(name: str, request: Request):
    return leaf(ran("async_route", request.state.caller))


@app.get("/sync_route/{name}")
def sync_route(name: str, request: Request):
    return leaf(ran("sync_route", request.state.caller))
