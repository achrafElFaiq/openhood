"""One route per shape of request. Each function writes down what it received and gave, to compare with what is saved."""
import asyncio
import os
import socket
from pathlib import Path

from fastapi import BackgroundTasks, Depends, FastAPI, Form, HTTPException, UploadFile, WebSocket
from fastapi.responses import PlainTextResponse, StreamingResponse
from notebook import noted
from openhood import openhood

app = FastAPI()


def double(n):
    return noted(n * 2, n=n)


def price(title, copies=1):
    return noted(double(copies) + len(title), title=title, copies=copies)


def refuse(reason):
    raise noted(ValueError(f"refused: {reason}"), reason=reason)


def forgive(reason):
    try:
        refuse(reason)
    except ValueError:
        return noted("forgiven", reason=reason)


def add_up(numbers):
    total = 0
    for number in numbers:
        total += number
    return noted(total, numbers=numbers)


def call_service(port, times):
    for _ in range(times):
        socket.create_connection(("127.0.0.1", port)).close()
    return noted("called", port=port, times=times)


def send_mail(to):
    return noted(f"sent to {to}", to=to)


async def fetch(name):
    await asyncio.sleep(0.01)
    return noted(name.upper(), name=name)


def tenant():
    return noted("blue")


@app.get("/books/{id}")
def read_book(id: int, copies: int = 1):
    return noted({"id": id, "price": price("Dune", copies)}, id=id, copies=copies)


@app.get("/search")
def search(q: str = "", tag: str = ""):
    return noted([q, tag], q=q, tag=tag)


@app.post("/orders", status_code=201)
def order(body: dict):
    return noted({"total": add_up(body["numbers"])}, body=body)


@app.post("/form")
def form(name: str = Form(), city: str = Form()):
    return noted({"hello": name}, name=name, city=city)


@app.post("/upload")
async def upload(file: UploadFile):
    content = await file.read()
    return noted({"name": file.filename, "size": len(content)})


@app.get("/stream")
def stream():
    return StreamingResponse((f"part {n}\n" for n in range(double(2))), media_type="text/plain")


@app.api_route("/page", methods=["GET", "HEAD"])
def page():
    return PlainTextResponse("x" * double(50))


@app.delete("/books/{id}", status_code=204)
def delete_book(id: int):
    noted(None, id=id)


@app.get("/crash")
def crash():
    refuse("no reason")


@app.get("/forgiven")
def forgiven():
    return noted(forgive("late"))


@app.get("/missing")
def missing():
    raise noted(HTTPException(404, "no such book"))


@app.post("/signup")
def signup(tasks: BackgroundTasks):
    tasks.add_task(send_mail, "ada")
    return noted("welcome")


@app.get("/together")
async def together():
    return noted(await asyncio.gather(fetch("a"), fetch("b"), fetch("c")))


@app.get("/service/{port}")
def service(port: int):
    call_service(port, 1)
    return noted(call_service(port, 3), port=port)


@app.get("/shop")
def shop(color: str = Depends(tenant)):
    return noted(color, color=color)


@app.get("/endless")
async def endless():
    async def ticks():
        while True:
            yield b"tick\n"
            await asyncio.sleep(0.01)
    return StreamingResponse(ticks(), media_type="text/plain")


def explode(_):
    raise noted(RuntimeError("too late"))


@app.post("/late_failure")
def late_failure(tasks: BackgroundTasks):
    """The answer is sent, then the background task fails."""
    tasks.add_task(explode, 1)
    return noted("sent")


@app.get("/broken_stream")
def broken_stream():
    def parts():
        yield "part 1\n"
        explode(2)
    return StreamingResponse(parts(), media_type="text/plain")


@app.get("/wait")
async def wait():
    while not Path(os.environ["GATE"]).exists():
        await asyncio.sleep(0.01)
    return "the gate is open"


@app.websocket("/chat")
async def chat(websocket: WebSocket):
    await websocket.accept()
    async for text in websocket.iter_text():
        await websocket.send_text(send_mail(text))
    noted(None)


if "WITHOUT_OPENHOOD" not in os.environ:
    openhood(app, port=int(os.environ["DASHBOARD_PORT"]), root=Path(__file__).parent)
