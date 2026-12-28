"""Routes that take every kind of parameter and of body, and that print exactly what they received."""
import hashlib
import json
from datetime import date
from enum import Enum
from typing import Annotated

from fastapi import Body, Cookie, Depends, FastAPI, File, Form, Header, Path, Query, Request, UploadFile, WebSocket
from fastapi.security import APIKeyHeader, HTTPBasic, HTTPBasicCredentials, HTTPBearer, OAuth2PasswordBearer
from openhood import openhood
from pydantic import BaseModel, Field, SecretStr

app = FastAPI(title="Forms")
openhood(app)


def received(**values):
    """Tells the test what the route was given."""
    print("RECEIVED " + json.dumps(values, default=str), flush=True)
    return {"ok": True}


class Size(str, Enum):
    small = "small"
    large = "large"


class Address(BaseModel):
    street: str
    number: int


class Order(BaseModel):
    name: str
    quantity: int = Field(ge=1, le=10)
    price: float
    gift: bool
    day: date
    size: Size
    tags: list[str]
    address: Address
    note: str | None = None


class Example(BaseModel):
    city: str
    model_config = {"json_schema_extra": {"example": {"city": "Fès"}}}


class Login(BaseModel):
    user: str
    password: SecretStr


@app.get("/path/{word}/{number}")
def path(word: str, number: Annotated[int, Path(ge=1, le=99, description="Between one and ninety-nine.")]):
    return received(word=word, number=number)


@app.get("/file/{where:path}")
def file_path(where: str):
    return received(where=where)


@app.get("/query")
def query(
    text: str,
    optional: str | None = None,
    count: int = 7,
    words: Annotated[list[str] | None, Query()] = None,
    size: Size | None = None,
    needed_size: Size = Size.large,
    flag: bool | None = None,
):
    return received(
        text=text, optional=optional, count=count, words=words, size=size, needed_size=needed_size, flag=flag
    )


@app.get("/choices")
def choices(strict: bool, loud: bool = False):
    return received(strict=strict, loud=loud)


@app.get("/text")
def text(request: Request, value: str | None = None):
    return received(value=value, given="value" in request.query_params)


@app.get("/headers")
def headers(x_token: Annotated[str, Header()], session: Annotated[str | None, Cookie()] = None):
    return received(x_token=x_token, session=session)


@app.post("/order")
def order(order: Order):
    return received(**order.model_dump(mode="json"))


@app.post("/example")
def example(body: Example):
    return received(city=body.city)


@app.post("/raw")
def raw(body: Annotated[dict, Body()]):
    return received(body=body)


@app.post("/login")
def login(body: Login):
    return received(user=body.user, password=body.password.get_secret_value())


@app.post("/form")
def form(name: Annotated[str, Form()], password: Annotated[SecretStr, Form()], age: Annotated[int, Form()] = 30):
    return received(name=name, password=password.get_secret_value(), age=age)


async def described(file):
    content = await file.read()
    return [file.filename, len(content), hashlib.sha256(content).hexdigest()]


@app.post("/upload")
async def upload(file: UploadFile, title: Annotated[str, Form()] = "none"):
    return received(file=await described(file), title=title)


@app.post("/uploads")
async def uploads(files: Annotated[list[UploadFile], File()]):
    return received(files=[await described(file) for file in files])


@app.get("/bearer")
def bearer(who=Depends(HTTPBearer())):
    return received(token=who.credentials)


@app.get("/basic")
def basic(who: Annotated[HTTPBasicCredentials, Depends(HTTPBasic())]):
    return received(user=who.username, password=who.password)


@app.get("/key")
def key(key=Depends(APIKeyHeader(name="X-API-Key"))):
    return received(key=key)


@app.get("/oauth")
def oauth(token=Depends(OAuth2PasswordBearer(tokenUrl="token"))):
    return received(token=token)


@app.get("/nothing")
def nothing():
    return received()


@app.websocket("/talk/{room}")
async def talk(socket: WebSocket, room: str):
    await socket.accept()
    await socket.close()
