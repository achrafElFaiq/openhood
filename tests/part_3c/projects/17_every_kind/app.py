"""An app whose runs hold every kind of data: models, forms, files, secrets, texts, streams, a WebSocket, errors, outside calls."""
import asyncio
import threading

import httpx
from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile, WebSocket
from fastapi.responses import HTMLResponse, JSONResponse, PlainTextResponse, Response, StreamingResponse
from openhood import openhood
from pydantic import BaseModel

app = FastAPI(title="Every kind")
openhood(app)
GATES = {}


def gate_of(name):
    return GATES.setdefault(name, threading.Event())


class Address(BaseModel):
    street: str
    number: int


class Order(BaseModel):
    name: str
    quantity: int
    address: Address


class Receipt(BaseModel):
    total: float
    lines: list[str]


@app.post("/order")
def order(order: Order) -> Receipt:
    return Receipt(total=order.quantity * 1.5, lines=[order.name, order.address.street])


@app.get("/items/{item}")
def read_item(item: str, size: int = 1, word: str = ""):
    return {"item": item, "size": size, "word": word}


@app.post("/json")
async def any_json(request: Request):
    return {"received": await request.json()}


@app.post("/form")
def form(name: str = Form(), age: int = Form(30)):
    return {"name": name, "age": age}


@app.post("/upload")
def upload(file: UploadFile = File(), title: str = Form("none")):
    return {"name": file.filename, "size": len(file.file.read()), "title": title}


@app.post("/login")
def login(credentials: dict):
    check_password(credentials["password"])
    return {"user": credentials["user"], "token": "-".join(["answer", "secret", "42"])}


def check_password(password):
    return len(password)


@app.get("/nothing")
def nothing():
    return Response(status_code=204)


@app.get("/text")
def text():
    return PlainTextResponse("first line\n  second <b>line</b>")


@app.get("/html")
def html():
    return HTMLResponse("<script>window.attacked = true</script><h1>Title</h1>")


@app.get("/image")
def image():
    return Response(bytes(range(70)), media_type="image/png")


@app.get("/stream")
def stream():
    return StreamingResponse((f"part {number}\n" for number in range(5)), media_type="text/plain")


@app.get("/big")
def big(size: int):
    return {"text": "start " + "x" * size + " end"}


@app.get("/numbers")
def numbers():
    return Response('{"price": 6.0, "id": 12345678901234567890}', media_type="application/json")


# Errors


@app.get("/crash")
def crash(word: str = "this"):
    return broken(word)


def broken(word):
    raise ValueError(f"cannot use {word}")


@app.get("/handled")
def handled():
    try:
        broken("that")
    except ValueError:
        return "saved"


@app.get("/refused")
def refused():
    raise HTTPException(409, "already here")


@app.get("/five-errors")
def five_errors():
    for error in [ValueError, KeyError, TypeError, IndexError, LookupError]:
        try:
            fail(error)
        except error:
            pass
    return "survived"


def fail(error):
    raise error("one of five")


# Outside calls


@app.get("/outside")
def outside(ports: str, times: int = 1):
    for port in ports.split(","):
        for _ in range(times):
            fetch(port)
    return "fetched"


def fetch(port):
    return httpx.get(f"http://localhost:{port}/stock", timeout=None, trust_env=False).json()


# Runs that last


@app.get("/wait/{gate}")
def wait(gate: str):
    first_step()
    return hold(gate)


def first_step():
    return 1


def hold(gate):
    print(f"holding {gate}", flush=True)
    gate_of(gate).wait()
    return gate


@app.get("/open/{gate}")
def open_gate(gate: str):
    gate_of(gate).set()
    return "open"


@app.get("/drops/{gate}")
def drops(gate: str):
    """Sends a piece again and again until /open is called with the same name, or until the client leaves."""

    async def pieces():
        while not gate_of(gate).is_set():
            yield "drop\n"
            await asyncio.sleep(0.01)

    return StreamingResponse(pieces(), media_type="text/plain")


@app.websocket("/talk/{room}")
async def talk(websocket: WebSocket, room: str):
    await websocket.accept()
    words = await websocket.receive_text()
    await websocket.send_text(answer_to(words))
    await websocket.close()


def answer_to(words):
    return words.upper()


@app.get("/strange/{word:path}")
def strange(word: str):
    return JSONResponse({word: word})
