"""What happens when an app calls openhood(app): the call, on and off, the start, the saved runs, the end.

The expected results come from the description of the package, not from what it does.
"""
import os
import resource
import shutil
import signal
import socket
import sqlite3
import time
from concurrent.futures import ThreadPoolExecutor

import httpx
import pytest
from conftest import APP, PRINTED, free_port, is_open, wait_for, write
from fastapi import FastAPI

from openhood import openhood

WITHOUT = APP.replace("openhood(app, port=PORT)", "")
MARKED = {"pyproject.toml": "", "main.py": APP}


def runs_files(data):
    return list(data.rglob("runs.db"))


# ---------------------------------------------------------------- the call

def test_the_call_alone_opens_nothing(tmp_path, python):
    """Migrations, scripts and tools import the app without serving it: no port, no line, and they end."""
    port = free_port()
    write(tmp_path, {"main.py": APP.replace("PORT", str(port)), "script.py": f"""
import socket, time, main
time.sleep(0.5)
with socket.socket() as s:
    print("open" if s.connect_ex(("127.0.0.1", {port})) == 0 else "closed")
"""})
    done = python(tmp_path, "script.py")
    assert (done.returncode, done.stdout) == (0, "closed\n"), done.stderr


@pytest.mark.parametrize("switch", ["1", "0"])
@pytest.mark.parametrize("wrong", [
    lambda app: openhood(app, 8771),
    lambda app: openhood(app, enabled=False),
    lambda app: openhood(app, save=False),
], ids=["positional port", "enabled", "save"])
def test_removed_and_positional_options_are_refused(monkeypatch, data, switch, wrong):
    """Also when it is off: otherwise the mistake is only found on the machine where it is on."""
    monkeypatch.setenv("OPENHOOD", switch)
    monkeypatch.setenv("OPENHOOD_DATA", str(data))
    app = FastAPI()
    with pytest.raises(TypeError):
        wrong(app)
    assert app.user_middleware == []


# ---------------------------------------------------------------- on and off

@pytest.mark.parametrize("value", ["0", "False", "OFF", "no"])
def test_off_leaves_no_trace(tmp_path, data, serve, value):
    """Off means nothing at all: no middleware, no monitoring of Python, no port, no line, no file."""
    port = free_port()
    write(tmp_path, {"main.py": APP.replace("PORT", str(port)) + """
@app.get("/trace")
def trace():
    import sys
    return [len(app.user_middleware), [n for n in range(6) if sys.monitoring.get_tool(n)]]
"""})
    server = serve(tmp_path, OPENHOOD=value).up()
    assert server.get("/trace").json() == [0, []]
    assert server.get("/double/4").json() == {"value": 8}
    assert not is_open(port)
    assert server.stop() == -signal.SIGTERM
    assert "openhood" not in server.out + server.err
    assert not data.exists()


@pytest.mark.parametrize("variables, middlewares", [({}, 0), ({"OPENHOOD": "Yes"}, 1)], ids=["default", "OPENHOOD=Yes"])
@pytest.mark.parametrize("how", [
    ["-m", "pytest"],
    ["-c", "import sys, pytest; sys.exit(pytest.main(sys.argv[1:]))"],
], ids=["command", "from an editor"])
def test_under_pytest_it_is_off_unless_asked(tmp_path, data, python, how, variables, middlewares):
    """Test files import the app before the first test runs, when pytest has not named a current test yet."""
    write(tmp_path, {"main.py": APP, "test_app.py": f"""
from fastapi.testclient import TestClient
from main import app

def test_app():
    assert len(app.user_middleware) == {middlewares}
    for _ in range(2):  # each test of a suite starts and stops the app again
        with TestClient(app) as client:
            assert client.get("/double/4").json() == {{"value": 8}}
"""})
    done = python(tmp_path, *how, "-q", "-s", "-p", "no:cacheprovider", "test_app.py", **variables)
    assert done.returncode == 0, done.stdout + done.stderr
    assert bool(PRINTED.search(done.stdout)) == bool(middlewares)
    assert bool(runs_files(data)) == bool(middlewares)


