"""Secrets in less common places. The app reads the dashboard itself, and answers with the texts where the secret is still there.

Without OpenHood there is no dashboard, so nothing is shown: the answer must be the same with it."""
import asyncio
import json
import os

import httpx
from fastapi import Cookie, FastAPI, Request
from openhood import openhood
from secret_values import BEARER, JWT, KEY, LONG
from truth import options

app = FastAPI()
openhood(app, **options(__file__))
DASHBOARD = f"http://127.0.0.1:{os.environ['DASHBOARD_PORT']}"
WAYS = {}


def echo(text):
    return text


def way(function):
    WAYS[function.__name__] = function
    return function


@way
def key_of_a_dict():
    """Known as a secret by the name of an argument, then used as a key."""
    echo({"password": LONG})
    echo({LONG: 1})


@way
def key_after_a_line_end():
    echo(f"first line\n{KEY}")


@way
def token_after_a_line_end():
    echo(f"first line\n{JWT}")


@way
def bearer_after_a_tab():
    echo(f"first column\t{BEARER}")


class Client:
    def __init__(self, given):
        self.api_key = given


@way
def first_given_then_a_field():
    """The name of the field says that it is a secret; it came under another name."""
    echo(Client(LONG))


@app.get("/does/{what}/{name}")
def does(what: str, name: str):
    WAYS[what]()


@app.get("/cookie/{name}")
def cookie(name: str, session: str = Cookie()):
    """The header is named `cookie`: its value is a secret, also once cut by the framework."""
    echo(session)


@app.get("/cookies/{name}")
def cookies(name: str, request: Request):
    echo(request.cookies["session"])


async def texts_of(address):
    """Every text that the dashboard gives for a request, or None when it is not listed yet."""
    async with httpx.AsyncClient(base_url=DASHBOARD, trust_env=False) as dashboard:
        runs = (await dashboard.get("/api/runs")).json()["runs"]
        found = next((run for run in runs if run["path"] == address), None)
        return found and (await dashboard.get(f"/api/saved?id={found['id']}")).text


async def shown(address):
    async with asyncio.timeout(15):
        try:
            while not (text := await texts_of(address)):
                await asyncio.sleep(0.02)
        except httpx.ConnectError:
            return []
    secrets = {"LONG": LONG, "KEY": KEY, "JWT": JWT.split(".")[1], "BEARER": BEARER[7:]}
    return [title for title, secret in secrets.items() if json.dumps(secret)[1:-1] in text]


@app.get("/shown/{what}/{name}")
async def shown_of(what: str, name: str, request: Request):
    address = f"/does/{what}/{name}" if what in WAYS else f"/{what}/{name}"
    async with httpx.AsyncClient(base_url=str(request.base_url), trust_env=False, cookies={"session": LONG}) as client:
        (await client.get(address)).raise_for_status()
    return await shown(address)
