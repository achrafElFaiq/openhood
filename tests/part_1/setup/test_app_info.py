"""Try to break what the dashboard says about the app before any request: GET /api/app.

Expected values are written by hand, or come from FastAPI's own /openapi.json."""
import json

import httpx
import pytest

from conftest import write

START = """
import functools
from datetime import datetime
from enum import Enum
from typing import Annotated, Any, Literal
from fastapi import *
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, Field
from starlette.applications import Starlette
from starlette.endpoints import HTTPEndpoint, WebSocketEndpoint
from starlette.routing import BaseRoute, Host, Mount, Route, Router, WebSocketRoute
from openhood import openhood

app = FastAPI()
@app.get("/ok")
def ok(): return "fine"
"""
END = "\nopenhood(app, port=PORT)\n"


def no_constant(word):
    raise ValueError(f"{word} is not valid JSON")


def app_info(server):
    """The answer of /api/app: it must be a 200 with JSON that a browser accepts (no NaN)."""
    address = server.up().dashboards()[0]
    try:
        answer = httpx.get(address + "/api/app", trust_env=False, timeout=10)
    except httpx.TransportError as error:
        answer = error
    if getattr(answer, "status_code", None) != 200:
        pytest.fail(f"GET /api/app: {answer!r}\n{server.err[-600:]}", pytrace=False)
    return json.loads(answer.text, parse_constant=no_constant)


def listed(info):
    """{"GET /path": function name}, and no route given twice."""
    found = {f"{r['method']} {r['path']}": r["function"] for r in info["routes"]}
    assert len(found) == len(info["routes"])
    return found


def parameters(info, path):
    """{(in, name): parameter} of one route, and no parameter given twice."""
    route = next(r for r in info["routes"] if r["path"] == path)
    found = {(p["in"], p["name"]): p for p in route["parameters"]}
    assert len(found) == len(route["parameters"])
    return found


def openapi_parameters(server, path, method="get"):
    """{(in, name): required} as FastAPI documents them."""
    operation = server.get("/openapi.json").json()["paths"][path][method]
    return {(p["in"], p["name"]): p["required"] for p in operation.get("parameters", [])}


# ---------------------------------------------------------------- the routes

FUNCTIONS = START + """
from tools import traced, traced_without_wraps

class Shop:
    def method(self): ...
    @classmethod
    def of_class(cls): ...
    @staticmethod
    def static(): ...
    def __call__(self): ...

app.add_api_route("/method", Shop().method)
app.add_api_route("/of-class", Shop.of_class)
app.add_api_route("/static", Shop.static)
app.add_api_route("/object", Shop())
app.add_api_route("/lambda", lambda: 1)

def base(a: int = 1): ...
app.add_api_route("/partial", functools.partial(base, a=2))
app.add_api_route("/partial-object", functools.partial(functools.partial(Shop())))

@app.get("/wrapped")
@traced
@traced
def wrapped(): ...

@app.get("/not-wrapped")
@traced_without_wraps
def hidden_by_its_decorator(): ...

@app.get("/cached")
@functools.lru_cache
def cached(): ...

for name in ("a", "b"):
    def looped(): ...
    app.add_api_route(f"/loop/{name}", looped)

@app.get("/café/{clé}")
def été(clé: str): ...

@app.api_route("/two", methods=["PUT", "PATCH"])
def two(): ...

@app.get("/hidden", include_in_schema=False)
def hidden(): ...

@app.head("/only-head")
def only_head(): ...

@app.websocket("/ws/{room}")
async def ws(socket: WebSocket, room: str): ...
"""

TOOLS = """
import functools
def traced(f):
    @functools.wraps(f)
    def inner(*args, **kwargs): return f(*args, **kwargs)
    return inner
def traced_without_wraps(f):
    def inner(): return f()
    return inner
"""