def test_an_app_that_imports_pytest_is_still_on(tmp_path, serve):
    """Some libraries import pytest in normal use. Its presence in memory is not a test run."""
    write(tmp_path, MARKED | {"main.py": "import pytest, _pytest.config\n" + APP})
    assert serve(tmp_path).up().functions("/double/4") == {"double", "helper"}


@pytest.mark.parametrize("switch", ["0", "1"])
def test_variables_set_by_the_code_before_the_call_count(tmp_path, data, serve, switch):
    """load_dotenv() usually runs after the imports. Read at import, the variables would be missed."""
    chosen = tmp_path / "chosen"
    write(tmp_path, {"main.py": APP.replace("app = FastAPI()", f"""
import os
os.environ.update(OPENHOOD="{switch}", OPENHOOD_DATA={str(chosen)!r})
app = FastAPI()
""")})
    server = serve(tmp_path, OPENHOOD="1" if switch == "0" else "0").up()
    server.get("/double/4")
    if switch == "1":
        server.paths(1)
    server.stop()
    assert bool(PRINTED.search(server.out)) == (switch == "1")
    assert len(runs_files(chosen)) == int(switch)
    assert not data.exists()


# ---------------------------------------------------------------- the start

def test_a_taken_port_is_replaced(tmp_path, serve):
    """The usual case: another project is already running. Its port must be left alone."""
    with socket.create_server(("127.0.0.1", 0)) as other:
        taken = other.getsockname()[1]
        write(tmp_path, {"main.py": APP.replace("PORT", str(taken))})
        server = serve(tmp_path).up()
        assert server.get("/double/4").json() == {"value": 8}
        address = server.dashboards()[0]
        assert not address.endswith(f":{taken}")
        assert server.paths(1) == ["/double/4"]


@pytest.mark.parametrize("options", ['host="192.0.2.1", port=PORT', "port=70000", "port=str(PORT)"])
def test_a_dashboard_that_cannot_open_does_not_stop_the_app(tmp_path, serve, options):
    """An address of another machine, an impossible port, or a port read from os.environ as text: the app must not pay for its tool."""
    write(tmp_path, {"main.py": APP.replace("port=PORT", options)})
    server = serve(tmp_path).up()
    assert server.get("/double/4").json() == {"value": 8}
    assert server.stop() == -signal.SIGTERM


def test_without_startup_events_it_still_works(tmp_path, serve):
    """`uvicorn --lifespan off`: the server never tells the app that it starts."""
    write(tmp_path, MARKED)
    server = serve(tmp_path, "main:app", "--lifespan", "off").up()
    assert server.get("/double/3").json() == {"value": 6}
    assert server.functions("/double/4") == {"double", "helper"}


def test_requests_of_the_first_instant_are_saved(tmp_path, serve):
    """A front end that waits for the API sends its requests before the dashboard is ready."""
    write(tmp_path, MARKED)
    server = serve(tmp_path).up()
    with ThreadPoolExecutor(10) as pool:
        answers = list(pool.map(lambda n: server.get(f"/double/{n}").json()["value"], range(30)))
    assert answers == [n * 2 for n in range(30)]
    assert sorted(server.paths(30)) == sorted(f"/double/{n}" for n in range(30))


def test_every_worker_has_a_dashboard_and_all_save_together(tmp_path, data, serve):
    """The workers start at the same moment: they race for the port and for the creation of the file."""
    write(tmp_path, MARKED)
    server = serve(tmp_path, "main:app", "--workers", "3").up()
    addresses = server.dashboards(3)
    assert len(set(addresses)) == 3
    with ThreadPoolExecutor(10) as pool:
        assert {a.status_code for a in pool.map(lambda n: server.get(f"/double/{n}"), range(60))} == {200}
    for address in addresses:
        wait_for(lambda: server.saved(address)["total"] == 60, f"60 runs on {address}", limit=8)
    assert len(runs_files(data)) == 1


