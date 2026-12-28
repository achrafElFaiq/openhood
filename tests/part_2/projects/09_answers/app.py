"""Every kind of answer a route can give."""
import asyncio
import sys

from fastapi import BackgroundTasks, FastAPI, Response
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse, StreamingResponse
from openhood import openhood

app = FastAPI()
gates = {}


@app.get("/json/{n}")
def as_json(n: int):
    return {"n": n}


@app.get("/nothing/{n}", status_code=204)
def nothing(n: int):
    return None


@app.get("/same/{n}")
def not_modified(n: int):
    return Response(status_code=304)


@app.get("/page/{n}", response_class=HTMLResponse)
def page(n: int):
    return f"<h1>{n}</h1>"


@app.get("/moved/{n}")
def moved(n: int):
    return RedirectResponse(f"/json/{n}")


@app.get("/code/{status}")
def any_code(status: int):
    return Response(str(status), status)


@app.api_route("/file/{n}", methods=["GET", "HEAD"])
def file(n: int):
    return FileResponse("files/letters.txt")


@app.get("/big/{n}")
def big(n: int):
    return Response(b"x" * 3_000_000)


@app.get("/cookies/{n}")
def cookies(n: int):
    response = JSONResponse(n)
    response.set_cookie("a", "1")
    response.set_cookie("b", "2")
    return response


@app.get("/after/{n}")
def after(n: int, tasks: BackgroundTasks):
    tasks.add_task(sys.stdout.write, f"after {n}\n")
    return n


@app.get("/after-crash/{n}")
def after_crash(n: int, tasks: BackgroundTasks):
    tasks.add_task(int, "not a number")
    return n


@app.get("/words/{n}")
async def words(n: int):
    async def three():
        for word in ("one ", "two ", "three"):
            yield word

    return StreamingResponse(three())


@app.get("/words-crash/{n}")
async def words_crash(n: int):
    async def one():
        yield "one "
        raise RuntimeError("in the middle")

    return StreamingResponse(one())


@app.get("/gate/{n}")
async def gate(n: int):
    """The second word only leaves after /open/{n}: an answer that is held back until its end would never arrive."""
    gates[n] = asyncio.Event()

    async def two():
        yield "first"
        await gates[n].wait()
        yield "second"

    return StreamingResponse(two())


@app.get("/open/{n}")
async def open_gate(n: int):
    gates[n].set()
    return n


class Own:
    """An answer written by hand, with two messages for the body."""

    async def __call__(self, scope, receive, send):
        await send({"type": "http.response.start", "status": 299, "headers": [(b"x-own", b"yes")]})
        await send({"type": "http.response.body", "body": b"a", "more_body": True})
        await send({"type": "http.response.body", "body": b"b"})


class OwnResponse(Response, Own):
    __call__ = Own.__call__


@app.get("/own/{n}")
def own(n: int):
    return OwnResponse()


@app.get("/wrong-type/{n}", response_model=int)
def wrong_type(n: int):
    return "not a number"


@app.get("/last/request")
def last():
    return "last"


openhood(app)
