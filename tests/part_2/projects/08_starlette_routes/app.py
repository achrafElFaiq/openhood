"""Routes written the Starlette way, on a FastAPI app."""
from fastapi import APIRouter, FastAPI
from openhood import openhood
from starlette.endpoints import HTTPEndpoint
from starlette.responses import PlainTextResponse
from starlette.routing import Route


async def simple(request):
    return PlainTextResponse(str(request.path_params["n"]))


class Desk(HTTPEndpoint):
    async def get(self, request):
        return PlainTextResponse("desk")

    def post(self, request):
        return PlainTextResponse("written", 201)


class Raw:
    async def __call__(self, scope, receive, send):
        await PlainTextResponse("raw " + scope["method"])(scope, receive, send)


async def last(request):
    return PlainTextResponse("last")


app = FastAPI(routes=[Route("/given/{n:int}", simple), Route("/last/request", last)])
app.add_route("/added/{n}", simple, methods=["GET", "PUT"])
app.router.routes.append(Route("/desk/{n}", Desk))
app.router.routes.append(Route("/raw/{n}", Raw()))
router = APIRouter()
router.add_route("/included/{n}", simple)
app.include_router(router, prefix="/api")
openhood(app)