def test_two_apps_in_one_process_both_work(tmp_path, serve):
    """A public and an admin app served together share Python's monitoring, but not their runs' functions."""
    write(tmp_path, {
        "pyproject.toml": "",
        "one.py": APP.replace("helper", "help_one"),
        "two.py": APP.replace("helper", "help_two"),
        "main.py": """
import threading, uvicorn
from one import app
from two import app as second

threading.Thread(target=uvicorn.run, args=(second,), kwargs={"port": PORT}, daemon=True).start()

@app.get("/second")
def where():
    return PORT
""".replace("PORT", str(free_port()))})
    server = serve(tmp_path).up()
    second = server.get("/second").json()
    wait_for(lambda: is_open(second), "the second app")
    server.dashboards(2)
    server.ready()
    assert server.get("/double/4").json() == {"value": 8}
    assert httpx.get(f"http://127.0.0.1:{second}/double/5", trust_env=False).json() == {"value": 10}

    seen = {}
    for address in server.dashboards(2):
        for path in ("/double/4", "/double/5"):
            for run in server.saved(address)["runs"]:
                if run["path"] == path:
                    calls = httpx.get(f"{address}/api/saved?id={run['id']}", trust_env=False).json()["calls"]
                    seen[path] = {call["qualname"] for call in calls}
    assert seen == {"/double/4": {"double", "help_one"}, "/double/5": {"double", "help_two"}}


# ---------------------------------------------------------------- the same answers

MANY_ANSWERS = """
from fastapi import BackgroundTasks, FastAPI, HTTPException, Request, Response, WebSocket
from fastapi.responses import StreamingResponse
from openhood import openhood

def create_app():
    app = FastAPI()
    openhood(app, port=PORT)

    @app.middleware("http")
    async def stamp(request, call_next):
        answer = await call_next(request)
        answer.headers["x-stamp"] = "1"
        return answer

    @app.exception_handler(KeyError)
    async def key_error(request, error):
        return Response("no key", 418)

    @app.get("/item/{n}")
    def item(n: int):
        return {"n": n}

    @app.get("/crash")
    def crash():
        raise RuntimeError("crash")

    @app.get("/key")
    def key():
        return {}["missing"]

    @app.get("/refused")
    def refused():
        raise HTTPException(401, "who?", headers={"WWW-Authenticate": "Basic"})

    @app.get("/cookies")
    def cookies(response: Response):
        response.set_cookie("a", "1")
        response.set_cookie("b", "2")
        return None

    @app.get("/stream")
    async def stream():
        async def parts():
            for n in range(5):
                yield b"%d," % n
        return StreamingResponse(parts())

    @app.get("/broken")
    async def broken():
        async def parts():
            yield b"start"
            raise RuntimeError("in the middle")
        return StreamingResponse(parts(), headers={"content-length": "100"})

    @app.post("/echo")
    async def echo(request: Request, tasks: BackgroundTasks):
        tasks.add_task(lambda: None)
        return Response(await request.body(), media_type="image/png")

    @app.websocket("/ws")
    async def ws(socket: WebSocket):
        await socket.accept(subprotocol="chat")
        await socket.send_text((await socket.receive_text()).upper())
        await socket.close(4001, "bye")

    return app
"""


def everything_it_says(server):
    """Status, headers and body of many requests, and a WebSocket conversation."""
    from websockets.exceptions import ConnectionClosed
    from websockets.sync.client import connect

    asked = [("GET", "/item/1"), ("HEAD", "/item/1"), ("GET", "/item/x"), ("GET", "/item/1/"), ("GET", "/nothing"),
             ("DELETE", "/item/1"), ("GET", "/crash"), ("GET", "/key"), ("GET", "/refused"), ("GET", "/cookies"),
             ("GET", "/stream"), ("GET", "/openapi.json"), ("GET", "/api/live"), ("POST", "/echo")]
    said = {}
    for method, path in asked:
        body = bytes(range(256)) * 8000 if path == "/echo" else None
        answer = httpx.request(method, server.url + path, content=body, trust_env=False, timeout=10)
        headers = [(k, v.replace(server.url, "")) for k, v in answer.headers.multi_items() if k != "date"]
        said[method, path] = (answer.status_code, headers, answer.content)
    try:
        server.get("/broken")
        said["broken"] = "complete"
    except httpx.TransportError:
        said["broken"] = "cut"
    with connect(server.url.replace("http", "ws") + "/ws", subprotocols=["chat"], proxy=None) as ws:
        ws.send("hello")
        said["ws"] = [ws.subprotocol, ws.recv(5)]
        with pytest.raises(ConnectionClosed) as closed:
            ws.recv(5)
        said["ws"] += [closed.value.rcvd.code, closed.value.rcvd.reason]
    return said


