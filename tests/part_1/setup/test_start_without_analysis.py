"""OpenHood starts with the app, reads no project file, and its dashboard answers from the first moment.

Groups: 1 first moments, 2 nothing read at start, 3 what is installed, 4 kinds of apps, 5 running a route,
6 the JSON addresses, 7 strangers and odd requests, 8 the app is unchanged, 9 ways to serve.
"""
import base64
import importlib.metadata
import json
import os
import re
import signal
import socket
import sqlite3
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import quote, urlsplit

import httpx
import pytest

from conftest import APP, NO_OPENHOOD, Server, clean_env, free_port, is_open, wait_for, write

KITCHEN = '''
import asyncio, sys
from typing import Annotated
from fastapi import APIRouter, FastAPI, Header, WebSocket
from fastapi.responses import StreamingResponse
from pydantic import AfterValidator, BaseModel, TypeAdapter
from starlette.applications import Starlette
from starlette.concurrency import run_in_threadpool
from starlette.endpoints import HTTPEndpoint
from starlette.responses import JSONResponse, PlainTextResponse
from starlette.routing import Route
from openhood import openhood
import somelib

app = FastAPI(title="Kit" + "chen", version="9.1", summary="Short", description="Long",
              openapi_tags=[{"name": "sums", "description": "Numbers"}])

class Item(BaseModel):
    name: str
    qty: int = 1

def helper(n):
    total = n * 2
    return total

@app.get("/double/{n}", tags=["sums"])
def double(n: int, q: str = "x"):
    return {"value": helper(n), "q": q}

@app.get("/first/{n}")
@app.get("/second/{n}")
def shared(n: int):
    return n

@app.api_route("/multi", methods=["GET", "POST", "DELETE"])
async def multi():
    return "m"

@app.get("/hidden", include_in_schema=False)
def hidden(z: int = 3):
    return z

@app.post("/items")
def create(item: Item, x_mark: str = Header("none")):
    return {"item": item, "mark": x_mark}

@app.websocket("/ws/{room}")
async def ws(websocket: WebSocket, room: str):
    await websocket.accept()
    await websocket.send_text(room)
    await websocket.close()

router = APIRouter(prefix="/r", tags=["routed"])
@router.get("/one")
def one():
    return 1
app.include_router(router)

class Page(HTTPEndpoint):
    async def get(self, request):
        return PlainTextResponse("page")
    async def post(self, request):
        return PlainTextResponse(await request.body())
app.add_route("/page", Page)

async def text(request):
    return PlainTextResponse("page")
app.add_route("/text", text)

async def plain(request):
    return JSONResponse({"got": (await request.body()).decode()})
app.add_route("/plain/{a}", plain, methods=["GET", "POST", "PUT", "PATCH", "DELETE"])

inner = FastAPI(title="Inner")
@inner.get("/in")
def inside():
    return "in"
app.mount("/sub", inner)
app.mount("/star", Starlette(routes=[Route("/s", plain)]))

@app.get("/boom")
def boom():
    raise ValueError("broken")

@app.get("/stream")
def stream():
    return StreamingResponse((f"{i};" for i in range(3)), media_type="text/plain")

def each(n):
    return n + 1

def checked(n):
    return n
CHECKED = TypeAdapter(Annotated[int, AfterValidator(checked)])

@app.get("/through")
async def through():
    CHECKED.validate_python(1)
    return [somelib.twice(each, 1), await run_in_threadpool(helper, 4)]

@app.get("/slow")
async def slow():
    await asyncio.sleep(60)

@app.get("/modules")
def modules():
    return sorted({name.partition(".")[0] for name in sys.modules} - set(sys.stdlib_module_names))

openhood(app, port=PORT)
'''
SOMELIB = "def twice(f, n):\n    return f(f(n))\n"

FAILING_OPENAPI = """
from fastapi import FastAPI
from openhood import openhood
app = FastAPI(title="T")
@app.get("/a")
def a(n: int = 1): return n
def broken():
    BODY
app.openapi = broken
openhood(app, port=PORT)
"""
NO_ROUTE = "from fastapi import FastAPI\nfrom openhood import openhood\napp = FastAPI(openapi_url=None)\nopenhood(app, port=PORT)\n"

JSON_ADDRESSES = ["/api/app", "/api/live", "/api/overview", "/api/runs", "/api/known?route=0"]
ALL_ADDRESSES = ["/", "/style.css", *JSON_ADDRESSES]


# --- helpers ---------------------------------------------------------------------------------------------------------

def dashboard(folder, file="main.py"):
    """The address written in the project's source, once it answers: the dashboard opens just after the app."""
    port = int(re.search(r"port=(\d+)", (folder / file).read_text()).group(1))
    wait_for(lambda: is_open(port), "the dashboard")
    return f"http://127.0.0.1:{port}"


def ask(address, path="", **options):
    return httpx.request(options.pop("method", "GET"), address + path, trust_env=False, timeout=8, **options)


def raw(address, data, wait=5):
    """The first line answered to raw bytes; '' when the connection is cut without an answer."""
    with socket.create_connection(("127.0.0.1", urlsplit(address).port), timeout=wait) as s:
        s.sendall(data)
        try:
            return s.makefile("rb").readline().decode("latin-1").strip()
        except ConnectionError:
            return ""


def errors_printed(server):
    """The last line of each traceback in the terminal, without its code lines."""
    if "Traceback" not in server.err + server.out:
        return []
    return re.findall(r"^[\w.]*(?:Error|Exception|Interrupt)\b.*", server.err + server.out, re.M) or ["a traceback"]


