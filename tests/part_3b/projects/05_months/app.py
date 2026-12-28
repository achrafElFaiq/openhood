"""Used for months: a few rare requests, then more than 10,000 small ones that push them out of the list."""
import os
import socket
from pathlib import Path

from fastapi import FastAPI
from openhood import openhood

app = FastAPI()


class Rare(Exception):
    pass


def rare_service(port):
    socket.create_connection(("127.0.0.1", port)).close()


def rare_failure():
    raise Rare("seen once")


@app.get("/rare/{port}")
def rare(port: int):
    rare_service(port)
    rare_failure()


@app.get("/usual/{n}")
async def usual(n: int):
    return n


openhood(app, port=int(os.environ["DASHBOARD_PORT"]), root=Path(__file__).parent)
