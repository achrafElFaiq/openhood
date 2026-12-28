"""Strange content: broken Unicode, huge numbers, unusual status codes, very large or lying answers."""
import os
from pathlib import Path
from typing import Any

from fastapi import Body, FastAPI, HTTPException, Request, Response
from notebook import noted
from openhood import openhood
from 数える import 二倍

app = FastAPI()


class Unprintable:
    def __repr__(self):
        raise RuntimeError("this object cannot be printed")


class Émoji(Exception):
    pass


class Speechless(Exception):
    def __str__(self):
        raise RuntimeError("this error has no text")


circle = []
circle.append(circle)

VALUES = {
    "surrogate": "a\ud800b", "null": "a\x00b", "emoji": "👩‍👩‍👧 é", "right_to_left": "שלום \u202e abc", "newlines": "a\r\nb\u2028c",
    "quote": "it's \"quoted\" \\ '' ;--", "over_64_bits": 2**64, "under_64_bits": -(2**63) - 1, "huge_integer": 10**30,
    "endless_integer": 10**5000, "nan": float("nan"), "infinity": float("inf"), "minus_infinity": float("-inf"), "bytes": b"\xff\x00",
    "unprintable": Unprintable(), "circle": circle, "long_text": "x" * 1_000_000, "odd_keys": {None: 1, 2: "\ud800", (1, 2): "\x00"},
}
ERRORS = {
    "no_message": ValueError(), "huge_message": ValueError("x" * 5_000_000), "surrogate": ValueError("a\ud800b"), "null": ValueError("a\x00b"),
    "emoji_name": Émoji("🎉"), "speechless": Speechless(), "integer": KeyError(2**70), "group": ExceptionGroup("two", [ValueError("a"), KeyError("b")]),
}
ANSWERS = {
    "json_that_is_not": ("application/json", b"{not json"), "image_that_is_not": ("image/png", b"hello"), "text_that_is_not": ("text/plain; charset=utf-8", b"\xff\xfe\x00\x80"),
    "unknown_charset": ("text/plain; charset=nothing", b"hello"), "wrong_charset": ("text/plain; charset=utf-16", b"abc"), "not_a_type": ("🙂".encode().decode("latin-1"), b"hello"),
    "json_nan": ("application/json", b"[NaN, Infinity, 123456789012345678901234567890]"), "json_surrogate": ("application/json", b'["\\ud800", "\\u0000"]'),
    "empty_json": ("application/json", b""),
}


def carry(value):
    return noted(value, value=value)


def fail(error):
    raise error


def down(n):
    return down(n - 1) if n else "bottom"


def step(n):
    return n + 1


@app.get("/value/{name}")
def value(name: str):
    carry(VALUES[name])
    return "carried"


@app.get("/text/{text:path}")
def text(text: str, request: Request, q: str = ""):
    carry(text)
    carry(q)
    carry(request.headers.get("x-strange", ""))
    return {"length": len(text), "q": len(q)}


@app.post("/size")
async def size(request: Request):
    return {"size": len(await request.body())}


@app.post("/json")
def json_body(body: Any = Body()):
    return "read"


@app.get("/big")
def big():
    return Response(b"x" * 20_000_000, media_type="text/plain")


@app.get("/error/{name}")
def error(name: str):
    fail(ERRORS[name])


@app.get("/status/{code}")
def status(code: int):
    return Response(status_code=code)


@app.get("/refuse/{code}")
def refuse(code: int):
    raise HTTPException(code, detail={"why": "\u0000 🙂"})


@app.get("/answer/{name}")
def answer(name: str):
    content_type, body = ANSWERS[name]
    return Response(body, headers={"content-type": content_type})


@app.get("/calls/{n}")
def calls(n: int):
    total = 0
    for _ in range(n):
        total = step(total)
    return total


@app.get("/down/{n}")
def go_down(n: int):
    return down(n)


@app.get("/names/{n}")
def names(n: int):
    return 二倍(n)


@app.get("/normal/{n}")
def normal(n: int):
    return carry(n)


if "WITHOUT_OPENHOOD" not in os.environ:
    openhood(app, port=int(os.environ["DASHBOARD_PORT"]), root=Path(__file__).parent)