def test_every_kind_of_answer_is_the_same(tmp_path, serve):
    """Errors, cookies, streams, big bodies and WebSockets, in an app made by a factory."""
    with_it = write(tmp_path / "with", {"main.py": MANY_ANSWERS})
    without = write(tmp_path / "without", {"main.py": MANY_ANSWERS.replace("openhood(app, port=PORT)", "")})
    factory = ("main:create_app", "--factory")
    expected = everything_it_says(serve(without, *factory).up())
    server = serve(with_it, *factory).up().ready()
    assert everything_it_says(server) == expected
    assert "/item/1" in server.paths(1)


def test_the_app_works_when_a_profiler_uses_pythons_monitoring(tmp_path, serve):
    """Python has six places for monitoring tools (coverage, debuggers...). OpenHood may find none free."""
    write(tmp_path, {"main.py": "import sys\nfor n in range(6): sys.monitoring.use_tool_id(n, f'tool{n}')\n" + APP})
    server = serve(tmp_path).up()
    server.dashboards()
    assert server.get("/double/4").json() == {"value": 8}
    assert server.stop() == -signal.SIGTERM


# ---------------------------------------------------------------- where the runs go

def test_projects_with_the_same_name_do_not_share_their_runs(tmp_path, data, serve):
    """Many projects are called `api` or `backend`. Here, with spaces and accents. Nothing is written in them."""
    for customer in ("Été 1", "Été 2"):
        project = write(tmp_path / customer / "mon café", MARKED)
        server = serve(project).up()
        server.get("/double/4")
        assert server.paths(1) == ["/double/4"]
        server.stop()
        assert sorted(p.name for p in project.rglob("*")) == ["main.py", "pyproject.toml"]
    files = runs_files(data)
    assert len(files) == 2
    assert all(f.parent.parent == data and f.parent.name.startswith("mon café-") for f in files)


def test_a_project_opened_through_a_link_is_the_same_project(tmp_path, data, serve):
    """One file per project: `~/work` as a symbolic link must not split the history in two, nor hide functions."""
    real = write(tmp_path / "real", MARKED)
    link = tmp_path / "link"
    link.symlink_to(real, target_is_directory=True)
    for folder, path in ((real, "/double/1"), (link, "/double/2")):
        server = serve(folder, "main:app", "--app-dir", str(folder)).up()  # keeps the link in the paths
        assert server.functions(path) == {"double", "helper"}
        server.stop()
    assert len(runs_files(data)) == 1


def test_a_relative_data_folder_works(tmp_path, serve):
    """`OPENHOOD_DATA=.runs` in a .env file. The dashboard must be able to read what the app has written."""
    write(tmp_path, MARKED)
    server = serve(tmp_path, OPENHOOD_DATA="runs here").up()
    server.get("/double/4")
    wait_for(lambda: runs_files(tmp_path / "runs here"), "the file runs.db")
    assert server.paths(1) == ["/double/4"]


def test_a_data_folder_that_cannot_be_written_is_explained(tmp_path, serve):
    """The path goes through a file, so no folder can be made there, even by root in a container."""
    write(tmp_path, MARKED | {"a file": ""})
    server = serve(tmp_path, OPENHOOD_DATA=tmp_path / "a file" / "runs").up()
    assert server.get("/double/4").json() == {"value": 8}
    assert wait_for(lambda: server.saved()["failed"], "a reason in `failed`", limit=8)
    assert "[openhood] runs are not saved: " in server.err