def first_answer(url, limit=15):
    """Wait, without a pause, for the first answer of the app."""
    end = time.monotonic() + limit
    while time.monotonic() < end:
        try:
            return httpx.get(url, trust_env=False, timeout=8)
        except httpx.TransportError:
            time.sleep(0.005)
    pytest.fail(f"{url} never answered")


def run(address, path, method="GET", **request):
    """Run a route as the API page does: the body goes in base64. Returns its events, once it is done."""
    body = {"route": "route:0", "method": method, "path": path, "query": "", "headers": [], **request}
    body["body"] = base64.b64encode(request.get("body", "").encode()).decode()
    started = ask(address, "/api/run", method="POST", json=body)
    assert started.status_code == 200
    events = []

    def done():
        answer = ask(address, f"/api/run?id={started.json()['id']}&since={len(events)}").json()
        events.extend(answer["events"])
        return answer["done"]
    wait_for(done, f"the end of the run of {path}", limit=8)
    return events


def answered(events):
    return next(e for e in events if e["t"] == "response")


# A module Python loads by itself at start: it writes down what the process opens, lists and starts.
SPY = """
import os, sys
_log = os.open(os.environ["SPY_LOG"], os.O_WRONLY | os.O_CREAT | os.O_APPEND)
def _spy(event, args):
    if event in ("open", "os.listdir", "os.scandir", "import", "subprocess.Popen", "os.fork", "os.forkpty",
                 "os.posix_spawn", "os.exec", "os.system"):
        os.write(_log, f"{event} {args[0]!r}\\n".encode("utf-8", "replace"))
sys.addaudithook(_spy)
"""


@pytest.fixture
def spied(serve, tmp_path):
    """spied(folder) starts a server and returns it with a function giving what its process did."""
    def start(folder, *args, **env):
        write(tmp_path / "spy", {"sitecustomize.py": SPY})
        log = tmp_path / "spy.log"
        server = serve(folder, *args, PYTHONPATH=tmp_path / "spy", SPY_LOG=log, **env)
        return server, lambda: log.read_text(encoding="utf-8").splitlines()
    return start


@pytest.fixture(scope="module")
def kitchen(tmp_path_factory):
    """One app with every kind of route, for the tests that only look."""
    top = tmp_path_factory.mktemp("kitchen")
    folder = write(top / "my project", {"main.py": KITCHEN, "requirements.txt": ""})
    write(top / "lib", {"somelib.py": SOMELIB})
    server = Server(folder, clean_env(top / "data", PYTHONPATH=top / "lib"), top / "log")
    server.dash = dashboard(folder)
    try:
        server.up().dashboards()
        yield server
    finally:
        server.kill()


# --- 1. the first moments --------------------------------------------------------------------------------------------

@pytest.mark.parametrize("address", ["/", "/api/app", "/api/live", "/api/overview", "/api/runs"])
def test_first_request_to_the_dashboard_is_answered(serve, tmp_path, address):
    """Tries to catch a waiting page or a 503 by asking the instant the app has answered."""
    folder = write(tmp_path / "p", {"main.py": APP})
    server = serve(folder)
    assert first_answer(server.url + "/double/2").json() == {"value": 4}
    answer = ask(dashboard(folder), address)
    assert answer.status_code == 200
    if address.startswith("/api"):
        answer.json()


def test_many_first_requests_at_the_same_moment(serve, tmp_path):
    """Tries to break the first opening of the runs file with 60 simultaneous first requests."""
    folder = write(tmp_path / "p", {"main.py": APP})
    server = serve(folder)
    first_answer(server.url + "/double/2")
    with ThreadPoolExecutor(60) as pool:
        codes = list(pool.map(lambda i: ask(dashboard(folder), ALL_ADDRESSES[i % len(ALL_ADDRESSES)]).status_code, range(60)))
    assert codes == [200] * 60
    assert errors_printed(server) == []


@pytest.fixture
def old_runs(serve, tmp_path, data):
    """A project already run once: (its folder, its runs file)."""
    folder = write(tmp_path / "p", {"main.py": APP})
    server = serve(folder).up()
    server.get("/double/2")
    server.paths(1)
    server.stop()
    return folder, next(data.rglob("runs.db"))


def make_large(file):
    with sqlite3.connect(file) as db:
        db.execute("PRAGMA foreign_keys=OFF")
        columns = [c[1] for c in db.execute("PRAGMA table_info(run)") if c[1] != "id"]
        names = ",".join(columns)
        db.execute(f"WITH RECURSIVE n(i) AS (SELECT 1 UNION ALL SELECT i+1 FROM n WHERE i<9900) "
                   f"INSERT INTO run ({names}) SELECT {names} FROM (SELECT * FROM run LIMIT 1), n")
        db.execute("WITH RECURSIVE n(i) AS (SELECT 1 UNION ALL SELECT i+1 FROM n WHERE i<3000) "
                   "INSERT INTO payload (sha256, body) SELECT randomblob(32), hex(randomblob(20000)) FROM n")
    db.close()
    assert file.stat().st_size > 100e6


def make_garbage(file):
    file.write_bytes(b"this is not a database " * 1000)


def make_cut(file):
    file.write_bytes(file.read_bytes()[:5000])


def make_empty(file):
    file.write_bytes(b"")


def make_folder(file):
    file.unlink()
    file.mkdir()