def test_every_kind_of_function(tmp_path, serve):
    """Functions that are hard to name or to find in a file: each must be listed once, with its own name and place."""
    folder = write(tmp_path / "p", {"main.py": FUNCTIONS + END, "tools.py": TOOLS})
    info = app_info(serve(folder))
    assert listed(info) == {
        "GET /ok": "ok", "GET /method": "method", "GET /of-class": "of_class", "GET /static": "static",
        "GET /object": "__call__", "GET /lambda": "<lambda>", "GET /partial": "base",
        "GET /partial-object": "__call__", "GET /wrapped": "wrapped", "GET /not-wrapped": "inner",
        "GET /cached": "cached", "GET /loop/a": "looped", "GET /loop/b": "looped", "GET /café/{clé}": "été",
        "PUT /two": "two", "PATCH /two": "two", "GET /hidden": "hidden", "HEAD /only-head": "only_head",
        "WEBSOCKET /ws/{room}": "ws"}
    for route in info["routes"]:
        assert route["file"] == ("tools.py" if route["path"] == "/not-wrapped" else "main.py")
        # `line` may be the line of a decorator: the first function from there must be the right one.
        rest = (folder / route["file"]).read_text().splitlines()[route["line"] - 1:]
        first = next(line for line in rest if "def " in line or "lambda" in line)
        assert route["function"].strip("<>") in first, route


ENDPOINT_CLASSES = START + """
class Page(HTTPEndpoint):
    async def get(self, request): return PlainTextResponse("get")
    async def post(self, request): return PlainTextResponse("post")
class Chat(WebSocketEndpoint):
    encoding = "text"
class Item:
    def __init__(self, n: int): self.n = n

app.add_route("/page", Page)
app.mount("/site", Starlette(routes=[Route("/page", Page)]))
app.router.routes.append(WebSocketRoute("/chat", Chat))
app.add_api_route("/item", Item, response_model=None)
"""


def test_classes_as_handlers(tmp_path, serve):
    """The handler is a class (HTTPEndpoint, WebSocketEndpoint, any class): its routes must not disappear."""
    server = serve(write(tmp_path / "p", {"main.py": ENDPOINT_CLASSES + END}))
    routes = set(listed(app_info(server)))
    assert server.get("/page").text == "get" and server.get("/site/page").text == "get"
    missing = {"GET /page", "POST /page", "GET /site/page", "POST /site/page", "WEBSOCKET /chat", "GET /item"} - routes
    assert not missing


def test_asgi_object_and_wrapped_app(tmp_path, serve):
    """An HTTP route served by an ASGI object is not a WebSocket, and a mounted app stays visible behind a middleware."""
    source = START + """
from starlette.middleware.gzip import GZipMiddleware
class Download:
    async def __call__(self, scope, receive, send): await PlainTextResponse("file")(scope, receive, send)
app.router.routes.append(Route("/download", Download()))
sub = FastAPI(); sub.add_api_route("/s", ok)
app.mount("/zipped", GZipMiddleware(sub))
"""
    server = serve(write(tmp_path / "p", {"main.py": source + END}))
    routes = app_info(server)["routes"]
    assert server.get("/download").text == "file" and server.get("/zipped/s").json() == "fine"
    assert [r["path"] for r in routes if r["method"] == "WEBSOCKET"] == []
    assert {r["path"] for r in routes} == {"/ok", "/download", "/zipped/s"}


