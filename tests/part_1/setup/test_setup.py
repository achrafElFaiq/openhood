"""Tries to break how `openhood(app, *, port=8770, host="127.0.0.1", root=None)` is set up."""
import signal
import socket
import time
from contextlib import closing

import httpx
import pytest
from conftest import free_port, is_open, wait_for, write

HEAD = """
import os, sys
from pathlib import Path
from fastapi import FastAPI
from openhood import openhood
from lib.prices import price

app = FastAPI()
def helper(n):
    return n * 2
@app.get("/double/{n}")
def double(n: int):
    return {"value": helper(n), "price": price(n), "pid": os.getpid()}
@app.get("/boom")
def boom():
    raise RuntimeError("boom")
"""
LIB = {"lib/prices.py": "def price(n):\n    return n + 1\n", "requirements.txt": ""}

def project(folder, code, **files):
    """main.py is HEAD, then `code`. Other files: name="source" for name.py."""
    others = {f"{name}.py": source for name, source in files.items()}
    return write(folder / "proj", {"main.py": HEAD + code, **LIB, **others})

def port_of(address):
    return int(address.rsplit(":", 1)[1])

def hold(host, port=0):
    """Another program that listens on a port."""
    holder = socket.socket(socket.AF_INET6 if ":" in host else socket.AF_INET)
    holder.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
        holder.bind((host, port))
    except OSError:
        holder.close()
        pytest.skip(f"this machine has no {host}")
    holder.listen()
    return closing(holder)

# 1. Called: it is on ---------------------------------------------------------------------------
@pytest.mark.parametrize("value", ["0", "off", "1", ""])
def test_no_switch_in_the_environment(tmp_path, serve, value):
    """Tries to turn it off, or to change it, with OPENHOOD in the environment."""
    port = free_port()
    server = serve(project(tmp_path, f"openhood(app, port={port})"), OPENHOOD=value).up()
    assert server.functions("/double/1") == {"double", "helper", "price"}
    assert server.dashboards() == [f"http://127.0.0.1:{port}"]

def test_an_app_that_imports_pytest_is_on(tmp_path, serve):
    """Tries to make it believe that a normal app, which only imports pytest, runs under pytest."""
    server = serve(project(tmp_path, "import pytest, _pytest.config\nopenhood(app, port=PORT)")).up()
    assert "helper" in server.functions("/double/1")

# 2. Under pytest: nothing ----------------------------------------------------------------------
INNER = """
import os, socket
from unittest import mock
from fastapi.testclient import TestClient

def check(app):
    with TestClient(app) as client:
        assert client.get("/double/2").json()["value"] == 4
        assert app.user_middleware == []
        assert socket.socket().connect_ex(("127.0.0.1", DASH)) != 0
"""
IN_TEST_FILE = INNER + "from main import app\ndef test_app(): check(app)\n"
UNDER_PYTEST = {
    "imported by a test file": dict(test_app=IN_TEST_FILE),
    "imported by conftest.py": dict(conftest="from main import app\n", test_app=IN_TEST_FILE),
    "imported in a test that empties the environment": dict(test_app=INNER + """
def test_app():
    with mock.patch.dict(os.environ, {"OPENHOOD_DATA": os.environ["OPENHOOD_DATA"]}, clear=True):
        from main import app
        check(app)
"""),
}

@pytest.mark.parametrize("case", UNDER_PYTEST)
def test_nothing_under_pytest(tmp_path, python, data, case):
    """Tries to get a dashboard, a middleware, a line or a file during a test run, with OPENHOOD=1 as a bonus."""
    port = free_port()
    files = {name: source.replace("DASH", str(port)) for name, source in UNDER_PYTEST[case].items()}
    folder = project(tmp_path, f"openhood(app, port={port})", **files)
    result = python(folder, "-m", "pytest", "-s", OPENHOOD=1)
    assert result.returncode == 0, result.stdout[-1500:]
    assert "[openhood]" not in result.stdout + result.stderr
    assert not data.exists()

# 3. Called several times, several apps ---------------------------------------------------------
LATER_CALLS = {
    "same file, other options": ("openhood(app, port=OTHER, host='0.0.0.0', root='lib')", 1),
    "another file, through a helper": ("import setup_app\nsetup_app.setup(app)\nsetup_app.setup(app)", 2),
    "when the app starts": ("@app.on_event('startup')\ndef start(): openhood(app, port=OTHER)", 1),
    "with a port that is not one": ("openhood(app, port='nope')", 1),
    "with a root that does not exist": ("openhood(app, root='nope')", 1),
}

