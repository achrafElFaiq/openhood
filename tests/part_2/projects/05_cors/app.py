from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import PlainTextResponse
from openhood import openhood

app = FastAPI()
open_to_all = FastAPI()
closed = FastAPI()


@app.get("/books/{n}")
def book(n: int):
    return n


@app.options("/choices/{n}")
def choices(n: int):
    return {"choices": n}


@closed.options("/choices/{n}")
def closed_choices(n: int):
    return {"closed": n}


@open_to_all.get("/books/{n}")
def open_book(n: int):
    return n


@app.get("/last/request")
def last():
    return "last"


open_to_all.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"])
app.mount("/open", open_to_all)
app.mount("/closed", closed)


class CorsExceptClosed(CORSMiddleware):
    """A team's own version: it lets one part of the app answer alone."""

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http" and scope["path"].startswith(("/closed", "/open")):
            return await self.app(scope, receive, send)
        await super().__call__(scope, receive, send)


app.add_middleware(CorsExceptClosed, allow_origins=["https://good.example"], allow_methods=["GET"])


@app.middleware("http")
async def guard(request: Request, call_next):
    if "x-refuse" in request.headers:
        return PlainTextResponse("no", 401)
    return await call_next(request)


openhood(app)
