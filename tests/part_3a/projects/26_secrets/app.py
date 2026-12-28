"""The same secrets, given in many ways."""
from dataclasses import dataclass

from fastapi import FastAPI, Header, HTTPException, Request
from openhood import openhood
from pydantic import BaseModel
from secret_values import ADDRESS, BEARER, JWT, KEY, LONG, WITH_QUOTES
from truth import options, ran

app = FastAPI()
openhood(app, **options(__file__))


def login(caller, password):
    ran("login", caller)


def echo(caller, text):
    ran("echo", caller)
    return text


def connect(caller, api_key=None, token=None, authorization=None, cookie=None, db_password=None, client_secret=None, access_token=None, passwd=None):
    ran("connect", caller)


@app.get("/argument/{name}")
async def argument(name: str):
    login(ran("argument", name), LONG)


@app.get("/other_names/{name}")
async def other_names(name: str):
    me = ran("other_names", name)
    for argument_name in ("api_key", "token", "authorization", "cookie", "db_password", "client_secret", "access_token", "passwd"):
        connect(me, **{argument_name: LONG})


@app.get("/with_quotes/{name}")
async def with_quotes(name: str):
    """Its text as a value is not the secret itself: quotes and line ends are written with a backslash."""
    me = ran("with_quotes", name)
    login(me, WITH_QUOTES)
    echo(me, [WITH_QUOTES])
    echo(me, f"it is {WITH_QUOTES}")


@app.get("/bytes_of_a_secret/{name}")
async def bytes_of_a_secret(name: str):
    me = ran("bytes_of_a_secret", name)
    login(me, LONG.encode())
    login(me, bytearray(LONG.encode()))


@dataclass
class Account:
    user: str
    password: str


class Login(BaseModel):
    user: str
    password: str


class Plain:
    pass


@app.get("/attributes/{name}")
async def attributes(name: str):
    me = ran("attributes", name)
    plain = Plain()
    plain.password = LONG
    echo(me, plain)
    echo(me, Account("ann", LONG))
    echo(me, Login(user="ann", password=LONG))


@app.get("/nested/{name}")
async def nested(name: str):
    me = ran("nested", name)
    echo(me, {"user": {"accounts": [{"password": LONG}, {"api_key": LONG}]}})
    echo(me, [Account("ann", LONG)])


@app.get("/pairs/{name}")
async def pairs(name: str):
    """Headers are often given as a list of pairs."""
    echo(ran("pairs", name), {"headers": [("authorization", LONG), (b"authorization", LONG.encode())]})


@app.get("/then_under_another_name/{name}")
async def then_under_another_name(name: str):
    """Known as a secret first, then given as an ordinary value."""
    me = ran("then_under_another_name", name)
    login(me, LONG)
    echo(me, LONG)
    echo(me, f"hello {LONG}!")
    echo(me, {"note": [LONG]})


@app.get("/first_under_another_name/{name}")
async def first_under_another_name(name: str):
    """Seen as an ordinary value first, and only then known as a secret."""
    me = ran("first_under_another_name", name)
    echo(me, LONG)
    echo(me, f"hello {LONG}!")
    login(me, LONG)


def load(caller):
    ran("load", caller)
    return LONG


@app.get("/variable/{name}")
async def variable(name: str):
    me = ran("variable", name)
    password = load(me)
    echo(me, len(password))


def refuse(caller, password):
    ran("refuse", caller, fails=True)
    raise ValueError(f"wrong password: {password}")


@app.get("/error_message/{name}")
async def error_message(name: str):
    me = ran("error_message", name)
    try:
        refuse(me, LONG)
    except ValueError as error:
        echo(me, str(error))


@app.get("/unhandled_error/{name}")
async def unhandled_error(name: str):
    refuse(ran("unhandled_error", name, fails=True), LONG)


@app.get("/http_error/{name}")
async def http_error(name: str):
    me = ran("http_error", name, fails=True)
    login(me, LONG)
    raise HTTPException(400, f"bad {LONG}")


@app.get("/answer/{name}")
async def answer(name: str):
    ran("answer", name)
    return {"access_token": LONG, "again": LONG}


@app.get("/field_then_another_name/{name}")
async def field_then_another_name(name: str):
    """Known as a secret by the name of a field, then given as an ordinary value."""
    me = ran("field_then_another_name", name)
    echo(me, {"password": LONG})
    echo(me, LONG)


@app.get("/query/{name}")
async def query(name: str, api_key: str):
    echo(ran("query", name), api_key)


@app.get("/header/{name}")
async def header(name: str, request: Request, x_api_key: str = Header(), authorization: str = Header()):
    me = ran("header", name)
    echo(me, dict(request.headers))
    echo(me, request.headers["x-api-key"])


@app.post("/body/{name}")
async def body(name: str, login: Login):
    echo(ran("body", name), login.password)


@app.get("/forms_of_keys/{name}")
async def forms_of_keys(name: str):
    """Nothing in the names says that they are secrets: only their form."""
    me = ran("forms_of_keys", name)
    for text in (BEARER, KEY, JWT, ADDRESS):
        echo(me, text)
        echo(me, f"before {text} after")
        echo(me, {"note": [text]})


@app.get("/cut_in_a_long_text/{name}")
async def cut_in_a_long_text(name: str):
    """If long texts are cut, the cut may fall in the middle of the secret: it is put everywhere, all along 12,000 characters."""
    me = ran("cut_in_a_long_text", name)
    login(me, LONG)
    for before in range(0, 12_000, 16):
        echo(me, "." * before + LONG + "." * 12_000)


@app.get("/cut_in_a_long_password/{name}")
async def cut_in_a_long_password(name: str):
    me = ran("cut_in_a_long_password", name)
    login(me, LONG * 2000)
    echo(me, LONG * 2000)


@app.get("/ordinary_values/{name}")
async def ordinary_values(name: str):
    """A plain word, a short value and a number are hidden under their own name only."""
    me = ran("ordinary_values", name)
    for value in ("monkey", "ab1", 12345):
        login(me, value)
        echo(me, value)
