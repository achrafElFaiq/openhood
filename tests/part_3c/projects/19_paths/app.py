"""An app whose routes take another path for each request: branches, errors of many classes, outside calls,
values of every kind, functions shared by two routes, two functions with the same name in two files."""
import asyncio
import time

import httpx
import prices
import stock
from fastapi import FastAPI, HTTPException
from openhood import openhood
from pydantic import BaseModel

app = FastAPI(title="Paths")
openhood(app)


@app.get("/items/{name}")
def read_item(name: str):
    found = stock.load(name)
    return show(found, note="x" if found else None)


def show(found, note):
    return found


@app.get("/shared/{name}")
def shared(name: str):
    return stock.load(name)


@app.get("/same-name")
def same_name():
    return [stock.load("text"), prices.load("four")]


# Another path for each word


@app.get("/road/{word}")
def road(word: str):
    if word == "left":
        return left()
    if word == "right":
        return right()
    raise HTTPException(404, "no such road")


def left():
    return "left"


def right():
    return deeper("right")


def deeper(word):
    return word


# Errors

ERRORS = {error.__name__: error for error in [ValueError, KeyError, TypeError, IndexError, LookupError, OSError, EOFError]}


@app.get("/fail/{name}")
def fail(name: str):
    return check(name)


def check(name):
    if name in ERRORS:
        raise ERRORS[name](f"{name} <b>was raised</b>")
    return "fine"


@app.get("/handled")
def handled():
    try:
        check("ValueError")
    except ValueError:
        return "saved"


# Values with fields


class Address(BaseModel):
    street: str
    number: int | None = None


class Order(BaseModel):
    name: str
    quantity: int
    address: Address


@app.post("/order")
def make_order(order: Order):
    return bill(order, {"color": "red", "size": 4})


def bill(order, options):
    return {"total": order.quantity * 1.5, "paid": False}


# Time, streams, outside


@app.get("/slow")
def slow(seconds: float = 0):
    return rest(seconds)


def rest(seconds):
    time.sleep(seconds)
    if seconds < 0.001:
        raise ValueError("too short")
    return seconds


@app.get("/stream")
def stream():
    return sum(pieces())


def pieces():
    yield 1
    yield 2


@app.get("/outside")
def outside(ports: str, times: int = 1):
    for port in ports.split(","):
        for _ in range(times):
            fetch(port)
    return "fetched"


def fetch(port):
    return httpx.get(f"http://localhost:{port}/stock", timeout=None, trust_env=False).json()


# One function that calls eight others, each of which calls the same one


@app.get("/wide")
def wide():
    return [step() for step in [one, two, three, four, five, six, seven, eight]]


def last_step(number):
    return number


def one():
    return last_step(1)


def two():
    return last_step(2)


def three():
    return last_step(3)


def four():
    return last_step(4)


def five():
    return last_step(5)


def six():
    return last_step(6)


def seven():
    return last_step(7)


def eight():
    return last_step(8)


@app.get("/never")
async def never():
    await asyncio.sleep(0)
    return {}


# Six functions, one above the other, each with an error and an outside call. Two of the errors have a long name


class AuthenticationRefusedByTheServer(ValueError):
    pass


@app.get("/tags")
def tags(port: str):
    for function in [tagged_0, tagged_1, tagged_2, tagged_3, tagged_4, tagged_5]:
        try:
            function(port)
        except ValueError:
            pass
    return "done"


def tagged_0(port):
    httpx.get(f"http://localhost:{port}/stock", timeout=None, trust_env=False)
    raise ValueError("after the call")


def tagged_1(port):
    httpx.get(f"http://localhost:{port}/stock", timeout=None, trust_env=False)
    raise AuthenticationRefusedByTheServer("after the call")


def tagged_2(port):
    httpx.get(f"http://localhost:{port}/stock", timeout=None, trust_env=False)
    raise ValueError("after the call")


def tagged_3(port):
    httpx.get(f"http://localhost:{port}/stock", timeout=None, trust_env=False)
    raise ValueError("after the call")


def tagged_4(port):
    httpx.get(f"http://localhost:{port}/stock", timeout=None, trust_env=False)
    raise AuthenticationRefusedByTheServer("after the call")


def tagged_5(port):
    httpx.get(f"http://localhost:{port}/stock", timeout=None, trust_env=False)
    raise ValueError("after the call")