NESTED = START + """
from contextlib import asynccontextmanager
from fastapi.routing import APIRoute
from fastapi.staticfiles import StaticFiles
from starlette.middleware import Middleware
from starlette.middleware.gzip import GZipMiddleware
import click, installed

class Slow(APIRoute):
    def get_route_handler(self): return super().get_route_handler()

def h(): return "h"
async def plain(request): return PlainTextResponse("plain")

@asynccontextmanager
async def lifespan(app):
    app.add_api_route("/in-lifespan", h)
    yield

class MyApp(FastAPI):
    pass

app = MyApp(lifespan=lifespan)
inner = APIRouter(prefix="/inner", route_class=Slow)
inner.add_api_route("", h)
inner.add_api_route("/{name:path}", h, methods=["DELETE"])
outer = APIRouter(prefix="/outer")
outer.include_router(inner, prefix="/mid")
app.include_router(outer, prefix="/v1")
app.include_router(outer, prefix="/v2")
inner.add_api_route("/added-after-include", h)

deep = FastAPI(); deep.add_api_route("/deep", h)
sub = FastAPI(); sub.add_api_route("/sub", h); sub.mount("/{tenant}", deep)
app.mount("/m", sub)
app.mount("/star", Starlette(routes=[Mount("/a", routes=[Route("/plain", plain, methods=["POST"])],
                                          middleware=[Middleware(GZipMiddleware)])]))
app.add_route("/plain", plain)

app.mount("/files", StaticFiles(directory="."))
app.add_api_route("/library", click.unstyle)
app.add_api_route("/library-in-project", installed.answer)
""" + END + """
app.add_api_route("/after", h)
"""


def test_nested_late_and_library_routes(tmp_path, serve):
    """Prefixes at every level, late routes, routes of libraries (even a .venv in the project), and what must stay out: files, docs."""
    site = tmp_path / "p/.venv/lib/python3.12/site-packages"
    write(site, {"installed.py": "def answer(): return 1\n"})
    server = serve(write(tmp_path / "p", {"main.py": NESTED}), PYTHONPATH=site)
    routes = set(listed(app_info(server)))
    after_include = {p for p in server.get("/openapi.json").json()["paths"] if "added-after-include" in p}
    assert routes == {
        "GET /v1/outer/mid/inner", "DELETE /v1/outer/mid/inner/{name:path}",
        "GET /v2/outer/mid/inner", "DELETE /v2/outer/mid/inner/{name:path}",
        "GET /m/sub", "GET /m/{tenant}/deep", "POST /star/a/plain", "GET /plain",
        "GET /in-lifespan", "GET /after", "GET /library", "GET /library-in-project"} | {f"GET {path}" for path in after_include}


INHERITED = START + """
class Section(Enum):
    shop = "shop"
def h(): "What h does."
old = APIRouter(tags=["router"])
old.add_api_route("/x", h, tags=[Section.shop], summary="Short", openapi_extra={"x-n": 1})
app.include_router(old, prefix="/old", tags=["include"], deprecated=True)
app.include_router(old, prefix="/secret", include_in_schema=False)
"""


def test_what_a_route_gets_from_its_include(tmp_path, serve):
    """deprecated, tags and include_in_schema given at include_router, not on the route, must be shown."""
    server = serve(write(tmp_path / "p", {"main.py": INHERITED + END}))
    routes = {r["path"]: r for r in app_info(server)["routes"]}
    old, documented = routes["/old/x"], server.get("/openapi.json").json()["paths"]["/old/x"]["get"]
    for key in ("tags", "summary", "description", "deprecated"):
        assert old[key] == documented[key], key
    assert old["openapi_extra"] == {"x-n": 1}
    assert old["in_schema"] is True and routes["/secret/x"]["in_schema"] is False


# ---------------------------------------------------------------- the parameters

PARAMETERS = "from __future__ import annotations\n" + START + """
from decimal import Decimal
from typing import NewType, Optional
from uuid import UUID
UserId = NewType("UserId", int)
class Color(str, Enum):
    red = "r"

def key(x_key: Annotated[str, Header()]): ...
def session(sid: Annotated[Optional[str], Cookie()] = None, key=Depends(key)): yield
class Paging:
    def __init__(self, limit: Later = 10, page: int = 1): ...
def also_limit(limit: Later = 10): ...
Later = int

app = FastAPI(dependencies=[Depends(key)])
router = APIRouter(dependencies=[Depends(session)])

@router.get("/all/{user}/{id}")
def everything(user: UserId, id: UUID, response: Response, tasks: BackgroundTasks,
               query_id: Annotated[int, Query(alias="id")], paging: Annotated[Paging, Depends()],
               limit2=Depends(also_limit), color: Color = Color.red, since: datetime = datetime(2020, 1, 1),
               kind: Literal["a", "b"] = "a", ids: Annotated[set[int], Query()] = {1},
               price: Decimal = Decimal("1.5"), untyped="x", raw: Annotated[str, Header(convert_underscores=False)] = "",
               a_b: Annotated[str, Header(convert_underscores=False)] = "", none: int | None = None): ...

def by_include(tenant: str): ...
app.include_router(router, prefix="/r", dependencies=[Depends(by_include)])
"""


