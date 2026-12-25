"""Routes whose functions call each other in every way: loops, recursion, methods, generators, threads,
errors, outside calls, a library in between, very many functions, runs that wait until they are told to end."""
import asyncio
import os
import threading
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor

import httpx
import steps
from fastapi import BackgroundTasks, FastAPI, HTTPException, WebSocket
from openhood import openhood
from pydantic import BaseModel, field_validator

app = FastAPI(title="Graph")
openhood(app)
OUTSIDE = os.environ.get("OUTSIDE_URL", "")
gates = defaultdict(threading.Event)


def price(quantity):
    total = quantity * 3
    return total


def discount(total, rate=0.5):
    reduced = total * rate
    return reduced


class Cart:
    def __init__(self, quantity):
        self.quantity = quantity

    def total(self):
        return discount(price(self.quantity))


def unused():
    return "never called"


@app.get("/simple")
def simple():
    first = price(2)
    second = discount(first)
    return {"total": second}


@app.get("/cart/{quantity}")
def cart(quantity: int):
    return Cart(quantity).total()


@app.get("/alone")
def alone():
    return "alone"


@app.get("/twice")
def twice():
    price(1)
    discount(10)
    price(5)
    return "done"


@app.get("/loop")
def loop(times: int = 3):
    done = []
    for number in range(times):
        square = number * number
        done.append(square)
    return len(done)


def one_step(number):
    return number + 1


@app.get("/many-calls")
def many_calls(times: int = 1000):
    last = 0
    for number in range(times):
        last = one_step(number)
    return last


def countdown(number):
    if number == 0:
        return "zero"
    return countdown(number - 1)


@app.get("/recursion")
def recursion():
    return countdown(4)


def ping(number):
    return pong(number - 1) if number else "end"


def pong(number):
    return ping(number)


@app.get("/ping-pong")
def ping_pong():
    return ping(3)


def broken(value):
    raise ValueError(f"cannot use {value}")


@app.get("/error")
def error():
    price(1)
    return broken("this")


@app.get("/refused")
def refused():
    raise HTTPException(418, "no coffee")


@app.get("/handled")
def handled():
    try:
        broken("that")
    except ValueError:
        return "saved"


def fetch(name):
    answer = httpx.get(f"{OUTSIDE}/{name}")
    return answer.json()


@app.get("/outside")
def outside():
    fetch("stock")
    return fetch("prices")


def numbers(count):
    for number in range(count):
        yield number


@app.get("/generator")
def generator():
    return sum(numbers(5))


together = None


async def wait_for_the_others(name):
    await together.wait()
    return name


@app.get("/gather")
async def gather():
    """Three calls that can only end once all three have started."""
    global together
    together = asyncio.Barrier(3)
    return await asyncio.gather(left(), middle(), right())


async def left():
    return await wait_for_the_others("left")


async def middle():
    return await wait_for_the_others("middle")


async def right():
    return await wait_for_the_others("right")


def in_a_thread(barrier):
    barrier.wait()
    return "thread"


def in_another_thread(barrier):
    barrier.wait()
    return "other thread"


@app.get("/threads")
async def threads():
    barrier = threading.Barrier(2)
    return await asyncio.gather(
        asyncio.to_thread(in_a_thread, barrier), asyncio.to_thread(in_another_thread, barrier)
    )


class Basket(BaseModel):
    size: int

    @field_validator("size")
    @classmethod
    def check_size(cls, size):
        return size


@app.get("/library")
def library():
    return Basket(size=2).size


def send_mail(address):
    return f"sent to {address}"


@app.get("/background")
def background(tasks: BackgroundTasks):
    tasks.add_task(send_mail, "a@example.com")
    return "soon"


@app.get("/wait/{gate}")
def wait(gate: str):
    """Ends only when /open is called with the same name."""
    price(7)
    hold(gate)
    return gate


def hold(gate):
    print(f"holding {gate}", flush=True)
    gates[gate].wait(120)


@app.get("/open/{gate}")
def open_gate(gate: str):
    gates[gate].set()
    return "open"


@app.get("/functions")
def functions(count: int = 200):
    return sum(getattr(steps, f"step_{number:03}")() for number in range(count))
