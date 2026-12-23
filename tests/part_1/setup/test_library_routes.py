"""Routes that come from a library: listed and saved like the user's, while the library's own code stays hidden.

The apps and their "libraries" are in library_apps.py.
"""
import asyncio
import collections
import contextlib
import json
import os
import urllib.parse

import httpx
import fastapi
import pytest
from websockets.sync.client import connect

from conftest import NO_OPENHOOD, Server, clean_env, wait_for
from library_apps import BUSY, BUSY_MAIN, MAIN, TWIN, TWIN_MAIN, broken_main, project

# request, route, function, file, answer (... = not checked), functions of the project that must be shown
KINDS = [
    ("GET /lib/outer/inner/4", "/lib/outer/inner/{n}", "nested", "kit.routes", 40, {"dependency", "callback"}),
    ("GET /venv", "/venv", "in_venv", "venv_library", "", set()),
    ("GET /plain", "/plain", "plain", "kit.routes", "plain", set()),
    ("GET /both", "/both", "plain", "kit.routes", "plain", set()),
    ("POST /both", "/both", "plain", "kit.routes", "plain", set()),
    ("GET /text", "/text", "text", "kit.routes", "text", set()),
    ("GET /page", "/page", "Page", "kit.routes", "got", set()),
    ("POST /page", "/page", "Page", "kit.routes", "posted", set()),
    ("GET /raw", "/raw", "__call__", "kit.routes", "raw", set()),
    ("GET /one/deep", "/one/deep", "deep", "kit.routes", "deep", set()),
    ("GET /two/deep", "/two/deep", "deep", "kit.routes", "deep", set()),
    ("GET /three/deep", "/three/deep", "deep", "kit.routes", "deep", set()),
    ("GET /star/m/3", "/star/m/{n:int}", "<lambda>", "kit.routes", 3, set()),
    ("GET /partial?a=1", "/partial", "keywords", "kit.routes", 3, set()),
    ("GET /own-partial?a=1", "/own-partial", "adds", "main.py", 3, {"adds"}),
    ("GET /tool", "/tool", "__call__", "kit.routes", 1, set()),
    ("GET /method?n=5", "/method", "method", "kit.routes", 5, set()),
    ("GET /class", "/class", "of_class", "kit.routes", "class", set()),
    ("GET /python", "/python", "python_implementation", "platform", ..., set()),
    ("GET /c", "/c", ..., "", ..., set()),
    ("GET /made", "/made", "made", "", "made", set()),
    ("GET /wrapped", "/wrapped", "wrapped", "main.py", 10, {"wrapped", "callback"}),
    ("GET /own/2", "/own/{n}", "own", "main.py", 20, {"own", "callback"}),
    ("POST /docs", "/docs", "own_docs", "main.py", "own", {"own_docs"}),
]
SOCKETS = [("/lib/outer/inner/ws", "socket", "4", "40", {"dependency", "callback"}),
           ("/star/echo", "Echo", "hello", "hello", set())]
every_kind = pytest.mark.parametrize("kind", KINDS, ids=[k[0] for k in KINDS])

# ---------------------------------------------------------------- reading the dashboard

def ask(server, path):
    answer = httpx.get(server.dashboards()[0] + path, trust_env=False, timeout=10)
    assert answer.status_code == 200, f"{path}: {answer.status_code} {answer.text[:300]}"
    return answer.json()

def listed(server):
    return [(r["method"], r["path"]) for r in ask(server, "/api/app")["routes"]]

def send(server, method, address, **options):
    return httpx.request(method, server.url + address, trust_env=False, timeout=10, **options)

def play(server, method, address, route):
    """The ▶ button of the API page: POST /api/run, then GET /api/run until it is done."""
    path, _, query = address.partition("?")
    sent = httpx.post(server.dashboards()[0] + "/api/run", trust_env=False, json={
        "route": f"route:{listed(server).index((method, route))}", "method": method, "path": path, "query": query,
        "headers": [], "body": ""})
    assert sent.status_code == 200, sent.text
    seen = f"/api/run?id={sent.json()['id']}&since=0"
    wait_for(lambda: ask(server, seen)["done"], f"the end of the run of {address}")