def test_parameters_are_those_of_the_documentation(tmp_path, serve):
    """Odd annotations and dependencies at every level (app, router, include, nested): same parameters as /openapi.json."""
    server = serve(write(tmp_path / "p", {"main.py": PARAMETERS + END}))
    found = parameters(app_info(server), "/r/all/{user}/{id}")
    documented = openapi_parameters(server, "/r/all/{user}/{id}")
    assert len(documented) == 17
    assert {key: p["required"] for key, p in found.items()} == documented
    assert all(p["type"] and isinstance(p["type"], str) for p in found.values())
    assert found["query", "limit"]["default"] == "10" and found["query", "tenant"]["default"] is None
    assert "2020" in found["query", "since"]["default"]


MODELS = START + """
class Filters(BaseModel):
    size: int = 10
    token: str = Field(alias="to-ken")
class Agent(BaseModel):
    x_name: str
@app.get("/search")
def search(filters: Annotated[Filters, Query()], agent: Annotated[Agent, Header()]): ...
"""


def test_a_model_of_query_parameters(tmp_path, serve):
    """A Pydantic model read from the query or the headers: the names used in the request are those of its fields."""
    server = serve(write(tmp_path / "p", {"main.py": MODELS + END}))
    found = parameters(app_info(server), "/search")
    assert {key: p["required"] for key, p in found.items()} == openapi_parameters(server, "/search")


BODIES = START + """
class Item(BaseModel):
    n: int
class Login(BaseModel):
    user: str
@app.post("/json")
def as_json(item: Item, more: Annotated[int, Body(alias="mo-re")] = 3): ...
@app.post("/yaml")
def as_yaml(item: Annotated[Item, Body(media_type="application/yaml")]): ...
@app.post("/upload")
def upload(title: Annotated[str, Form()], file: UploadFile, many: list[UploadFile]): ...
@app.post("/login")
def login(form: Annotated[Login, Form()]): ...
"""


@pytest.mark.parametrize("path, names", [
    ("/json", {"item", "mo-re"}), ("/yaml", {"item"}), ("/upload", {"title", "file", "many"}), ("/login", {"user"})])
def test_bodies(tmp_path, serve, path, names):
    """JSON, form and file bodies: the names to send, and the one media type that FastAPI documents for the request."""
    server = serve(write(tmp_path / "p", {"main.py": BODIES + END}))
    found = parameters(app_info(server), path)
    documented = server.get("/openapi.json").json()["paths"][path]["post"]["requestBody"]["content"]
    assert set(found) == {("body", name) for name in names}
    assert {p["media_type"] for p in found.values()} == set(documented)


def test_a_default_made_by_a_factory(tmp_path, serve):
    """default_factory: the parameter is optional, and an internal word of Pydantic is not its default."""
    source = START + '@app.get("/f")\ndef f(q: Annotated[list[int], Query(default_factory=list)]): ...\n'
    found = parameters(app_info(serve(write(tmp_path / "p", {"main.py": source + END}))), "/f")
    assert found["query", "q"]["required"] is False
    assert "Undefined" not in str(found["query", "q"]["default"])


# ---------------------------------------------------------------- strange apps

