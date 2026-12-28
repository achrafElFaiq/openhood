"""Passwords, keys, tokens and cookies that arrive, travel and leave in many ways. SECRETS names each of them."""
import json
import logging
import os
from dataclasses import dataclass
from pathlib import Path

from fastapi import Cookie, FastAPI, Form, Header, HTTPException, Request, Response, WebSocket
from openhood import openhood
from pydantic import BaseModel

app = FastAPI()


class Account(BaseModel):
    name: str
    password: str


@dataclass
class Settings:
    api_key: str
    place: str = "visible-marker"


class DatabaseError(Exception):
    pass


def check_password(password):
    return len(password) > 3


def connect(user, api_key=None):
    copy = {"api_key": api_key, "user": user}
    return copy


def call_partner(headers):
    return len(headers)


@app.get("/query/{n}")
def query(n: int, password: str, api_key: str = ""):
    return {"ok": check_password(password), "user": connect("visible-marker", api_key=api_key)}


@app.post("/json/{n}")
def json_body(n: int, account: Account):
    kept = account
    return {"kept": kept.name, "fine": check_password(kept.password)}


@app.post("/any/{n}")
async def any_body(n: int, request: Request):
    body = await request.body()
    return {"size": len(body)}


@app.post("/deep/{n}")
def deep(n: int, body: dict):
    return body


@app.post("/form/{n}")
def form(n: int, password: str = Form()):
    return check_password(password)


@app.get("/headers/{n}")
def headers(n: int, authorization: str = Header(""), x_api_key: str = Header(""), session: str = Cookie("")):
    sent = {"Authorization": authorization, "X-Api-Key": x_api_key, "Cookie": f"session={session}"}
    return call_partner(sent)


@app.post("/login/{n}")
def login(n: int, body: dict, response: Response):
    response.set_cookie("session", body["password"])
    return {"password": body["password"], "api_key": body["password"]}


@app.post("/settings/{n}")
def settings(n: int, body: dict):
    settings = Settings(api_key=body["api_key"])
    return settings


@app.post("/error/{n}")
def error(n: int, body: dict):
    raise DatabaseError(f"cannot connect: password={body['password']} host=here")


@app.post("/bearer_error/{n}")
def bearer_error(n: int, body: dict):
    raise HTTPException(401, f"refused: Authorization: Bearer {body['api_key']}")


@app.websocket("/chat/{n}")
async def chat(websocket: WebSocket, n: int):
    await websocket.accept()
    async for text in websocket.iter_text():
        message = json.loads(text)
        check_password(message["password"])
        await websocket.send_text("fine")


logging.disable()
if "WITHOUT_OPENHOOD" not in os.environ:
    openhood(app, port=int(os.environ["DASHBOARD_PORT"]), root=Path(__file__).parent)
