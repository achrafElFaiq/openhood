"""Every kind of answer: JSON with numbers that are hard to copy, text, HTML, nothing, 1 MB, an image, a stream,
redirect, headers added by a middleware, strange and very long texts, errors."""
import base64
from typing import Annotated

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse, PlainTextResponse, RedirectResponse, Response, StreamingResponse
from openhood import openhood

app = FastAPI(title="Answers")
openhood(app)

ATTACK = "<img src=x onerror='window.attacked = true'><script>window.attacked = true</script>"
STRANGE = "é ñ 🍎 مرحبا <b>bold</b> & \"quotes\" 'more' \\ end"
PIXEL = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=="
)


@app.middleware("http")
async def refuse_the_forbidden_word(request: Request, call_next):
    if request.query_params.get("word") == "forbidden":
        return PlainTextResponse("stopped by the middleware", 403)
    return await call_next(request)


@app.get("/numbers")
def numbers():
    return Response('{"price": 6.0, "id": 12345678901234567890, "small": 1e-7, "z": 1, "a": 2}', media_type="application/json")


@app.get("/json")
def json_answer():
    return {"name": "x", "list": [1, 2], "empty": {}, "none": None, "yes": True, "text": STRANGE}


@app.get("/text")
def text():
    return PlainTextResponse("first line\n  second line\n\n" + STRANGE)


@app.get("/html")
def html():
    return HTMLResponse(ATTACK + "<h1>Title</h1>")


@app.get("/empty")
def empty():
    return Response(status_code=204)


@app.get("/megabyte")
def megabyte():
    return PlainTextResponse("start " + "x" * 1_000_000 + " end")


@app.get("/big-json")
def big_json():
    return JSONResponse([{"number": number, "text": "y" * 80} for number in range(10_000)])


@app.get("/image")
def image():
    return Response(PIXEL, media_type="image/png")


@app.get("/stream")
def stream():
    return StreamingResponse((f"part {number}\n" for number in range(5)), media_type="text/plain")


@app.get("/moved")
def moved():
    return RedirectResponse("/text")


@app.get("/guarded")
def guarded(word: str = "hello"):
    return word


@app.get("/attack")
def attack():
    raise ValueError(ATTACK)


def look(value, long):
    copy = value
    return copy


@app.get("/strange-values")
def strange_values():
    look(STRANGE + ATTACK, "z" * 10_000)
    return "seen"
