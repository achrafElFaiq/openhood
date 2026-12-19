import os, sys, asyncio
from contextlib import asynccontextmanager
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
import helpers

@asynccontextmanager
async def lifespan(app):
    helpers.truth("startup", 0)
    yield
    helpers.truth("shutdown", 0)

app = FastAPI(title="shop", lifespan=lifespan)

class Item(BaseModel):
    n: int

@app.get("/item/{n}")
def item(n: int):
    helpers.truth("item", n)
    return {"n": n, "price": helpers.price(n)}

@app.post("/order")
async def order(it: Item):
    helpers.truth("order", it.n)
    return {"next": await helpers.slow_step(it.n)}

@app.get("/up/{n}")
def up(n: int):
    helpers.truth("up", n)
    return {"got": helpers.call_upstream(n)}

@app.get("/fail/{n}")
def fail(n: int):
    helpers.truth("fail", n)
    helpers.explode(n)

@app.get("/stream/{n}")
async def stream(n: int, gap: float = 0.02):
    helpers.truth("stream", n)
    return StreamingResponse(helpers.tokens(n, gap), media_type="text/plain")

@app.get("/slow/{n}")
async def slow(n: int, secs: float = 1.0):
    helpers.truth("slow", n)
    await asyncio.sleep(secs)
    return {"slow": helpers.price(n)}

@app.get("/die/{n}")
def die(n: int):
    helpers.truth("die", n)
    os._exit(3)

@app.get("/loop")
async def loop_name():
    return {"loop": type(asyncio.get_running_loop()).__module__.split(".")[0]}

@app.websocket("/ws/{n}")
async def ws(sock: WebSocket, n: int):
    helpers.truth("ws", n)
    await sock.accept()
    try:
        while True:
            m = await sock.receive_text()
            await sock.send_text(helpers.answer_to(m))
    except WebSocketDisconnect:
        helpers.truth("wsclose", n)

if os.environ.get("USE_OPENHOOD", "1") == "1":
    from openhood import openhood
    openhood(app, port=int(os.environ["DASH"]))
