from fastapi import FastAPI, WebSocket
from fastapi.responses import PlainTextResponse
from openhood import openhood

app = FastAPI()


@app.get("/books/{n}")
def book(n: int):
    return n


@app.websocket("/live/{n}")
async def live(websocket: WebSocket, n: int):
    await websocket.accept()


@app.get("/last/request")
def last():
    return "last"


class Layer:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        action = dict(scope.get("headers", [])).get(b"x-layer")
        if action == b"refuse":
            return await PlainTextResponse("the layer says no", 403)(scope, receive, send)
        await self.app(dict(scope) if action == b"copy" else scope, receive, send)


openhood(app)
app = Layer(app)