@pytest.mark.parametrize("damage", [make_large, make_garbage, make_cut, make_empty, make_folder])
def test_state_of_the_runs_file_does_not_delay_the_dashboard(serve, old_runs, damage):
    """Tries to make the first answers fail or wait because of a large, damaged or impossible runs file."""
    folder, file = old_runs
    for extra in file.parent.glob("runs.db-*"):
        extra.unlink()
    damage(file)
    server = serve(folder)
    assert first_answer(server.url + "/double/2").json() == {"value": 4}
    began = time.monotonic()
    with ThreadPoolExecutor(8) as pool:
        codes = dict(zip(ALL_ADDRESSES, pool.map(lambda a: ask(dashboard(folder), a).status_code, ALL_ADDRESSES)))
    assert codes == dict.fromkeys(ALL_ADDRESSES, 200)
    assert time.monotonic() - began < 4
    assert errors_printed(server) == []
    assert server.saved_or_explained("/double/2")


@pytest.mark.parametrize("held", [1.5, 30], ids=["for a moment", "all the time"])
def test_runs_file_held_by_another_program(serve, old_runs, held):
    """Tries to block or cut the first answers while another program holds the runs file, so that it is slow to open."""
    folder, file = old_runs
    other = sqlite3.connect(file, isolation_level=None, check_same_thread=False)
    other.execute("PRAGMA locking_mode=EXCLUSIVE")
    other.execute("BEGIN EXCLUSIVE")
    release = threading.Timer(held, other.close)
    release.start()

    def status(address):
        try:
            return httpx.get(dashboard(folder) + address, trust_env=False, timeout=12).status_code
        except httpx.TransportError as error:
            return type(error).__name__
    try:
        server = serve(folder)
        assert first_answer(server.url + "/double/2").json() == {"value": 4}
        with ThreadPoolExecutor(8) as pool:
            assert dict(zip(ALL_ADDRESSES, pool.map(status, ALL_ADDRESSES))) == dict.fromkeys(ALL_ADDRESSES, 200)
        assert errors_printed(server) == []
    finally:
        release.cancel()
        other.close()


# --- 2. nothing is read at start -------------------------------------------------------------------------------------

def test_files_the_app_does_not_import_are_never_opened(spied, tmp_path):
    """Tries to catch openhood opening, listing or importing files that the app itself never uses."""
    folder = write(tmp_path / "p", {
        "main.py": APP, "pyproject.toml": "", "unused/broken.py": "def (:\n", "unused/escape.py": "x = '\\d'\n",
        "unused/huge.py": "x = 1\n" * 500_000, "unused/acts.py": "open('IT_RAN', 'w'); print('IT_RAN')\n",
        **{f"unused/many/m{i}.py": f"def f{i}(): pass\n" for i in range(400)}})
    (folder / "unused/bytes.py").write_bytes(b"\xff\xfe\x00 = 1")
    (folder / "unused/closed.py").write_text("x = 1")
    (folder / "unused/closed.py").chmod(0)
    (folder / "unused/nowhere.py").symlink_to(folder / "missing.py")
    server, did = spied(folder)
    first_answer(server.url + "/double/2")
    for address in ALL_ADDRESSES:
        assert ask(dashboard(folder), address).status_code == 200
    server.functions("/double/3")
    time.sleep(1)
    assert any("main.py" in line for line in did()), "the spy sees nothing"
    assert [line for line in did() if "unused" in line] == []
    assert not (folder / "IT_RAN").exists()
    printed = [line for line in server.out.splitlines() if not line.startswith(("INFO:", "[openhood] http"))]
    assert printed == [] and "unused" not in server.err and "Warning" not in server.err


def test_no_other_process_is_started(spied, tmp_path):
    """Tries to catch a subprocess, a fork or a spawn during start, first requests and a run."""
    folder = write(tmp_path / "p", {"main.py": APP})
    server, did = spied(folder)
    server.functions("/double/2")
    run(dashboard(folder), "/double/3")
    table = subprocess.run(["ps", "-A", "-o", "ppid="], capture_output=True, text=True).stdout.split()
    assert str(server.process.pid) not in table
    assert [line for line in did() if line.startswith(("subprocess", "os.fork", "os.posix", "os.exec", "os.system"))] == []


# --- 3. what is installed --------------------------------------------------------------------------------------------

def test_openhood_asks_for_fastapi_only_and_has_no_command(python, tmp_path):
    """Tries to find a dependency, a command or a runnable package left behind."""
    needs = [r for r in importlib.metadata.requires("openhood") or [] if "extra ==" not in r]
    assert len(needs) == 1 and re.match(r"fastapi[^a-z-]", needs[0]), needs
    assert [e for e in importlib.metadata.distribution("openhood").entry_points if e.group == "console_scripts"] == []
    assert not list((tmp_path / sys.executable).parent.glob("openhood*"))
    ended = python(tmp_path, "-m", "openhood", ".")
    assert ended.returncode != 0 and "Traceback" not in ended.stderr


def test_openhood_loads_no_other_library(serve, tmp_path):
    """Tries to find a library that is in memory only because openhood is on."""
    write(tmp_path / "lib", {"somelib.py": SOMELIB})
    loaded = {}
    for on in ("1", "0"):
        folder = write(tmp_path / f"p{on}", {"main.py": KITCHEN})
        server = serve(folder, **({} if on == "1" else NO_OPENHOOD), PYTHONPATH=tmp_path / "lib").up()
        if on == "1":
            for address in ALL_ADDRESSES:
                ask(dashboard(folder), address)
            run(dashboard(folder), "/double/1")
        loaded[on] = set(server.get("/modules").json())
    assert loaded["1"] - loaded["0"] <= {"openhood"}


