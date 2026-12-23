from fastapi import FastAPI, Request, WebSocket
from fastapi.responses import PlainTextResponse
from openhood import openhood

app = FastAPI()
shop = FastAPI()
deep = FastAPI()
openhood(app)


@app.get("/shops/{id}")
def one_shop(id: int):
    return id


@shop.get("/items/{id}")
def item(id: int):
    return id


@deep.get("/items/{id}")
def deep_item(id: int):
    return id


@shop.websocket("/live/{id}")
async def live(websocket: WebSocket, id: int):
    await websocket.accept()
    await websocket.close()


@app.middleware("http")
async def refuse(request: Request, call_next):
    if "x-refuse" in request.headers:
        return PlainTextResponse("no", 401)
    return await call_next(request)


@app.get("/last/request")
def last():
    return "last"


shop.mount("/deep/{id}", deep)
app.mount("/shops/{id}", shop)
