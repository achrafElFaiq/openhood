from fastapi import FastAPI, Request, Response
from fastapi.responses import PlainTextResponse, StreamingResponse
from openhood import openhood
from starlette.applications import Starlette
from starlette.endpoints import HTTPEndpoint
from starlette.routing import Route

app = FastAPI()
openhood(app)
mounted = FastAPI()


@app.api_route("/both/{n}", methods=["GET", "HEAD"])
def both(n: int):
    return n


@app.get("/get-only/{n}")
def get_only(n: int):
    return n


@app.get("/mixed/{n}")
def mixed(n: int):
    return n


@app.head("/mixed/{number}")
def mixed_head(number: int):
    return Response()


@app.api_route("/stream/{n}", methods=["GET", "HEAD"])
def stream(n: int):
    return StreamingResponse(iter(["a", "b"]))


@app.api_route("/crash/{n}", methods=["GET", "HEAD"])
def crash(n: int):
    raise RuntimeError("crash")


@mounted.api_route("/both/{n}", methods=["GET", "HEAD"])
def mounted_both(n: int):
    return n


@mounted.get("/get-only/{n}")
def mounted_get_only(n: int):
    return n


async def simple(request):
    return PlainTextResponse("simple")


async def thing(request):
    return PlainTextResponse("thing")


class Desk(HTTPEndpoint):
    async def get(self, request):
        return PlainTextResponse("desk")


class OwnHead(HTTPEndpoint):
    async def head(self, request):
        return PlainTextResponse("", 299)


app.add_route("/starlette/{n}", simple)
app.router.routes += [Route("/desk/{n}", Desk), Route("/own-head/{n}", OwnHead)]
app.mount("/mounted", mounted)
app.mount("/old", Starlette(routes=[Route("/things/{n}", thing)]))


@app.middleware("http")
async def refuse(request: Request, call_next):
    if "x-refuse" in request.headers:
        return PlainTextResponse("no", 401)
    return await call_next(request)


@app.get("/last/request")
def last():
    return "last"