@pytest.mark.parametrize("damage", [
    lambda file: file.write_bytes(b"not a database " * 1000),
    lambda file: file.write_bytes(file.read_bytes()[:5000]),
    lambda file: file.write_bytes(file.read_bytes()[:4096] + b"\xff" * (file.stat().st_size - 4096)),
    lambda file: (file.unlink(), file.mkdir()),
], ids=["other content", "cut short", "good start only", "a folder"])
def test_a_damaged_database_does_not_reach_the_app(tmp_path, data, serve, damage):
    """After a crash or a full disk. New runs are saved, or the dashboard says why not: never silence."""
    write(tmp_path, MARKED)
    server = serve(tmp_path).up()
    server.get("/double/1")
    server.paths(1)
    server.stop()
    damage(runs_files(data)[0])

    server = serve(tmp_path).up()
    assert server.get("/double/2").json() == {"value": 4}
    assert server.saved_or_explained("/double/2")
    assert server.stop() == -signal.SIGTERM


def test_a_data_folder_deleted_while_running_is_noticed(tmp_path, data, serve):
    """`rm -rf` to start afresh. SQLite can go on writing to a file that is gone: runs shown, but lost."""
    write(tmp_path, MARKED)
    server = serve(tmp_path).up()
    server.get("/double/1")
    server.paths(1)
    shutil.rmtree(data)

    assert server.get("/double/2").json() == {"value": 4}
    server.saved_or_explained("/double/2")
    explained = server.saved()["failed"]
    server.stop()
    if not explained:
        again = serve(tmp_path).up()
        assert "/double/2" in [run["path"] for run in again.saved()["runs"]], "shown as saved, but it was not"


def test_a_database_locked_by_another_program_only_delays_the_runs(tmp_path, data, serve):
    """The documentation says any SQLite client may be used. Requests must not wait for it."""
    write(tmp_path, MARKED)
    server = serve(tmp_path).up()
    server.get("/double/1")
    server.paths(1)
    client = sqlite3.connect(runs_files(data)[0], isolation_level=None)
    client.execute("BEGIN IMMEDIATE")
    try:
        before = time.monotonic()
        assert server.get("/double/2").json() == {"value": 4}
        assert time.monotonic() - before < 1
        time.sleep(1)  # the lock is held for a moment, as by a person in an SQLite client
    finally:
        client.execute("ROLLBACK")
        client.close()
    assert "/double/2" in server.paths(2)


def test_a_full_disk_is_explained(tmp_path, serve):
    """The disk fills up while the app runs. Simulated by a limit on the size of the files of the process."""
    write(tmp_path, MARKED)
    server = serve(tmp_path, limits=lambda: resource.setrlimit(resource.RLIMIT_FSIZE, (150_000, 150_000))).up()
    server.dashboards()
    with ThreadPoolExecutor(10) as pool:
        answers = list(pool.map(lambda n: server.get(f"/double/{n}").json()["value"], range(400)))
    assert answers == [n * 2 for n in range(400)]
    assert server.get("/double/999").json() == {"value": 1998}
    assert server.saved_or_explained("/double/999")


# ---------------------------------------------------------------- the project's folder

SPLIT = {
    ".git/HEAD": "",
    "other/elsewhere.py": "def outside():\n    pass\n",
    "service/pyproject.toml": "",
    "service/app/__init__.py": "",
    "service/app/setup/__init__.py": "",
    "service/app/setup/tools.py": "from openhood import openhood\ndef install(app):\n    openhood(app, port=PORT)\n",
    "service/shared.py": "def in_project():\n    pass\n",
    "service/.venv/pyvenv.cfg": "",
    "service/.venv/lib/python3.12/site-packages/library.py": "def in_library():\n    pass\n",
    "service/app/main.py": """
from fastapi import FastAPI
from app.setup.tools import install

def create_app():
    app = FastAPI()
    install(app)

    @app.get("/work")
    def work():
        import elsewhere, library, shared
        shared.in_project(), library.in_library(), elsewhere.outside()
    return app
""",
}