def runs_of(server, method, route):
    """All the saved runs of one route (at most 100), newest first."""
    ids = [r["id"] for r in ask(server, "/api/runs")["routes"] if (r["method"], r["path"]) == (method, route)]
    assert len(ids) <= 1, f"{method} {route} is several routes: {ids}"
    return ask(server, f"/api/runs?only=&route={ids[0]}")["runs"] if ids else []

def total(server):
    return ask(server, "/api/runs")["total"]

def new_run(server, do, address):
    """Do something that makes exactly one run, and return that run with its calls."""
    before = total(server)
    do()
    wait_for(lambda: total(server) > before, f"the run of {address} to be saved", limit=4)
    marker(server)  # a second copy would have been saved before this one
    assert total(server) == before + 2, f"{address} was saved {total(server) - before - 1} times"
    run = ask(server, "/api/runs")["runs"][1]
    return run | {"calls": ask(server, f"/api/saved?id={run['id']}")["calls"]}

def marker(server):
    """One request to a route of the user, once it is saved: what came before it is saved too, or never will be."""
    before = len(runs_of(server, "GET", "/own/{n}"))
    assert send(server, "GET", "/own/0").status_code == 200
    wait_for(lambda: len(runs_of(server, "GET", "/own/{n}")) > before, "the marker run to be saved")

@contextlib.contextmanager
def running(folder, main, *variants, **files):
    """One server for each set of environment variables, for all the tests of a module."""
    code, libs = project(folder, main, **files)
    servers = [Server(code, clean_env(folder / "data", PYTHONPATH=libs, **more), folder / f"server{i}")
               for i, more in enumerate(variants)]
    try:
        yield [server.up() for server in servers]
    finally:
        for server in servers:
            server.kill()

@pytest.fixture(scope="module")
def apps(tmp_path_factory):
    """The same project twice: with openhood, and without."""
    with running(tmp_path_factory.mktemp("kinds"), MAIN, {}, NO_OPENHOOD) as servers:
        servers[0].ready()
        yield servers

@pytest.fixture
def app(apps):
    return apps[0]

@pytest.fixture
def start(tmp_path, serve):
    """start(main, **files) writes and serves a small project, ready to be asked."""
    def run(main, **files):
        code, libs = project(tmp_path, main, **files)
        return serve(code, PYTHONPATH=libs).up().ready()
    return run

# ---------------------------------------------------------------- 1 and 3: what is listed

@every_kind
def test_each_kind_is_listed_once(app, kind):
    """Hide a library route, list it twice, or name the wrong function or module for it."""
    request, route, function, file, *_ = kind
    found = [r for r in ask(app, "/api/app")["routes"] if r["path"] == route and r["method"] in (request.split()[0], "ANY")]
    assert len(found) == 1
    assert found[0]["file"] == file
    assert function is ... or found[0]["function"] == function

def test_nothing_else_is_listed(app):
    """Make FastAPI's pages, those of a mounted app, or static files appear as routes."""
    routes = {(m, p) for m, p in listed(app) if m != "ANY"}
    known = {(k[0].split()[0], k[1]) for k in KINDS if k[1] != "/raw"} | {("WEBSOCKET", s[0]) for s in SOCKETS}
    assert routes == known
    assert {p for m, p in listed(app) if m == "ANY"} <= {"/raw"}

# ---------------------------------------------------------------- 4: what is saved

