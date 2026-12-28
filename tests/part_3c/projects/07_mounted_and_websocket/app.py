"""An app with a WebSocket route and another app mounted under /inside."""
from fastapi import FastAPI, WebSocket
from openhood import openhood

app = FastAPI(title="Outer")
openhood(app)
inner = FastAPI(title="Inner")


@app.get("/outside")
def outside():
    return {}


@app.websocket("/talk")
async def talk(socket: WebSocket):
    await socket.accept()
    await socket.send_text(await socket.receive_text())
    await socket.close()


@inner.get("/hello")
def hello():
    return {}


app.mount("/inside", inner)