STRANGE = {
    "host route": 'app.router.routes.append(Host("api.example.com", app=Router([Route("/h", ok)])))',
    "own route class": """
class Everything(BaseRoute):
    def matches(self, scope): return Match.NONE, {}
from starlette.routing import Match
app.router.routes.append(Everything())""",
    "mounted function": """
async def asgi(scope, receive, send): ...
app.mount("/asgi", asgi)""",
    "app mounted in itself": 'app.mount("/again", app)',
    "two apps mounted in each other": 'b = FastAPI(); b.mount("/a", app); app.mount("/b", b)',
    "infinite default": '@app.get("/x")\ndef x(limit: float = float("inf"), low: float = float("nan")): ...',
    "default whose repr raises later": """
class Bad:
    ready = True
    def __repr__(self): return "Bad" if self.ready else 1 / 0
@app.get("/x")
def x(q: Annotated[Any, Query()] = Bad()): ...
Bad.ready = False""",
    "objects in openapi_extra": """
@app.get("/x", openapi_extra={"x-a": datetime(2020, 1, 1), "x-b": {1, 2}, "x-c": object()})
def x(): ...""",
    "NaN in openapi_extra": '@app.get("/x", openapi_extra={"x-a": float("nan")})\ndef x(): ...',
    "keys that are not text in openapi_extra": '@app.get("/x", openapi_extra={"x-a": {(1, 2): 3, None: 4}})\ndef x(): ...',
    "openapi_extra that contains itself": 'loop = {}; loop["x-loop"] = loop\n@app.get("/x", openapi_extra=loop)\ndef x(): ...',
    "tags that are not text": '@app.get("/x", tags=[1, object()])\ndef x(): ...\napp.openapi_tags = [{"name": object()}]',
    "title and version that are objects": 'app.title = object(); app.version = datetime(2020, 1, 1)',
    "half of an emoji": '@app.get("/x", summary="\\ud83d")\ndef x(): ...\napp.description = "\\ud83d"',
    "object that has every attribute": """
from unittest.mock import AsyncMock
app.router.routes.append(Route("/x", AsyncMock(return_value=PlainTextResponse("x"))))""",
    "function without a file": 'exec("def made(): ...")\napp.add_api_route("/x", made)',
    "unresolved annotation": '@app.get("/x", response_model=None)\ndef x(q: "Missing" = 1): ...',
}


@pytest.mark.parametrize("case", STRANGE)
def test_strange_app(tmp_path, serve, case):
    """One unusual thing in the app must not take away the whole answer, the page, or the app."""
    server = serve(write(tmp_path / "p", {"main.py": START + STRANGE[case] + END}))
    assert listed(app_info(server))["GET /ok"] == "ok"
    assert httpx.get(server.dashboards()[0], trust_env=False).status_code == 200
    assert server.get("/ok").json() == "fine"


# ---------------------------------------------------------------- the documentation

BROKEN = {
    "raises": "def mine(): raise RuntimeError('my reason')",
    "raises without a message": "def mine(): assert False",
    "returns nothing": "def mine(): return None",
    "returns an object": "def mine(): return {'info': object()}",
    "is async": "async def mine(): return {}",
    "calls sys.exit": "import sys\ndef mine(): sys.exit('my reason')",
}


@pytest.mark.parametrize("case", BROKEN)
def test_broken_openapi(tmp_path, serve, case):
    """The user's own app.openapi fails in many ways: the routes stay, and `problem` says something."""
    server = serve(write(tmp_path / "p", {"main.py": START + BROKEN[case] + "\napp.openapi = mine" + END}))
    info = app_info(server)
    assert listed(info) == {"GET /ok": "ok"}
    assert isinstance(info["problem"], str) and info["problem"].strip()
    assert server.get("/ok").json() == "fine"


COMPUTED = START + """
import os
class MyApp(FastAPI):
    def openapi(self):
        return {**super().openapi(), "x-mine": self.version}
app = MyApp(title="Shop " + os.environ["STAGE"], version="1", summary="Sélling", openapi_tags=[{"name": "a"}])
""" + END + """
app.version = "2"
app.description = "Set *later*"
"""


