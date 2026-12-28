from fastapi import APIRouter, FastAPI, Request
from fastapi.responses import PlainTextResponse
from fastapi.routing import APIRoute
from openhood import openhood


class Company(FastAPI):
    """An app that adds a header to what it receives and keeps its own middleware stack."""

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http":
            scope["headers"] = [*scope["headers"], (b"x-company", b"yes")]
        await super().__call__(scope, receive, send)

    def build_middleware_stack(self):
        stack = super().build_middleware_stack()

        async def outermost(scope, receive, send):
            await stack(scope, receive, send)

        return outermost


class Timed(APIRoute):
    def get_route_handler(self):
        handle = super().get_route_handler()

        async def timed(request):
            response = await handle(request)
            response.headers["x-timed"] = "yes"
            return response

        return timed


def give(n: int):
    return n


app = Company()
app.router.route_class = Timed
timed = APIRouter(route_class=Timed)
kept = []


def keep(path):
    """The team's own decorator: routes are kept in a list, added at the end."""
    return lambda function: kept.append((path, function)) or function


@app.get("/books/{n}")
def book(n: int):
    return n


@timed.get("/timed/{n}")
def timed_route(n: int):
    return n


@keep("/kept/{n}")
def kept_route(n: int):
    return n


@app.middleware("http")
async def refuse(request: Request, call_next):
    if "x-refuse" in request.headers:
        return PlainTextResponse("no", 401)
    return await call_next(request)


@app.get("/last/request")
def last():
    return "last"


app.include_router(timed)
for path, function in kept:
    app.add_api_route(path, function)
openhood(app)
app.router.routes += [Timed("/in-list/{n}", give)]