@pytest.mark.parametrize("way", ["client", "dashboard"])
@every_kind
def test_each_kind_is_saved_once(app, kind, way):
    """Lose a run, save it twice or on another route, miss a function of the user or show one of the library."""
    request, route, _, _, answer, functions = kind
    method, address = request.split()
    shown = method if (method, route) in listed(app) else "ANY"
    do = (lambda: send(app, method, address)) if way == "client" else (lambda: play(app, shown, address, route))
    run = new_run(app, do, request)
    assert (run["route"], run["path"], run["status"]) == (route, address.partition("?")[0], 200)
    assert answer is ... or run["output"] in (json.dumps(answer), answer)
    assert {(c["file"], c["qualname"]) for c in run["calls"]} == {("main.py", f) for f in functions}

@pytest.mark.parametrize("path, function, sent, received, functions", SOCKETS, ids=["router", "class"])
def test_library_websocket_is_saved_once(app, path, function, sent, received, functions):
    """Miss a WebSocket route of a library, in the list or in the runs."""
    assert [r["function"] for r in ask(app, "/api/app")["routes"] if r["path"] == path] == [function]

    def talk():
        with connect(app.url.replace("http", "ws") + path) as ws:
            ws.send(sent)
            assert ws.recv(timeout=5) == received
    run = new_run(app, talk, path)
    assert (run["method"], run["route"]) == ("WEBSOCKET", path)
    assert {c["qualname"] for c in run["calls"]} == functions

@pytest.mark.parametrize("path, status", [
    ("/docs", 200), ("/docs/oauth2-redirect", 200), ("/redoc", 200), ("/openapi.json", 200), ("/one/help", 200),
    ("/two/red", 200), ("/one/schema.json", 200),
    ("/three/help", 200), ("/three/schema.json", 200), ("/static/main.py", 200), ("/static/none", 404),
    ("/unknown", 404), ("/lib/outer", 404), ("/one/unknown", 404)])
def test_internal_pages_are_not_saved(app, path, status):
    """Get a run saved for an address that is not a route of the app."""
    before = total(app)
    assert send(app, "GET", path).status_code == status
    marker(app)
    assert total(app) == before + 1

@every_kind
def test_same_answer_without_openhood(apps, kind):
    """Change the answer of a route by following it."""
    answers = [send(server, *kind[0].split()) for server in apps]
    a, b = [(r.status_code, r.content, {k: v for k, v in r.headers.items() if k != "date"}) for r in answers]
    assert a == b

def test_library_code_cannot_be_read(app):
    """Read the source of a library through /api/code, with every name a file could have, or find it in a page."""
    root = "/".join(ask(app, "/api/runs")["file"].split("/")[:-3])
    outside, venv = f"{root}/libs/kit/routes.py", ".venv/lib/python3.12/site-packages/venv_library.py"
    files = ["kit.routes", "kit/routes.py", "../libs/kit/routes.py", outside, "venv_library", venv, f"{root}/project/{venv}"]
    assert os.path.exists(outside)
    for file in files:
        for name, line in (("internal", 9), ("make_router.nested", 16), ("in_venv", 5), ("", 1)):
            query = urllib.parse.urlencode({"file": file, "name": name, "line": line})
            answer = httpx.get(f"{app.dashboards()[0]}/api/code?{query}", trust_env=False)
            assert "LIBRARY SOURCE" not in answer.text and "def " not in answer.text, (file, name)
    own = ask(app, "/api/code?file=main.py&name=callback&line=" + str(1 + MAIN.split("\n").index("def callback(n): return n * 10")))
    assert "def callback" in own["code"]
    pages = ["/api/app", "/api/overview", "/api/known?route=0", "/api/runs"]
    assert not [p for p in pages if "LIBRARY SOURCE" in json.dumps(ask(app, p))]

# ---------------------------------------------------------------- 4: a library route next to its twin in the project

