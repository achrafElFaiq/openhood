import asyncio
import os
from email import message_from_bytes, policy
from urllib.parse import parse_qs

from fastapi import (FastAPI, APIRouter, BackgroundTasks, Depends, HTTPException,
                     Request, WebSocket, Form, File, UploadFile)
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel, field_validator

app = FastAPI()
outer = APIRouter(prefix="/v1")
inner = APIRouter(prefix="/nested")


@app.middleware("http")
async def gate(request, call_next):
    if request.url.path == "/early":
        return JSONResponse("blocked", 403)
    return await call_next(request)


@app.get("/early")
async def bypassed():
    return "wrong"


async def original():
    return "wrong"


def release():
    pass


async def replacement():
    try:
        yield "override"
    finally:
        release()


app.dependency_overrides[original] = replacement


@inner.get("/{number}")
async def nested(number: int, a=Depends(original), b=Depends(original)):
    return [number, a, b]


outer.include_router(inner)
app.include_router(outer)


async def authenticate():
    raise HTTPException(401, "denied")


@app.get("/auth")
async def protected(user=Depends(authenticate)):
    return user


class Payload(BaseModel):
    n: int

    @field_validator("n")
    @classmethod
    def positive(cls, n):
        if n < 1:
            raise ValueError("positive only")
        return n + 1


@app.post("/validate")
async def validate_item(item: Payload):
    return item.n


class FixtureFault(Exception):
    pass


@app.exception_handler(FixtureFault)
async def translate(request, exc):
    return JSONResponse("translated", 409)


@app.get("/fault/{mode}")
async def fault(mode: str):
    try:
        raise FixtureFault("synthetic")
    except FixtureFault:
        if mode == "again":
            raise
        return "caught"


async def branch(n, barrier):
    await barrier.wait()
    await asyncio.sleep(.1)
    return n


@app.get("/parallel")
async def parallel():
    barrier = asyncio.Barrier(2)
    return await asyncio.gather(branch(1, barrier), branch(2, barrier))


async def later():
    await asyncio.sleep(.02)
    app.state.completed = True


@app.get("/queue")
async def enqueue(tasks: BackgroundTasks):
    tasks.add_task(later)
    return "scheduled"


def cleanup():
    app.state.closed = True


async def chunks():
    try:
        yield b"first\n"
        await asyncio.sleep(15)
        yield b"last\n"
    finally:
        cleanup()


@app.get("/stream")
async def stream():
    return StreamingResponse(chunks(), media_type="text/plain")


@app.get("/state")
async def state():
    return [getattr(app.state, k, False) for k in ("completed", "closed")]


def echo(value):
    return value.upper()


@app.websocket("/socket")
async def socket_session(ws: WebSocket):
    await ws.accept()
    for _ in range(2):
        await ws.send_text(echo(await ws.receive_text()))
    await ws.close()


try:
    import python_multipart
except ImportError:
    @app.post("/form")
    async def submit(request: Request):
        return parse_qs((await request.body()).decode())["note"][0]

    @app.post("/upload")
    async def upload(request: Request):
        header = f"Content-Type: {request.headers['content-type']}\r\n\r\n"
        msg = message_from_bytes(header.encode() + await request.body(), policy=policy.default)
        part = next(msg.iter_parts())
        return [part.get_filename(), len(part.get_payload(decode=True))]
else:
    @app.post("/form")
    async def submit(note: str = Form(...)):
        return note

    @app.post("/upload")
    async def upload(blob: UploadFile = File(...)):
        return [blob.filename, len(await blob.read())]


if os.environ["INSTRUMENT"] == "yes":
    from openhood import openhood
    openhood(app, port=19221)