@pytest.mark.parametrize("case", LATER_CALLS)
def test_later_calls_are_ignored(tmp_path, serve, case):
    """Tries to get a second dashboard, other options or runs saved twice by calling it again on the same app."""
    port, other = free_port(), free_port()
    code, ignored = LATER_CALLS[case]
    helper = f"from openhood import openhood\ndef setup(app): openhood(app, port={other}, root='lib')\n"
    code = f"openhood(app, port={port})\n" + code.replace("OTHER", str(other))
    server = serve(project(tmp_path, code, setup_app=helper)).up()
    assert server.functions("/double/1") == {"double", "helper", "price"}  # the root of the first call
    for n in (2, 3):
        server.get(f"/double/{n}")
    server.paths(3)
    time.sleep(0.5)  # the time for a second copy to arrive
    assert sorted(server.paths(3)) == ["/double/1", "/double/2", "/double/3"]
    assert server.dashboards() == [f"http://127.0.0.1:{port}"] and not is_open(other)
    assert len([line for line in server.err.splitlines() if "[openhood]" in line and "ignored" in line]) == ignored

ADMIN = """
from fastapi import FastAPI
from openhood import openhood
admin = FastAPI()
@admin.get("/users")
def users(): return []
openhood(admin, port=PORT)
"""

SHARED = "import openhood as real\ndef openhood(app, **options): real.openhood(app, **options)\n"
TWO_APPS = {  # admin.py, and how main.py gets `admin`
    "two files": (ADMIN, "from admin import admin\n"),
    "one file": ("", ADMIN),
    "two files, one helper": (ADMIN.replace("from openhood", "from shared"),
                              "from admin import admin\nfrom shared import openhood\n"),
}

@pytest.mark.parametrize("case", TWO_APPS)
def test_two_apps_keep_their_own(tmp_path, serve, case):
    """Tries to mix the dashboards and the runs of two apps, one mounted in the other."""
    source, get_admin = TWO_APPS[case]
    code = get_admin + "openhood(app, port=PORT)\napp.mount('/admin', admin)"
    server = serve(project(tmp_path, code, admin=source, shared=SHARED)).up()
    assert server.get("/double/1").status_code == server.get("/admin/users").status_code == 200
    main, admin = server.dashboards(2)
    server.paths(2, main), server.paths(1, admin)
    time.sleep(0.5)  # the time for a second copy to arrive
    assert [run["path"] for run in server.saved(admin)["runs"]] == ["/admin/users"]
    # a request to the mounted app also goes through the main app: once there is right, twice is not
    assert sorted(run["path"] for run in server.saved(main)["runs"]) == ["/admin/users", "/double/1"]

# 4. root ---------------------------------------------------------------------------------------
@pytest.mark.parametrize("root", ["None", "'lib'", "Path('lib')", "str(Path('lib').resolve())"])
def test_root_is_a_folder(tmp_path, serve, root):
    """Tries to lose the root: text or Path, relative or absolute, and an app that changes folder afterwards."""
    server = serve(project(tmp_path, f"openhood(app, port=PORT, root={root})\nos.chdir('/')")).up()
    assert server.functions("/double/1") == ({"double", "helper", "price"} if root == "None" else {"price"})

@pytest.mark.parametrize("root", ["'nope'", "Path('nope')", "'main.py'", "'~'", "''", "5", "'x' * 5000"])
def test_root_is_not_a_folder(tmp_path, python, root):
    """Tries to get a wrong root accepted, or refused with another error than a ValueError naming it."""
    code = f"""
value = {root}
try:
    openhood(app, port=PORT, root=value)
except Exception as error:
    print(type(error).__name__, str(value) in str(error))
"""
    assert python(project(tmp_path, code), "main.py").stdout == "ValueError True\n"

# 5. The port is taken --------------------------------------------------------------------------
@pytest.mark.parametrize("holder, host", [
    ("127.0.0.1", "127.0.0.1"), ("127.0.0.1", "localhost"), ("::1", "localhost"), ("::1", "::1")])
def test_port_taken_on_this_machine(tmp_path, serve, holder, host):
    """Tries to get no dashboard, or an address that opens the other program."""
    with hold(holder) as other:
        port = other.getsockname()[1]
        server = serve(project(tmp_path, f"openhood(app, port={port}, host={host!r})")).up()
        assert server.get("/double/1").status_code == 200
        assert "not started" not in server.err
        address, = server.dashboards()
        assert port_of(address) != port
        assert server.paths(1) == ["/double/1"]