# --- 4. kinds of apps ------------------------------------------------------------------------------------------------

ROUTES = {
    ("GET", "/double/{n}"): "double", ("GET", "/first/{n}"): "shared", ("GET", "/second/{n}"): "shared",
    ("GET", "/multi"): "multi", ("POST", "/multi"): "multi", ("DELETE", "/multi"): "multi",
    ("GET", "/hidden"): "hidden", ("POST", "/items"): "create", ("WEBSOCKET", "/ws/{room}"): "ws",
    ("GET", "/r/one"): "one", ("GET", "/page"): "Page", ("POST", "/page"): "Page", ("GET", "/text"): "text",
    **{(m, "/plain/{a}"): "plain" for m in ("GET", "POST", "PUT", "PATCH", "DELETE")},
    ("GET", "/sub/in"): "inside", ("GET", "/star/s"): "plain", ("GET", "/boom"): "boom", ("GET", "/stream"): "stream",
    ("GET", "/through"): "through", ("GET", "/modules"): "modules", ("GET", "/slow"): "slow"}


def test_every_kind_of_route_is_listed_once(kitchen):
    """Tries to lose, double or misname a route: hidden, mounted, routed, plain, class, several methods, WebSocket."""
    routes = ask(kitchen.dash, "/api/app").json()["routes"]
    assert sorted((r["method"], r["path"], r["function"]) for r in routes) == sorted((*k, v) for k, v in ROUTES.items())
    source = KITCHEN.splitlines()
    for r in routes:
        assert r["file"] == "main.py"
        near = "\n".join(source[r["line"] - 1:r["line"] + 3])
        assert re.search(rf"(def|class) {r['function']}\b", near), r


@pytest.mark.parametrize("path, function", [
    ("/double/4", "double"), ("/first/1", "shared"), ("/second/1", "shared"), ("/multi", "multi"), ("/hidden", "hidden"),
    ("/r/one", "one"), ("/page", "Page.get"), ("/plain/x", "plain"), ("/sub/in", "inside"), ("/star/s", "plain")])
def test_a_request_to_each_kind_of_route_is_saved_with_its_function(kitchen, path, function):
    """Tries to find a kind of route whose requests are not recorded, now that no file is read beforehand."""
    assert function in kitchen.functions(path)


def test_websocket_run_is_saved(kitchen):
    """Tries to lose the run of a WebSocket route."""
    from websockets.sync.client import connect
    with connect(kitchen.url.replace("http", "ws") + "/ws/blue", proxy=None) as ws:
        assert ws.recv() == "blue"
    wait_for(lambda: "/ws/blue" in [r["path"] for r in kitchen.saved()["runs"]], "the WebSocket run", limit=5)


def test_a_class_handler_is_described_as_a_function_is(kitchen):
    """Tries to get another description of the same answer when the handler is a class instead of a function."""
    kitchen.functions("/page"), kitchen.functions("/text")
    runs = {r["path"]: (r["input_label"], r["output_label"]) for r in kitchen.saved()["runs"] if r["method"] == "GET"}
    assert runs["/page"] == runs["/text"]


@pytest.mark.parametrize("body", [
    "raise RuntimeError('no document')", "return None", "return {'a': {1, 2}}", "return {'a': float('nan')}",
    "return 'text'", "return {}", "raise SystemExit(3)", "return broken()", "loop = {}; loop['a'] = loop; return loop"])
def test_openapi_that_fails(serve, tmp_path, body):
    """Tries to stop the dashboard with an app whose openapi() raises or returns something unusable."""
    folder = write(tmp_path / "p", {"main.py": FAILING_OPENAPI.replace("BODY", body)})
    server = serve(folder).up()
    dash = dashboard(folder)
    server.dashboards()
    for address in ALL_ADDRESSES:
        answer = ask(dash, address)
        assert answer.status_code == 200, address
        if address.startswith("/api"):
            json.loads(answer.text, parse_constant=lambda c: pytest.fail(f"{address} holds {c}: a browser cannot read it"))
    app = ask(dash, "/api/app").json()
    assert [(r["path"], r["parameters"][0]["name"]) for r in app["routes"]] == [("/a", "n")]
    if "raise" in body:
        assert app["problem"]
    assert answered(run(dash, "/a"))["status"] == 200
    assert server.get("/a").json() == 1


ODD_APP = """
import functools
import somelib
from fastapi import FastAPI
from fastapi.routing import APIRoute
from fastapi.staticfiles import StaticFiles
from starlette.responses import PlainTextResponse
from starlette.routing import Host, Mount, Route, Router
from openhood import openhood
app = FastAPI(title="<b>T</b>")
def base(n: int = 1): return n
class Callable:
    def __call__(self, n: int = 1): return n
    def method(self, n: int = 1): return n
    @classmethod
    def shared(cls, n: int = 1): return n
made = {}
exec("def made_up(n: int = 1): return n", made)
async def asgi(scope, receive, send): await PlainTextResponse("asgi")(scope, receive, send)
app.get("/value")(HANDLER)
app.mount("/files", StaticFiles(directory="."))
app.mount("/asgi", asgi)
app.router.routes.append(Host("other.local", Router([Route("/h", lambda request: PlainTextResponse("h"))])))
openhood(app, port=PORT)
@app.get("/late")
def late(): return "late"
"""


@pytest.mark.parametrize("handler", ["lambda n=1: n", "functools.partial(base, n=1)", "Callable()", "Callable().method", "Callable.shared",
                                     "made['made_up']", "somelib.twice", "functools.lru_cache(base)", "functools.wraps(base)(lambda **k: 1)"])