def test_name_and_documentation_of_the_running_app(tmp_path, serve):
    """Values from the environment, changed after openhood(app), and an openapi() of a subclass."""
    server = serve(write(tmp_path / "p", {"main.py": COMPUTED}), STAGE="été")
    info = app_info(server)
    assert [info[k] for k in ("name", "version", "summary", "description", "tags", "problem")] == [
        "Shop été", "2", "Sélling", "Set *later*", [{"name": "a"}], None]
    assert info["openapi"] == server.get("/openapi.json").json()
    assert info["openapi"]["x-mine"] == "2"


# ---------------------------------------------------------------- the app is not affected

@pytest.mark.parametrize("source", [FUNCTIONS, NESTED, INHERITED, PARAMETERS, MODELS, BODIES],
                         ids=["functions", "nested", "inherited", "parameters", "models", "bodies"])
def test_same_openapi_as_without_openhood(tmp_path, serve, source):
    """Reading the app must not change its documentation: same /openapi.json with OpenHood, asked first, and without."""
    # A route with two methods gets its operationId from a set: the same hash seed gives both servers the same order.
    files = {"main.py": source.replace(END, "") + END, "tools.py": TOOLS, "installed.py": "def answer(): return 1\n"}
    seen = serve(write(tmp_path / "with", files), "main:app", "--root-path", "/proxy", PYTHONHASHSEED=0)
    files["main.py"] = source.replace(END, "")
    alone = serve(write(tmp_path / "without", files), "main:app", "--root-path", "/proxy", PYTHONHASHSEED=0)
    app_info(seen)
    assert seen.get("/openapi.json").text == alone.up().get("/openapi.json").text


ADDED_LATER = START + """
@app.get("/enable")
def enable(): app.add_api_route("/plugin", ok)
"""
# The recipe of FastAPI's documentation, "Extending OpenAPI".
RECIPE = ADDED_LATER + """
from fastapi.openapi.utils import get_openapi
def custom_openapi():
    if not app.openapi_schema:
        app.openapi_schema = get_openapi(title="Mine", version="1", routes=app.routes)
    return app.openapi_schema
app.openapi = custom_openapi
"""


@pytest.mark.parametrize("source", [ADDED_LATER, RECIPE], ids=["default openapi", "custom openapi"])
def test_looking_does_not_freeze_the_documentation(tmp_path, serve, source):
    """The first document made is kept by the app: opening the dashboard must not make it before the app is complete."""
    seen = serve(write(tmp_path / "with", {"main.py": source + END}))
    alone = serve(write(tmp_path / "without", {"main.py": source})).up()
    app_info(seen)
    for server in (alone, seen):
        server.get("/enable")
        assert "/plugin" in server.get("/openapi.json").json()["paths"], "alone" if server is alone else "with OpenHood"


def test_two_apps_in_one_process(tmp_path, serve):
    """An app and the app mounted in it, both given to OpenHood: each dashboard must describe its own app."""
    shop = 'from fastapi import FastAPI\nfrom openhood import openhood\nshop = FastAPI(title="Shop")\n'
    shop += '@shop.get("/s")\ndef s(): ...\nopenhood(shop, port=PORT)\n'
    main = START + 'from shop import shop\napp.mount("/shop", shop)\n' + END
    server = serve(write(tmp_path / "p", {"shop.py": shop, "main.py": main})).up()
    server.get("/shop/s")  # a mounted app is not told that the server starts: its dashboard opens at its first request
    found = [httpx.get(a + "/api/app", trust_env=False).json() for a in server.dashboards(2)]
    assert {info["name"]: set(listed(info)) for info in found} == {
        "FastAPI": {"GET /ok", "GET /shop/s"}, "Shop": {"GET /s"}}


def test_very_many_routes(tmp_path, serve):
    """3000 routes made in a loop: all are listed."""
    source = START + "for i in range(3000):\n    app.add_api_route(f'/n/{i}', ok)\n"
    assert len(listed(app_info(serve(write(tmp_path / "p", {"main.py": source + END}))))) == 3001