ANN = {"username": "ann", "password": "hunter2-hunter2"}
REQUESTS = {
    "ok": ("POST", "/login?q=2", {"json": ANN}),
    "refused": ("POST", "/login", {"json": ANN | {"username": "bob"}}),
    "crash": ("POST", "/login", {"json": ANN | {"username": "crash"}}),
    "invalid": ("POST", "/login?q=x", {"json": {"username": "ann"}}),
    "json secret": ("POST", "/json", {"json": ANN}),
    "form secret": ("POST", "/form", {"data": ANN}),
    "file": ("POST", "/file", {"files": {"up": ("a.txt", b"hello")}, "headers": {"content-type": "multipart/form-data; boundary=cut"}}),
    "header, query secrets": ("GET", "/me?api_key=k3y-k3y-k3y", {"headers": {"authorization": "Bearer hunter2-hunter2"}}),
    "stream": ("GET", "/stream", {}),
    "redirect": ("GET", "/go", {}),
    "no content": ("DELETE", "/nothing", {}),
}

@pytest.fixture(scope="module")
def twins(tmp_path_factory):
    files = {"project/mine.py": TWIN, "libs/twin.py": TWIN}
    with running(tmp_path_factory.mktemp("twins"), TWIN_MAIN, {}, **files) as servers:
        yield servers[0].ready()

@pytest.mark.parametrize("name", REQUESTS)
def test_library_run_equals_the_users(twins, name):
    """Save less, or show a secret, for a library route than for the same code in the project."""
    method, address, options = REQUESTS[name]
    saved = []
    for prefix in ("/own", "/lib"):
        before = total(twins)
        send(twins, method, prefix + address, **options)
        wait_for(lambda: total(twins) > before, f"the run of {prefix + address}", limit=4)
        run = ask(twins, "/api/runs")["runs"][0]
        whole = ask(twins, f"/api/saved?id={run['id']}")
        assert run["path"] == prefix + address.partition("?")[0] and (prefix == "/own" or whole["calls"] == [])
        fields = ("status", "stopped", "traced", "input", "output", "input_label", "output_label", "output_type", "output_size")
        saved.append({k: run[k] for k in fields} | {"timed": run["duration_us"] > 0,
                     "errors": [(e["exception"], e["code"], e["message"], e["escaped"]) for e in whole["errors"]]})
    if name == "refused":  # accepted: raised and answered inside the library, seen by its status and output only
        assert saved[1].pop("errors") == [] and len(saved[0].pop("errors")) == 1
    assert saved[0] == saved[1]

def test_library_route_is_described_like_the_users(twins):
    """Lose a parameter, a tag or any other field of a route because its function is in a library."""
    routes = {"/own": [], "/lib": []}
    for route in ask(twins, "/api/app")["routes"]:
        route["path"], prefix = route["path"][4:], route["path"][:4]
        assert route.pop("file") == {"/own": "mine.py", "/lib": "twin"}[prefix]
        routes[prefix].append(route)
    assert len(routes["/own"]) == 8 and routes["/own"] == routes["/lib"]

# ---------------------------------------------------------------- 2: documentation at other addresses

@pytest.mark.parametrize("arguments, internal, own", [
    ("docs_url='/a', redoc_url='/b', openapi_url='/c/d.json'", ["/a", "/b", "/c/d.json"], ["/docs", "/redoc", "/openapi.json"]),
    ("docs_url=None", ["/redoc", "/openapi.json"], ["/docs", "/docs/oauth2-redirect"]),
    ("openapi_url=None", [], ["/docs", "/redoc", "/openapi.json"]),
    ("docs_url='/a', swagger_ui_oauth2_redirect_url='/back'", ["/a", "/back"], ["/docs", "/docs/oauth2-redirect"]),
    ("docs_url=None, redoc_url=None, root_path='/api'", ["/openapi.json"], ["/docs", "/redoc"]),
])
def test_docs_the_user_writes(start, arguments, internal, own):
    """Take the user's documentation for FastAPI's, or the reverse, because of its address."""
    app = start(f"""
from fastapi import FastAPI
from fastapi.openapi.docs import get_swagger_ui_html
from openhood import openhood
app = FastAPI({arguments})
def page(): return get_swagger_ui_html(openapi_url="/x", title="mine")
for path in {own}:
    app.get(path, include_in_schema=False)(page)
@app.get("/own/{{n}}")
def own(n: int): return n
openhood(app, port=PORT)
""")
    assert sorted(listed(app)) == sorted([("GET", p) for p in own] + [("GET", "/own/{n}")])
    for path in internal + own:
        assert send(app, "GET", path).status_code == 200
    marker(app)
    assert sorted(r["path"] for r in ask(app, "/api/runs")["runs"]) == sorted(own + ["/own/0"])