def test_odd_handlers(serve, tmp_path, handler):
    """Tries to break the list of routes with a handler that has no plain function, name or file behind it."""
    folder = write(tmp_path / "p", {"main.py": ODD_APP.replace("HANDLER", handler)})
    write(tmp_path / "lib", {"somelib.py": "def twice(n: int = 1): return n\n"})
    server = serve(folder, PYTHONPATH=tmp_path / "lib").up()
    server.dashboards()
    assert {a: ask(dashboard(folder), a).status_code for a in ALL_ADDRESSES} == dict.fromkeys(ALL_ADDRESSES, 200)
    paths = [r["path"] for r in ask(dashboard(folder), "/api/app").json()["routes"]]
    assert "/value" in paths and "/late" in paths
    assert server.get("/value").status_code == answered(run(dashboard(folder), "/value"))["status"]
    assert server.get("/asgi/x").text == "asgi"
    assert errors_printed(server) == []


def test_app_without_route(serve, tmp_path):
    """Tries to break the dashboard with an app that has nothing to show."""
    folder = write(tmp_path / "p", {"main.py": NO_ROUTE})
    server = serve(folder).up()
    server.dashboards()
    assert [ask(dashboard(folder), a).status_code for a in ALL_ADDRESSES] == [200] * len(ALL_ADDRESSES)
    assert ask(dashboard(folder), "/api/app").json()["routes"] == []
    assert errors_printed(server) == []


# --- 5. running a route from the API page ----------------------------------------------------------------------------

@pytest.mark.parametrize("path, request_, status, body, functions", [
    ("/double/5", {"query": "q=y"}, 200, {"value": 10, "q": "y"}, ["double", "helper"]),
    ("/double/x", {}, 422, None, []),
    ("/items", {"method": "POST", "body": '{"name": "pen"}', "headers": [["content-type", "application/json"], ["x-mark", "blue"]]},
     200, None, ["create"]),
    ("/plain/a", {"method": "PUT", "body": "free text"}, 200, {"got": "free text"}, ["plain"]),
    ("/plain/a", {"method": "PATCH", "body": "free text"}, 200, {"got": "free text"}, ["plain"]),
    ("/page", {"method": "POST", "body": "hello"}, 200, "hello", ["Page.post"]),
    ("/sub/in", {}, 200, "in", ["inside"]), ("/star/s", {}, 200, {"got": ""}, ["plain"]), ("/hidden", {"query": "z=8"}, 200, 8, ["hidden"]),
    ("/boom", {}, 500, None, ["boom"]), ("/stream", {}, 200, "0;1;2;", ["stream"]), ("/nowhere", {}, 404, None, [])])
def test_running_a_route_from_the_dashboard(kitchen, path, request_, status, body, functions):
    """Tries to get a wrong answer or a wrong list of functions from a run started by the dashboard."""
    events = run(kitchen.dash, path, **request_)
    end = answered(events)
    assert end["status"] == status
    if body is not None:
        got = end["body"]
        assert got == body or json.loads(got) == body
    ran = [e["qualname"] for e in events if e["t"] == "start" and "<" not in e["qualname"]]
    assert ran == functions


def test_functions_of_a_run_have_values_and_code(kitchen):
    """Tries to get a function panel without its values, its lines or its code."""
    events = run(kitchen.dash, "/double/5")
    start = next(e for e in events if e["t"] == "start" and e["name"] == "helper")
    end = next(e for e in events if e["t"] == "end" and e["id"] == start["id"])
    assert start["args"] == [{"name": "n", "value": "5"}] and end["value"] == "10"
    assert {"total": "10"} in [{v["name"]: v["after"]} for v in end["vars"]]
    code = ask(kitchen.dash, f"/api/code?file=main.py&name=helper&line={start['line']}")
    assert code.status_code == 200 and "total = n * 2" in json.dumps(code.json())


@pytest.mark.parametrize("function, library", [("each", "somelib"), ("checked", "pydantic")],
                         ids=["plain library", "compiled library"])
def test_library_that_calls_back_is_named(kitchen, function, library):
    """Tries to lose the library standing between two functions of the project."""
    starts = [e for e in run(kitchen.dash, "/through") if e["t"] == "start"]
    assert [e["name"] for e in starts] == ["through", "checked", "each", "each", "helper"]
    assert all(library in json.dumps(e["via"]) for e in starts if e["name"] == function)


# --- 6. the JSON addresses -------------------------------------------------------------------------------------------

def test_content_of_app_and_live(kitchen):
    """Tries to find a missing or wrong field in /api/app and /api/live."""
    app = ask(kitchen.dash, "/api/app").json()
    document = kitchen.get("/openapi.json").json()
    expected = {"project": "my project", "name": "Kitchen", "version": "9.1", "summary": "Short", "description": "Long",
                "tags": [{"name": "sums", "description": "Numbers"}], "problem": None, "openapi": document}
    assert {k: app[k] for k in expected} == expected
    assert ask(kitchen.dash, "/api/live").json() == {"live": True, "openapi": document}
    unknown = {r["function"] for r in app["routes"] if not r["parameters_known"]}
    assert unknown == {"Page", "text", "plain"}
    parameters = {p["name"]: (p["in"], p["required"]) for r in app["routes"] if r["function"] == "double" for p in r["parameters"]}
    assert parameters == {"n": ("path", True), "q": ("query", False)}


