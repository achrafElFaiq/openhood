from contextlib import asynccontextmanager

from fastapi import APIRouter, FastAPI, WebSocket
from fastapi.routing import APIRoute
from openhood import openhood


def number():
    """A new function each time: each route has its own."""

    def give(n: int = 0):
        return n

    return give


@asynccontextmanager
async def lifespan(app):
    app.add_api_route("/at-start/{n}", number())
    yield


app = FastAPI(lifespan=lifespan)
router = APIRouter(prefix="/router")
plugins = APIRouter(prefix="/plugins")
mounted = FastAPI()
app.include_router(plugins)
router.add_api_route("/{n}", number())
mounted.add_api_route("/{n}", number())


async def socket(websocket: WebSocket, n: int):
    await websocket.accept()


ADD = {
    "route": lambda: app.add_api_route("/new/{n}", number()),
    "router": lambda: app.include_router(router),
    "in-included-router": lambda: plugins.add_api_route("/{n}", number()),
    "mount": lambda: app.mount("/mounted", mounted),
    "in-mounted": lambda: mounted.add_api_route("/more/{n}", number()),
    "websocket": lambda: app.add_api_websocket_route("/socket/{n}", socket),
    "first": lambda: app.router.routes.insert(0, APIRoute("/new/9", number())),
}


@app.post("/add/{what}")
async def add(what: str):
    ADD[what]()


@app.post("/remove/{what}")
async def remove(what: str):
    """The list of routes is replaced by a new one."""
    app.router.routes = [r for r in app.router.routes if getattr(r, "path", "") != f"/{what}/{{n}}"]


@app.get("/last/request")
def last():
    return "last"


openhood(app)