# ---------------------------------------------------------------- 5 and 6: many at once, added while running, restarted

@pytest.fixture
def busy(start):
    return lambda: start(BUSY_MAIN, **{"libs/busy.py": BUSY})

def flood(server, addresses):
    async def all_of_them():
        async with httpx.AsyncClient(base_url=server.url, trust_env=False, timeout=30,
                                     limits=httpx.Limits(max_connections=40)) as client:
            return await asyncio.gather(*(client.get(a) for a in addresses))
    return [r.json() for r in asyncio.run(all_of_them())]

def check_runs(server, prefixes, count):
    """Every request on its route, once, with its own answer and its own functions."""
    for prefix in prefixes:
        runs = runs_of(server, "GET", prefix + "{n}")
        assert collections.Counter(r["path"] for r in runs) == collections.Counter(f"{prefix}{n}" for n in range(count))
        for run in runs[::7]:
            n = int(run["path"].rsplit("/")[-1])
            assert run["output"] == str(n + 1)
            calls = ask(server, f"/api/saved?id={run['id']}")["calls"]
            expected = {"callback"} | ({"slow"} if prefix[-2] in "ab" else set()) | (
                {"shared"} if prefix.startswith(("/late", "/own")) else set())
            assert sorted(c["qualname"] for c in calls) == sorted(expected), run["path"]
            assert next(c for c in calls if c["qualname"] == "callback")["input"] == [{"name": "n", "value": str(n)}]

def test_many_at_once_added_late_then_restarted(busy):
    """Mix up runs under load, on routes added while the app runs, then lose their route in a restart."""
    app, count = busy(), 50
    first, late = ["/lib/a/", "/lib/b/", "/lib/c/", "/own/"], ["/late/a/", "/late/b/", "/late/c/"]
    assert len(listed(app)) == 5
    for prefixes in (first, late):
        addresses = [f"{p}{n}" for n in range(count) for p in prefixes]
        assert flood(app, addresses) == [n + 1 for n in range(count) for _ in prefixes]
        if prefixes is first:
            assert send(app, "POST", "/plug").status_code == 200
    expected = 7 * count + 1
    wait_for(lambda: total(app) >= expected, f"{expected} runs")
    assert ask(app, "/api/overview")["lost"] == 0 and total(app) == expected
    assert {p for _, p in listed(app)} == {p + "{n}" for p in first + late} | {"/plug"}
    check_runs(app, first + late, count)

    before = ask(app, "/api/runs")["routes"]
    app.stop()
    again = busy()
    assert ask(again, "/api/runs")["routes"] == before
    assert send(again, "GET", "/lib/a/50").json() == 51
    wait_for(lambda: total(again) == expected + 1, "the run made after the restart")
    check_runs(again, ["/lib/a/"], count + 1)
    check_runs(again, ["/lib/b/", "/lib/c/", "/own/"], count)

# ---------------------------------------------------------------- 3: handlers that lie about themselves

