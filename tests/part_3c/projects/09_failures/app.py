"""Every way a request can end: success, redirect, each kind of failure, no answer, a client that leaves."""
import asyncio

from fastapi import BackgroundTasks, FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse, RedirectResponse, Response
from openhood import openhood

app = FastAPI(title="Failures")
openhood(app)


class SoldOut(Exception):
    pass


class NoAnswer(Response):
    async def __call__(self, scope, receive, send):
        """Sends nothing at all."""


@app.exception_handler(SoldOut)
def sold_out(request, error):
    return JSONResponse({"error": "sold out"}, 410)


@app.get("/fine")
def fine():
    return {}


@app.get("/moved")
def moved():
    return RedirectResponse("/fine")


@app.get("/status/{code}")
def status(code: int):
    """The status is chosen, and no error is raised."""
    return Response(status_code=code)


@app.get("/forbidden")
def forbidden():
    raise HTTPException(403, "no")


@app.get("/number")
def number(value: int):
    return value


@app.get("/key")
def key():
    return {}["missing"]


@app.get("/value")
def value():
    raise ValueError("bad")


@app.get("/sold-out")
def buy():
    raise SoldOut()


@app.get("/silent")
def silent():
    return NoAnswer()


def send_mail():
    raise OSError("no mail server")


@app.get("/after")
def after(tasks: BackgroundTasks):
    """The client gets a 200, then the work done after the answer fails."""
    tasks.add_task(send_mail)
    return {}


@app.get("/caught")
def caught():
    try:
        return key()
    except KeyError:
        return {}


@app.get("/until-the-client-leaves")
async def until_the_client_leaves(request: Request):
    print("waiting for the client to leave", flush=True)
    while not await request.is_disconnected():
        await asyncio.sleep(0.01)
    return {}
