"""The apps of test_library_routes.py and page_check.cjs, and the "libraries" they use.

The libraries are in a folder outside the project, except venv_library, in a virtual environment inside it.
`python library_apps.py folder` writes the apps of page_check.cjs and prints where they are, as JSON.
"""
import json
import os
import pathlib
import sys

from conftest import write

KIT = '''
import functools
from fastapi import APIRouter, Depends, FastAPI, WebSocket
from starlette.applications import Starlette
from starlette.endpoints import HTTPEndpoint, WebSocketEndpoint
from starlette.responses import JSONResponse, PlainTextResponse
from starlette.routing import Mount, Route, WebSocketRoute

def internal(n):
    mark = "LIBRARY SOURCE"
    return n

def make_router(callback, dependency):
    inner = APIRouter(prefix="/inner", tags=["inner"])
    @inner.get("/{n}")
    async def nested(n: int):
        return callback(internal(n))
    @inner.websocket("/ws")
    async def socket(ws: WebSocket):
        await ws.accept()
        await ws.send_text(str(callback(int(await ws.receive_text()))))
        await ws.close()
    outer = APIRouter(prefix="/outer", dependencies=[Depends(dependency)])
    outer.include_router(inner)
    return outer

async def plain(): return internal("plain")
def text(request): return PlainTextResponse(internal("text"))
def keywords(a: int, b: int): return a + b

class Page(HTTPEndpoint):
    async def get(self, request): return JSONResponse(internal("got"))
    async def post(self, request): return JSONResponse(internal("posted"))

class Echo(WebSocketEndpoint):
    encoding = "text"
    async def on_receive(self, ws, data): await ws.send_text(data)

class Raw:
    async def __call__(self, scope, receive, send): await JSONResponse("raw")(scope, receive, send)

class Tool:
    __hash__ = None
    def __eq__(self, other): raise RuntimeError("cannot be compared")
    def __repr__(self): raise RuntimeError("cannot be printed")
    def __call__(self, n: int = 1): return n
    def method(self, n: int = 2): return n
    @classmethod
    def of_class(cls): return "class"

def wraps(function):
    @functools.wraps(function)
    def wrapper(*args, **kwargs): return function(*args, **kwargs)
    return wrapper

mounted = FastAPI(docs_url="/help", redoc_url="/red", openapi_url="/schema.json")
@mounted.get("/deep")
def deep(): return "deep"
star = Starlette(routes=[Mount("/m", routes=[Route("/{n:int}", lambda r: JSONResponse(r.path_params["n"]))]),
                         WebSocketRoute("/echo", Echo)])
'''

VENV_LIBRARY = '''
from fastapi import APIRouter
router = APIRouter()
@router.get("/venv")
def in_venv(): return "LIBRARY SOURCE"[:0]
'''

MAIN = '''
import functools, os, platform
from fastapi import FastAPI
from starlette.routing import Route
from starlette.staticfiles import StaticFiles
from kit import routes as kit
import venv_library
from openhood import openhood

app = FastAPI()
def callback(n): return n * 10
def dependency(): return "checked"
def adds(a: int, b: int): return a + b
app.include_router(kit.make_router(callback, dependency), prefix="/lib")
app.include_router(venv_library.router)
app.get("/plain")(kit.plain)
app.include_router(kit.mounted.router, prefix="/three")
app.add_api_route("/both", kit.plain, methods=["GET", "POST"])
app.router.routes += [Route("/text", kit.text), Route("/page", kit.Page), Route("/raw", kit.Raw())]
app.mount("/one", kit.mounted)
app.mount("/two", kit.mounted)
app.mount("/star", kit.star)
app.get("/partial")(functools.partial(kit.keywords, b=2))
app.get("/own-partial")(functools.partial(adds, b=2))
app.get("/tool")(kit.Tool())
app.get("/method")(kit.Tool().method)
app.get("/class")(kit.Tool.of_class)
app.get("/python")(platform.python_implementation)
app.get("/c")(os.getpagesize if hasattr(os, "getpagesize") else os.getcwd)
made = {}
exec("def made(): return 'made'", made)
app.get("/made")(made["made"])
@app.get("/wrapped")
@kit.wraps
def wrapped(): return callback(1)
@app.get("/own/{n}")
def own(n: int): return callback(n)
@app.post("/docs")
def own_docs(): return "own"
app.mount("/static", StaticFiles(directory=os.path.dirname(__file__)))
openhood(app, port=PORT)
'''