def test_the_default_root_is_the_closest_marked_folder(tmp_path, serve):
    """openhood() is called two folders down, in a function: all the service is shown, not its libraries
    nor its neighbour in the same repository."""
    write(tmp_path / "repo", SPLIT)
    service = tmp_path / "repo/service"
    libraries = f"{service}/.venv/lib/python3.12/site-packages{os.pathsep}{tmp_path}/repo/other"
    server = serve(service, "app.main:create_app", "--factory", PYTHONPATH=libraries).up()
    names = {name.split(".")[-1] for name in server.functions("/work")}
    assert names == {"work", "in_project"}


@pytest.mark.parametrize("root", ['"inside"', '"./inside/"', 'pathlib.Path("inside")', '"link"'])
def test_root_limits_what_is_recorded(tmp_path, serve, root):
    """Relative, as text or Path, with a final slash, or through a symbolic link: the same folder."""
    source = APP.replace("return n * 2", "outside()\n    return n * 2").replace("PORT", f"PORT, root={root}")
    write(tmp_path, {"pyproject.toml": "", "shared.py": "def outside():\n    pass\n",
                     "inside/main.py": "import pathlib\nfrom shared import outside\n" + source})
    (tmp_path / "link").symlink_to(tmp_path / "inside", target_is_directory=True)
    assert serve(tmp_path, "inside.main:app").up().functions("/double/4") == {"double", "helper"}


# ---------------------------------------------------------------- the end

@pytest.mark.parametrize("sign", [signal.SIGTERM, signal.SIGINT])
def test_stopping_saves_the_waiting_runs(tmp_path, serve, sign):
    """Docker and Ctrl+C stop the server just after a burst, with a browser still connected to the dashboard."""
    write(tmp_path, MARKED)
    without = write(tmp_path / "without", {"main.py": WITHOUT})
    expected = serve(without).up().stop(sign)

    server = serve(tmp_path).up().ready()
    host, port = server.dashboards()[0].removeprefix("http://").split(":")
    with socket.create_connection((host, int(port))) as browser:
        browser.sendall(b"GET /api/live HTTP/1.1\r\nHost: x\r\n\r\n")
        with ThreadPoolExecutor(10) as pool:
            list(pool.map(lambda n: server.get(f"/double/{n}"), range(100)))
        assert server.stop(sign) == expected
    assert serve(tmp_path).up().saved()["total"] == 100


def test_a_killed_server_keeps_what_was_saved(tmp_path, serve):
    """The system kills the process in the middle of the writes. The next start must find a sound file."""
    write(tmp_path, MARKED)
    server = serve(tmp_path).up()
    server.get("/double/1")
    server.paths(1)
    with ThreadPoolExecutor(10) as pool:
        list(pool.map(lambda n: server.get(f"/double/{n}"), range(2, 60)))
    server.kill()

    again = serve(tmp_path).up()
    again.get("/double/99")
    assert {"/double/1", "/double/99"} <= set(again.paths(2))
    assert again.saved()["failed"] is None


@pytest.mark.parametrize("case", ["startup error", "port taken"])
def test_a_start_that_fails_ends_with_the_same_code(tmp_path, serve, case):
    """Docker restarts on the exit code. A dashboard left running would keep a dead app alive."""
    codes = []
    with socket.create_server(("127.0.0.1", 0)) as other:
        for name, source in (("with", APP), ("without", WITHOUT)):
            arguments = []
            if case == "port taken":
                arguments = ["--port", str(other.getsockname()[1])]
            else:
                source = source.replace("app = FastAPI()", """
async def lifespan(app):
    raise RuntimeError("no database")
    yield

app = FastAPI(lifespan=__import__("contextlib").asynccontextmanager(lifespan))""")
            folder = write(tmp_path / name, {"main.py": source})
            codes.append(serve(folder, "main:app", *arguments).ended())
    assert codes[0] == codes[1] != 0
