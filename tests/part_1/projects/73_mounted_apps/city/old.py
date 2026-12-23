from starlette.applications import Starlette
from starlette.endpoints import HTTPEndpoint, WebSocketEndpoint
from starlette.responses import JSONResponse, PlainTextResponse
from starlette.routing import Mount, Route, WebSocketRoute


async def buses(request):
    """The buses of a line."""
    return JSONResponse([])


def stop(request):
    return PlainTextResponse("stop")


class Tickets(HTTPEndpoint):
    """Buy and list tickets."""

    async def get(self, request):
        return JSONResponse([])

    async def post(self, request):
        return JSONResponse({})


class Positions(WebSocketEndpoint):
    encoding = "json"


class Maps:
    async def __call__(self, scope, receive, send):
        await PlainTextResponse("map")(scope, receive, send)


old = Starlette(
    routes=[
        Route("/lines/{line}/buses", buses),
        Route("/stops/{stop:int}", stop, methods=["POST", "DELETE"]),
        Route("/tickets", Tickets),
        Route("/map", Maps()),
        WebSocketRoute("/positions", Positions),
        Mount("/deep", routes=[Mount("/er", routes=[Route("/stop", stop, name="deep")])]),
    ]
)
