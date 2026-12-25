"""An app whose saving can have trouble: FILE_LIMIT makes the disk look full (no file can be larger), and /space gives it back."""
import os
import resource
import signal
from pathlib import Path

from fastapi import FastAPI
from openhood import openhood

app = FastAPI()
NO_LIMIT = resource.getrlimit(resource.RLIMIT_FSIZE)[1]


def limit_files(size):
    signal.signal(signal.SIGXFSZ, signal.SIG_IGN)
    resource.setrlimit(resource.RLIMIT_FSIZE, (size, NO_LIMIT))


if "FILE_LIMIT" in os.environ:
    limit_files(int(os.environ["FILE_LIMIT"]))


def greet(n):
    return f"hello {n} " + "." * 200


@app.get("/hello/{n}")
def hello(n: int):
    return greet(n)


@app.get("/fail/{n}")
def fail(n: int):
    return 1 // (n - n)


@app.post("/space")
async def space():                         # in the main thread, where Python accepts `signal.signal`
    limit_files(NO_LIMIT)


@app.post("/full")
async def full():
    """Nothing can be added to any file that has 1 byte or more."""
    limit_files(1)


def step(a, b, c, d, e):
    return a + b + c + d + e


@app.get("/heavy/{n}")
def heavy(n: int):
    """60 calls, each with 5 texts of 3,000 characters."""
    return sum(len(step(*(f"{n}-{i}-{k} ".ljust(3000, "x") for k in range(5)))) for i in range(60))


if "WITHOUT_OPENHOOD" not in os.environ:
    openhood(app, port=int(os.environ["DASHBOARD_PORT"]), root=Path(__file__).parent)