@pytest.mark.parametrize("holder, host", [("0.0.0.0", "0.0.0.0"), ("127.0.0.1", "0.0.0.0"), ("::", "::")])
def test_port_taken_on_the_network(tmp_path, serve, holder, host):
    """Tries to get a dashboard on another port, no reason, lost runs, or a port that is not taken again once free."""
    with hold(holder) as other:
        port = other.getsockname()[1]
        folder = project(tmp_path, f"openhood(app, port={port}, host={host!r})")
        first = serve(folder).up()
        assert first.get("/double/1").status_code == 200
        assert "[openhood]" not in first.out
        reason, = [line for line in first.err.splitlines() if "[openhood]" in line]
        assert "taken" in reason and str(port) in reason
        first.stop()
    second = serve(folder).up()
    assert port_of(second.dashboards()[0]) == port
    assert second.paths(1) == ["/double/1"]

def test_several_workers(tmp_path, serve):
    """Tries to get two dashboards, none, or one that misses the runs of the other workers."""
    server = serve(project(tmp_path, "openhood(app, port=PORT, host='0.0.0.0')"), "main:app", "--workers", "3").up()
    wait_for(lambda: server.err.count("is taken") == 2, "two workers that say the port is taken")
    pids = set()
    wait_for(lambda: pids.add(server.get("/double/1").json()["pid"]) or len(pids) > 1, "answers of two workers")
    address, = server.dashboards()
    wait_for(lambda: all(any(str(pid) in str(run["output"]) for run in server.saved(address)["runs"]) for pid in pids),
             "the runs of each worker on the dashboard")

def test_reload(tmp_path, serve):
    """Tries to lose the dashboard's port in a reload, while a browser keeps a connection to it."""
    folder = project(tmp_path, "openhood(app, port=PORT, host='0.0.0.0')")
    server = serve(folder, "main:app", "--reload").up()
    main = folder / "main.py"
    for count in (1, 2, 3):
        addresses = server.dashboards(count)
        with httpx.Client(trust_env=False) as browser:
            port = port_of(addresses[0])
            assert browser.get(f"http://127.0.0.1:{port}/api/runs").status_code == 200
            time.sleep(1)  # uvicorn misses a change made just after a start
            main.write_text(main.read_text() + f"\n# change {count}\n")
            assert server.dashboards(count + 1) == [addresses[0]] * (count + 1)

# 6. Whatever goes wrong ------------------------------------------------------------------------
BROKEN_PIPE = "r, w = os.pipe()\nos.close(r)\nos.dup2(w, {})\n"
WRONG = {  # what the app does before, and the call
    "nothing wrong": ("", "openhood(app, port=PORT)"),
    "port is text": ("", "openhood(app, port='nope')"),
    "port too high": ("", "openhood(app, port=70000)"),
    "host is a number": ("", "openhood(app, port=PORT, host=5)"),
    "host of another machine": ("", "openhood(app, port=PORT, host='203.0.113.1')"),
    "the port of the app itself": ("", "openhood(app, port=int(sys.argv[sys.argv.index('--port') + 1]))"),
    "nobody reads stdout": (BROKEN_PIPE.format(1), "openhood(app, port=PORT)"),
    "nobody reads stderr": (BROKEN_PIPE.format(2), "openhood(app, port=PORT)\nopenhood(app)"),
    "the folder of the runs is a file": ("", "openhood(app, port=PORT)"),
}

@pytest.mark.parametrize("case", WRONG)
def test_the_app_does_not_notice(tmp_path, serve, case):
    """Tries to make the app fail to start, answer something else or stop badly, next to the same app without openhood."""
    before, call = WRONG[case]
    env = {"OPENHOOD_DATA": __file__} if "is a file" in case else {}
    seen = []
    for name, code in (("without", before), ("with", before + call)):
        server = serve(project(tmp_path / name, code), **env).up()
        answers = [server.get(path) for path in ("/double/2", "/double/x", "/boom", "/nope", "/openapi.json")]
        if case == "nothing wrong" and name == "with":  # a browser in the middle of a request does not hold the stop
            socket.create_connection(("127.0.0.1", port_of(server.dashboards()[0]))).send(b"GET /")
        seen.append([(a.status_code, a.text.replace(str(server.process.pid), "PID")) for a in answers])
        seen[-1].append(server.stop(signal.SIGINT))
    assert seen[0] == seen[1]
