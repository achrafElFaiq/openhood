"""Three middlewares of different kinds. The header x-do says which one acts, and how."""
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse, PlainTextResponse
from openhood import openhood
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.middleware.gzip import GZipMiddleware
from starlette.middleware.trustedhost import TrustedHostMiddleware

app = FastAPI()
attempts = {}


class Inner:
    """A plain ASGI middleware, the closest to the routes."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        action = dict(scope.get("headers", [])).get(b"x-do", b"").decode()
        if action == "inner-refuse":
            return await PlainTextResponse("inner says no", 403)(scope, receive, send)
        if action == "inner-crash":
            raise RuntimeError("inner")
        if action == "copy-scope":
            return await self.app(dict(scope), receive, send)
        if action == "try-again":
            return await self.twice(scope, receive, send)
        await self.app(scope, receive, send)

    async def twice(self, scope, receive, send):
        """Call the route, forget its answer, call it again."""

        async def forget(message):
            pass

        await self.app(dict(scope), receive, forget)
        await self.app(dict(scope), receive, send)


class Middle(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        action = request.headers.get("x-do")
        if action == "middle-refuse":
            return JSONResponse({"no": True}, 401)
        response = await call_next(request)
        if action == "change-status":
            return PlainTextResponse("changed", 418)
        response.headers["x-middle"] = "seen"
        return response


app.add_middleware(Inner)
app.add_middleware(GZipMiddleware, minimum_size=10)
app.add_middleware(Middle)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1"])


@app.middleware("http")
async def outer(request: Request, call_next):
    action = request.headers.get("x-do")
    if action == "outer-refuse":
        return PlainTextResponse("outer says no", 429)
    if action == "outer-crash":
        raise RuntimeError("outer")
    if action == "outer-redirect":
        return PlainTextResponse("", 308, {"location": "/elsewhere"})
    if action == "crash-after":
        await call_next(request)
        raise RuntimeError("after the route")
    return await call_next(request)


@app.get("/books/{n}")
def book(n: int):
    attempts[n] = attempts.get(n, 0) + 1
    return {"book": n, "attempts": attempts[n], "text": "long enough to be compressed"}


@app.post("/books/{n}")
def missing(n: int):
    raise HTTPException(404, "no such book")


@app.get("/last/request")
def last():
    return "last"


openhood(app)
