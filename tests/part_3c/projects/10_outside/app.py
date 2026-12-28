"""An app that calls the outside addresses it is told to, from two functions and two routes."""
import httpx
from fastapi import FastAPI
from openhood import openhood

app = FastAPI(title="Outside")
openhood(app)


def fetch(port):
    return httpx.get(f"http://localhost:{port}/").json()


def fetch_again(port):
    return httpx.get(f"http://localhost:{port}/again").json()


@app.get("/one")
def one(port: int, times: int = 1):
    for _ in range(times):
        fetch(port)
    return {}


@app.get("/two")
def two(port: int):
    fetch_again(port)
    return {}


@app.get("/none")
def none():
    return {}
