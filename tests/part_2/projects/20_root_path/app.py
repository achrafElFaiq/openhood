from fastapi import FastAPI, Request, WebSocket
from fastapi.responses import PlainTextResponse
from openhood import openhood

app = FastAPI(root_path="/api/v1")
part = FastAPI()


@app.get("/books/{n}")
def book(n: int):
    return n


@part.get("/items/{n}")
def item(n: int):
    return n


@app.websocket("/live/{n}")
async def live(websocket: WebSocket, n: int):
    await websocket.accept()


@app.middleware("http")
async def refuse(request: Request, call_next):
    if "x-refuse" in request.headers:
        return PlainTextResponse("no", 401)
    return await call_next(request)


@app.get("/last/request")
def last():
    return "last"


app.mount("/part", part)
openhood(app)