TWIN = '''
from fastapi import APIRouter, File, Form, Header, HTTPException, UploadFile
from fastapi.responses import RedirectResponse, StreamingResponse
from pydantic import BaseModel
router = APIRouter()
class Login(BaseModel):
    username: str
    password: str
class Session(BaseModel):
    username: str
    access_token: str
@router.post("/login")
def login(body: Login, q: int = 1) -> Session:
    if body.username == "crash": raise ValueError("no " + body.password)
    if body.username != "ann": raise HTTPException(401, "unknown user", {"WWW-Authenticate": "Bearer"})
    return Session(username=body.username, access_token="s3cr3t-t0ken-value")
@router.post("/json")
def body(body: Login): return {"echo": body.password}
@router.post("/form", status_code=201)
async def form(username: str = Form(), password: str = Form()): return {"username": username, "echo": password}
@router.post("/file")
async def file(up: UploadFile = File()): return len(await up.read())
@router.get("/me")
def me(authorization: str = Header(), api_key: str = ""): return {"sent": authorization, "key": api_key}
@router.get("/stream")
def stream(): return StreamingResponse(iter(["a", "b"]), media_type="text/event-stream")
@router.get("/go")
def go(): return RedirectResponse("/elsewhere")
@router.delete("/nothing", status_code=204)
def nothing(): return None
'''
TWIN_MAIN = '''
from fastapi import FastAPI
from openhood import openhood
import mine, twin
app = FastAPI()
app.include_router(mine.router, prefix="/own")
app.include_router(twin.router, prefix="/lib")
openhood(app, port=PORT)
'''

BUSY = '''
import asyncio, time
from fastapi import APIRouter
def make(callback, slow):
    router = APIRouter()
    async def waits(n: int):
        await asyncio.sleep(0.01)
        return await slow(callback(n))
    def blocks(n: int):
        time.sleep(0.01)
        return callback(n)
    router.get("/a/{n}")(waits)
    router.get("/b/{n}")(waits)
    router.get("/c/{n}")(blocks)
    return router
'''
BUSY_MAIN = '''
import asyncio
from fastapi import FastAPI
from openhood import openhood
import busy
app = FastAPI()
def callback(n): return n + 1
async def slow(n):
    await asyncio.sleep(0.01)
    return n
def shared(n: int): return callback(n)
app.include_router(busy.make(callback, slow), prefix="/lib")
app.get("/own/{n}")(shared)
@app.post("/plug")
def plug(): app.include_router(busy.make(shared, slow), prefix="/late")
openhood(app, port=PORT)
'''

def broken_main(failure):
    """An app whose OpenAPI document cannot be made: `failure` is a statement, or None for a real cause."""
    return f"""
from typing import Callable
from fastapi import FastAPI
from pydantic import BaseModel
from kit import routes as kit
from openhood import openhood
class Mute(Exception):
    def __str__(self): raise RuntimeError("no text")
class Odd(BaseModel):
    f: Callable[[int], int]
app = FastAPI()
app.get("/plain")(kit.plain)
@app.get("/own/{{n}}")
def own(n: int): return n
def broken():
    {failure}
if {failure!r}:
    app.openapi = broken
else:
    @app.post("/odder")
    def odder(body: Odd): return 1
openhood(app, port=PORT)
"""

def project(folder, main, **files):
    """A project with main.py, the library outside of it, and one in its virtual environment."""
    site = "project/.venv/lib/python3.12/site-packages/"
    write(folder, {"project/requirements.txt": "", "project/main.py": main, "project/.venv/pyvenv.cfg": "",
                   site + "venv_library.py": VENV_LIBRARY, "libs/kit/__init__.py": "", "libs/kit/routes.py": KIT, **files})
    return folder / "project", os.pathsep.join([str(folder / "libs"), str(folder / site)])

if __name__ == "__main__":
    MAINS = {"kinds": MAIN,
             "html": broken_main("raise RuntimeError('<img src=x onerror=alert(1)><b>bold</b>')"),
             "lines": broken_main("raise ValueError('first line\\nsecond line\\n\\nlast line')"),
             "long": broken_main("raise ValueError('long ' * 4_000 + 'w' * 4_000)")}
    print(json.dumps({name: [str(p) for p in project(pathlib.Path(sys.argv[1]) / name, main)] for name, main in MAINS.items()}))