@pytest.mark.parametrize("address", ["/api/graph", "/api/routes", "/api/model", "/api/facts", "/api/source"])
def test_removed_addresses(kitchen, address):
    """Tries to reach what the old analysis served."""
    assert ask(kitchen.dash, address).status_code == 404
    assert ask(kitchen.dash, address + "?id=1&name=Item&file=main.py").status_code == 404


# --- 7. strangers and odd requests -----------------------------------------------------------------------------------

@pytest.mark.parametrize("header, value, allowed", [
    ("Host", "evil.com", False), ("Host", "localhost.evil.com", False), ("Host", "127.0.0.1.evil.com", False),
    ("Host", "", False), ("Host", "127.0.0.1@evil.com", False), ("Host", "localhost", True), ("Host", "127.0.0.1", True),
    ("Origin", "http://evil.com", False), ("Origin", "null", False), ("Origin", "http://127.0.0.1.evil.com", False),
    ("Origin", "http://localhost:3000", False), ("Origin", "http://[::1", False), ("Origin", "SELF", True)])
def test_other_websites_are_refused(kitchen, header, value, allowed):
    """Tries to read data, or run a route, with a foreign or malformed Host or Origin."""
    headers = {"Host": urlsplit(kitchen.dash).netloc, "Content-Type": "application/json",
               header: value.replace("SELF", kitchen.dash)}
    lines = "".join(f"{k}: {v}\r\n" for k, v in headers.items())
    body = json.dumps({"route": "", "method": "GET", "path": "/r/one", "query": "", "headers": [], "body": ""})
    asked = [f"GET {a} HTTP/1.1\r\n{lines}\r\n" for a in ("/", "/api/app", "/api/runs")]
    asked.append(f"POST /api/run HTTP/1.1\r\n{lines}Content-Length: {len(body)}\r\n\r\n{body}")
    codes = [raw(kitchen.dash, text.encode()).split(" ")[1:2] for text in asked]
    assert codes == [["200" if allowed else "403"]] * 4


ODD = {"missing": None, "empty": "", "zero": "0", "negative": "-1", "huge": "9" * 30, "over the int limit": "9" * 5000,
       "text": "abc", "decimal": "1.5", "superscript": "²", "arabic": "٣٣٣٣٣", "nul": "\0", "bytes": b"\xff"}


@pytest.mark.parametrize("odd", ODD)
def test_odd_numbers_in_addresses(kitchen, odd):
    """Tries to cut the connection or print a traceback with something that is not a usable number."""
    before = len(errors_printed(kitchen))
    given = ODD[odd]
    codes = {}
    for address, name in [("/api/saved?", "id"), ("/api/run?", "id"), ("/api/function?route=1&", "id"),
                          ("/api/code?file=main.py&name=nothing&", "line")]:
        target = address + ("" if given is None else f"{name}={quote(given)}")
        codes[address] = raw(kitchen.dash, f"GET {target} HTTP/1.1\r\nHost: localhost\r\n\r\n".encode())[9:12]
    assert codes == dict.fromkeys(codes, "404")
    # Filters: there is no "not found" for them, but they must answer.
    for address in ["/api/known?route=", "/api/runs?route=", "/api/runs?after=", "/api/runs?before="]:
        target = address + quote(given or "")
        assert raw(kitchen.dash, f"GET {target} HTTP/1.1\r\nHost: localhost\r\n\r\n".encode())[9:12] in ("200", "404"), address
    assert len(errors_printed(kitchen)) == before


@pytest.mark.parametrize("since", ["", "-1", "-99999", "9" * 30, "9" * 5000, "abc", "²"])
def test_odd_since_on_a_real_run(kitchen, since):
    """Tries to break the address that gives a run's events with an odd position, on a run that exists."""
    before = len(errors_printed(kitchen))
    body = {"route": "", "method": "GET", "path": "/r/one", "query": "", "headers": [], "body": ""}
    number = ask(kitchen.dash, "/api/run", method="POST", json=body).json()["id"]
    assert ask(kitchen.dash, f"/api/run?id={number}&since={quote(since)}").status_code in (200, 404)
    assert len(errors_printed(kitchen)) == before


@pytest.mark.parametrize("path", [
    "/" + "a" * 50_000, "/../../../../etc/passwd", "/%2e%2e/%2e%2e/%2e%2e/etc/passwd", "//etc/passwd", "/..%2f..%2fmain.py",
    "/main.py", "/style.css/../../server.py", "/%00", "/%ff", "/api", "/api/", "/api/app/", "/api/nothing", "*",
    "/api/code?file=../../../../etc/passwd&name=root&line=1", "/api/code?file=/etc/passwd&name=root&line=1",
    "/api/code?file=main.py%00&name=x&line=1", "/api/code?file=requirements.txt&name=x&line=1"])
def test_odd_paths(kitchen, path):
    """Tries to read a file outside the dashboard, or to break it, with a strange path."""
    before = len(errors_printed(kitchen))
    assert raw(kitchen.dash, f"GET {path} HTTP/1.1\r\nHost: localhost\r\n\r\n".encode())[9:12] == "404"
    assert len(errors_printed(kitchen)) == before


FIELDS = [("path", None), ("path", 3), ("path", "\ud800"), ("query", None), ("query", []), ("headers", "abc"), ("headers", [["a"]]),
          ("headers", [["a", "ü€"]]), ("headers", {"a": "b"}), ("body", {}), ("body", 3), ("method", None), ("route", []),
          ("method", "WEBSOCKET"), ("body", "x" * 3_000_000)]