@pytest.mark.parametrize("handler", [
    "class H:\n    __module__ = None\n    def __call__(self): return 1\nh = H()",
    "def h(): return 1\nh.__module__ = None",
    "def h(): return 1\nh.__module__ = 'gone.away'",
    "def h(): return 1\nh.__name__ = h.__qualname__ = '<b>x</b>'",
    "def h(): return 1\nh.__doc__ = 'x' * 100_000",
    "import functools\n@functools.cache\ndef h(): return 1",
    "import sys\ndef h(): return 1\ndel sys.modules['strange']",
    "import os\ndef h(): return 1\nos.remove(__file__)",
    "h = eval(compile('lambda: 1', '/no/such/file.py', 'eval'))",
    "class H:\n    def __getattr__(self, name): raise (RuntimeError if 'strict' in vars(self) else AttributeError)(name)\n"
    "    def __call__(self): return 1\nh = H()",
], ids=["no module, object", "no module", "module gone", "html name", "long doc", "cached", "unloaded", "file deleted",
        "no file", "raises when read"])
def test_strange_handlers(start, handler):
    """Break /api/app, a page or the saving with a handler whose own description is wrong."""
    app = start("""
import strange_loader
from fastapi import FastAPI
from openhood import openhood
app = FastAPI()
app.get("/strange")(strange_loader.h)
if hasattr(strange_loader.h, "__dict__"): strange_loader.h.__dict__["strict"] = True  # FastAPI has read it
@app.get("/own/{n}")
def own(n: int): return n
openhood(app, port=PORT)
""", **{"libs/strange.py": handler, "libs/strange_loader.py": "import strange\nh = strange.h"
        if "sys.modules" not in handler else "import sys, types\nm = types.ModuleType('strange')\nsys.modules['strange'] = m\n"
        f"exec({handler!r}, m.__dict__)\nh = m.h"})
    assert sorted(listed(app)) == [("GET", "/own/{n}"), ("GET", "/strange")]
    run = new_run(app, lambda: send(app, "GET", "/strange"), "/strange")
    assert (run["route"], run["output"], run["calls"]) == ("/strange", "1", [])
    ask(app, "/api/overview"), ask(app, f"/api/known?route={run['id']}")

# ---------------------------------------------------------------- 7: no OpenAPI document

@pytest.mark.parametrize("failure, reason", [
    ("raise RuntimeError('<img src=x onerror=alert(1)>')", "<img src=x onerror=alert(1)>"),
    ("raise ValueError('first line\\nsecond line\\n\\nlast line')", "first line"),
    ("raise ValueError('long ' * 20_000)", "long long long"),
    ("raise KeyError()", "KeyError"),
    ("raise Mute()", "Mute"),
    ("return {'x': object()}", ""),
    ("return None", ""),
    pytest.param(None, "JsonSchema", marks=pytest.mark.skipif(
        int(fastapi.__version__.split(".")[1]) < 155, reason="FastAPI makes the document all the same before 0.155")),
], ids=["html", "lines", "long", "no message", "message raises", "not json", "nothing", "real"])
def test_reason_when_openapi_fails(start, failure, reason):
    """Lose the reason, the routes or the runs when the OpenAPI document cannot be made."""
    app = start(broken_main(failure))
    answer = ask(app, "/api/app")
    assert isinstance(answer["problem"], str) and answer["problem"].strip() and reason in answer["problem"]
    assert {("GET", "/plain"), ("GET", "/own/{n}")} <= set(listed(app))
    run = new_run(app, lambda: play(app, "GET", "/plain", "/plain"), "/plain")
    assert (run["route"], run["output"]) == ("/plain", '"plain"')

def test_openapi_works_again(start):
    """Keep showing the reason after the document can be made again; show one when nothing failed."""
    app = start("""
from fastapi import FastAPI
from openhood import openhood
app = FastAPI()
make, state = app.openapi, {"broken": False}
def sometimes():
    if state["broken"]: raise RuntimeError("not now")
    app.openapi_schema = None
    return make()
app.openapi = sometimes
@app.post("/set/{value}")
def set(value: bool): state["broken"] = value
openhood(app, port=PORT)
""")
    seen = [ask(app, "/api/app")["problem"]]
    for value in ("true", "false"):
        send(app, "POST", f"/set/{value}")
        seen.append(ask(app, "/api/app")["problem"])
    assert seen[0] is None and "not now" in seen[1] and seen[2] is None
