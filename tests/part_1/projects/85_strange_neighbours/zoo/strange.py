from fastapi.routing import APIRoute
from starlette.responses import PlainTextResponse
from starlette.routing import BaseRoute, Match


class Silent(str):
    """A text that refuses to be printed once the zoo is open."""

    open = False

    def __repr__(self):
        if self.open:
            raise RuntimeError("no repr")
        return super().__repr__()


class Fallback(BaseRoute):
    """Answers /old/... addresses. It has no path and no function."""

    def matches(self, scope):
        if scope["type"] == "http" and scope["path"].startswith("/old/"):
            return Match.FULL, {}
        return Match.NONE, {}

    async def handle(self, scope, receive, send):
        await PlainTextResponse("moved", 410)(scope, receive, send)


class TimedRoute(APIRoute):
    def get_route_handler(self):
        original = super().get_route_handler()

        async def timed(request):
            response = await original(request)
            response.headers["x-timed"] = "yes"
            return response

        return timed


class NoName:
    __slots__ = ()

    def __call__(self, cage: int):
        return cage

    def __getattr__(self, name):
        raise AttributeError(name)