@pytest.mark.parametrize("body", [b"", b"{", b"null", b"[]", b"3", b"\xff\xfe", b"[" * 100_000, b"{}",
                                  *[json.dumps({"route": "", "method": "GET", "path": "/r/one", "query": "", "headers": [],
                                                "body": "", name: value}).encode() for name, value in FIELDS]],
                         ids=lambda b: b[:70].decode("latin-1") if len(b) < 60 else None)
def test_unexpected_post_does_not_stop_anything(kitchen, body):
    """Tries to stop the dashboard or the app with a body the page would never send."""
    try:
        ask(kitchen.dash, "/api/run", method="POST", content=body, headers={"Content-Type": "application/json"})
    except httpx.TransportError:
        pass
    assert ask(kitchen.dash, "/api/live").status_code == 200
    assert kitchen.get("/r/one").json() == 1
    assert answered(run(kitchen.dash, "/r/one"))["status"] == 200


@pytest.mark.parametrize("length", ["-1", "abc", "", "99999999999999", "50"])
def test_post_with_a_wrong_length(kitchen, length):
    """Tries to block or stop the dashboard with a Content-Length that lies."""
    with socket.create_connection(("127.0.0.1", urlsplit(kitchen.dash).port)) as s:
        s.sendall(f"POST /api/run HTTP/1.1\r\nHost: localhost\r\nContent-Type: application/json\r\nContent-Length: {length}\r\n\r\n{{}}".encode())
        assert ask(kitchen.dash, "/api/live").status_code == 200
    assert answered(run(kitchen.dash, "/r/one"))["status"] == 200


# --- 8. the app is unchanged -----------------------------------------------------------------------------------------

def test_same_answers_with_and_without_openhood(serve, tmp_path):
    """Tries to find one answer, header or status that openhood changes."""
    write(tmp_path / "lib", {"somelib.py": SOMELIB})
    asked = [("GET", p) for p in ("/double/4", "/double/x", "/first/1", "/second/1", "/multi", "/hidden", "/hidden?z=a", "/r/one", "/page",
                                  "/plain/x", "/sub/in", "/sub/openapi.json", "/star/s", "/boom", "/stream", "/through", "/nowhere",
                                  "/openapi.json", "/docs", "/r/one/")]
    asked += [("POST", "/items"), ("POST", "/page"), ("PUT", "/plain/x"), ("DELETE", "/multi"), ("PUT", "/multi"),
              ("HEAD", "/r/one"), ("HEAD", "/page"), ("OPTIONS", "/multi")]
    answers = {}
    for on in ("1", "0"):
        server = serve(write(tmp_path / f"p{on}", {"main.py": KITCHEN}), **({} if on == "1" else NO_OPENHOOD), PYTHONPATH=tmp_path / "lib", PYTHONHASHSEED=0).up()
        for method, path in asked:
            content = b'{"name": "pen"}' if method in ("POST", "PUT") else None
            r = httpx.request(method, server.url + path, content=content, trust_env=False, headers={"Content-Type": "application/json"} if content else None)
            headers = sorted((k, v.replace(str(server.port), "")) for k, v in r.headers.items() if k != "date")
            answers.setdefault((method, path), []).append((r.status_code, headers, r.content))
        assert ("[openhood]" in server.out) == (on == "1")
    assert {k: v for k, v in answers.items() if v[0] != v[1]} == {}


@pytest.mark.parametrize("sign", [signal.SIGTERM, signal.SIGINT])
@pytest.mark.parametrize("after", ["port open", 0.0, 0.05, 0.2, 0.6, "dashboard asked"])
def test_stops_cleanly_during_its_first_second(serve, tmp_path, after, sign):
    """Tries to hang the stop, or print an error, by stopping the app just after it starts."""
    endings = {}
    for on in ("1", "0"):
        folder = write(tmp_path / f"p{on}", {"main.py": APP})
        server = serve(folder, **({} if on == "1" else NO_OPENHOOD)).up()
        if after != "port open":
            first_answer(server.url + "/double/2")
        if after == "dashboard asked" and on == "1":
            with ThreadPoolExecutor(6) as pool:
                answers = list(pool.map(lambda a: ask(dashboard(folder), a), JSON_ADDRESSES))
            assert [a.text for a in answers if a.status_code != 200] == []
        elif isinstance(after, float):
            time.sleep(after)
        endings[on] = (server.stop(sign, limit=5), errors_printed(server))
    assert endings["1"] == endings["0"]


@pytest.mark.parametrize("after", [0.05, 0.15, 0.25, 0.35, 0.45])
def test_stopped_while_it_is_still_starting(serve, tmp_path, after):
    """Tries to leave a process behind by stopping it before it serves anything."""
    server = serve(write(tmp_path / "p", {"main.py": APP}))
    time.sleep(after)
    server.stop(limit=5)
    assert errors_printed(server) == []


@pytest.mark.parametrize("sign", [signal.SIGTERM, signal.SIGINT])
def test_stops_while_the_dashboard_is_in_use(serve, tmp_path, sign):
    """Tries to hang the stop with a route still running from the dashboard and a connection left open to it."""
    write(tmp_path / "lib", {"somelib.py": SOMELIB})
    folder = write(tmp_path / "p", {"main.py": KITCHEN})
    server = serve(folder, PYTHONPATH=tmp_path / "lib").up()
    first_answer(server.url + "/r/one")
    body = {"route": "", "method": "GET", "path": "/slow", "query": "", "headers": [], "body": ""}
    assert ask(dashboard(folder), "/api/run", method="POST", json=body).status_code == 200
    with socket.create_connection(("127.0.0.1", urlsplit(dashboard(folder)).port)):
        time.sleep(0.3)
        server.stop(sign, limit=5)
    assert errors_printed(server) == []


