from fastapi import APIRouter, Depends, FastAPI, WebSocket, WebSocketException
from openhood import openhood
from starlette.endpoints import WebSocketEndpoint
from starlette.responses import JSONResponse

app = FastAPI()
mounted = FastAPI()


async def key(websocket: WebSocket):
    if websocket.query_params.get("key") != "yes":
        raise WebSocketException(1008)


def make_router():
    """Each place gets its own functions."""
    router = APIRouter()

    @router.websocket("/echo/{n}")
    async def echo(websocket: WebSocket, n: int):
        await websocket.accept()
        async for text in websocket.iter_text():
            await websocket.send_text(f"{n} {text}")

    @router.websocket("/refused/{n}")
    async def refused(websocket: WebSocket, n: int):
        await websocket.close(1008)

    return router


@app.websocket("/goodbye/{n}")
async def goodbye(websocket: WebSocket, n: int):
    await websocket.accept()
    await websocket.send_text("goodbye")
    await websocket.close(3001)


@app.websocket("/denied/{n}")
async def denied(websocket: WebSocket, n: int):
    await websocket.send_denial_response(JSONResponse({"pay": True}, 402))


@app.websocket("/crash-before/{n}")
async def crash_before(websocket: WebSocket, n: int):
    raise RuntimeError("before")


@app.websocket("/crash-after/{n}")
async def crash_after(websocket: WebSocket, n: int):
    await websocket.accept()
    raise RuntimeError("after")


@app.websocket("/guarded/{n}", dependencies=[Depends(key)])
async def guarded(websocket: WebSocket, n: int):
    await websocket.accept()


@app.websocket("/both/{n}")
async def both(websocket: WebSocket, n: int):
    await websocket.accept()


@app.websocket("/café/{n}")
async def coffee(websocket: WebSocket, n: int):
    await websocket.accept()


@app.websocket("/chosen/{n}")
async def chosen(websocket: WebSocket, n: int):
    await websocket.accept("new")


@app.websocket_route("/plain/{n}")
async def plain(websocket):
    await websocket.accept()
    await websocket.send_text("plain")
    await websocket.close()


class Class(WebSocketEndpoint):
    encoding = "text"

    async def on_receive(self, websocket, data):
        await websocket.send_text(data)


app.router.add_websocket_route("/class/{n}", Class)


@app.get("/page/{n}")
def page(n: int):
    return n


@app.get("/both/{n}")
def both_page(n: int):
    return n


@app.get("/last/request")
def last():
    return "last"


class Guard:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] == "websocket" and b"x-refuse" in dict(scope["headers"]):
            return await send({"type": "websocket.close", "code": 1008, "reason": ""})
        await self.app(scope, receive, send)


app.add_middleware(Guard)
app.include_router(make_router())
app.include_router(make_router(), prefix="/included")
mounted.include_router(make_router())
app.mount("/mounted", mounted)
openhood(app)