# --- 9. ways to serve ------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("args", [(), ("--lifespan", "off"), ("--reload",), ("--loop", "asyncio", "--http", "h11")], ids=" ".join)
def test_ways_to_start_uvicorn(serve, tmp_path, args):
    """Tries to find a way of starting uvicorn where the dashboard does not answer or records nothing."""
    folder = write(tmp_path / "p", {"main.py": APP})
    server = serve(folder, "main:app", *args)
    first_answer(server.url + "/double/2")
    for address in ALL_ADDRESSES:
        assert ask(dashboard(folder), address).status_code == 200
    assert server.functions("/double/3") == {"double", "helper"}
    server.stop()
    assert errors_printed(server) == []


def test_first_request_is_recorded_without_startup_event(serve, tmp_path):
    """Tries to lose the functions of the very request that starts openhood."""
    server = serve(write(tmp_path / "p", {"main.py": APP}), "main:app", "--lifespan", "off").up()
    assert server.get("/double/2").json() == {"value": 4}
    server.paths(1)
    first = server.saved()["runs"][-1]
    calls = ask(server.dashboards()[0], f"/api/saved?id={first['id']}").json()["calls"]
    assert [c["qualname"] for c in calls] == ["double", "helper"]


def test_many_first_requests_without_startup_event(serve, tmp_path):
    """Tries to start two dashboards, or none, with 40 requests arriving together before openhood has started."""
    server = serve(write(tmp_path / "p", {"main.py": APP}), "main:app", "--lifespan", "off").up()
    with ThreadPoolExecutor(40) as pool:
        assert list(pool.map(lambda n: server.get(f"/double/{n}").json()["value"], range(40))) == [2 * n for n in range(40)]
    time.sleep(0.5)
    assert len(server.dashboards()) == 1
    assert len(server.paths(40)) == 40


def test_reload_shows_the_new_code(serve, tmp_path):
    """Tries to see old routes, or an error, after --reload has restarted the app."""
    folder = write(tmp_path / "p", {"main.py": APP})
    server = serve(folder, "main:app", "--reload")
    first_answer(server.url + "/double/2")
    source = (folder / "main.py").read_text()
    time.sleep(1.1)
    (folder / "main.py").write_text(source.replace("/double/", "/renamed/"))
    address = server.dashboards(2)[-1]
    shown = wait_for(lambda: server._ask(address, "/api/app"), "the dashboard after the reload").json()
    assert [r["path"] for r in shown["routes"]] == ["/renamed/{n}"]
    wait_for(lambda: server.get("/renamed/4").status_code == 200, "the new route")


def test_two_workers(serve, tmp_path):
    """Tries to find a worker without a dashboard of its own, or a run that only one of them shows."""
    server = serve(write(tmp_path / "p", {"main.py": APP}), "main:app", "--workers", "2")
    addresses = server.dashboards(2)
    assert len(set(addresses)) == 2
    for address in addresses:
        assert {a: ask(address, a).status_code for a in ALL_ADDRESSES} == dict.fromkeys(ALL_ADDRESSES, 200)
        assert answered(run(address, "/double/3"))["status"] == 200
    for address in addresses:
        wait_for(lambda: len(server.saved(address)["runs"]) == 2, "both runs on each dashboard", limit=5)
    server.stop(limit=10)
    assert errors_printed(server) == []


def test_uvicorn_run_in_a_script(tmp_path, data):
    """Tries to break an app that starts its own server with uvicorn.run(app), where the file is __main__."""
    port = free_port()
    folder = write(tmp_path / "p", {"main.py": APP + f"\nif __name__ == '__main__':\n    import uvicorn\n    uvicorn.run(app, port={port})\n"})
    with open(tmp_path / "log", "w") as log:
        process = subprocess.Popen([sys.executable, "main.py"], cwd=folder, env=clean_env(data), stdout=log, stderr=log)
    try:
        assert first_answer(f"http://127.0.0.1:{port}/double/2").json() == {"value": 4}
        dash = dashboard(folder)
        assert [ask(dash, a).status_code for a in ALL_ADDRESSES] == [200] * len(ALL_ADDRESSES)
        starts = [e for e in run(dash, "/double/3") if e["t"] == "start"]
        assert [(e["file"], e["qualname"]) for e in starts] == [("main.py", "double"), ("main.py", "helper")]
        process.send_signal(signal.SIGTERM)
        process.wait(6)
        assert "Traceback" not in (tmp_path / "log").read_text()
    finally:
        process.kill()
        process.wait()


def test_a_question_that_fails_gets_the_reason(serve, tmp_path, data):
    """Tries to get a closed connection, or a traceback in the app's terminal, from a file of runs that was damaged while the app runs."""
    server = serve(write(tmp_path, {"main.py": APP})).up()
    assert server.get("/double/2").status_code == 200
    assert server.paths(1)
    [file] = data.rglob("runs.db")
    for part in [file, *file.parent.glob("runs.db-*")]:
        part.write_bytes(b"not a database" * 1000)
    answer = httpx.get(server.dashboards()[0] + "/api/runs", trust_env=False, timeout=8)
    assert answer.status_code == 500
    assert "database" in answer.json()["error"].lower()
    assert "Traceback" not in server.out + server.err
    assert server.get("/double/3").json() == {"value": 6}
