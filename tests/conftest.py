"""Helpers: write a small project in a temporary folder, run it as a real server, look at it from outside."""
import os
import re
import signal
import socket
import subprocess
import sys
import time

import httpx
import pytest

collect_ignore_glob = ["part_1/projects/*"]  # the projects have tests of their own
PRINTED = re.compile(r"^\[openhood\] (http://\S+)", re.M)

APP = """
from fastapi import FastAPI
from openhood import openhood

app = FastAPI()

def helper(n):
    return n * 2

@app.get("/double/{n}")
def double(n: int):
    return {"value": helper(n)}

openhood(app, port=PORT)
"""


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def is_open(port):
    with socket.socket() as s:
        s.settimeout(1)
        return s.connect_ex(("127.0.0.1", port)) == 0


def wait_for(condition, what, limit=15):
    """The first true answer of `condition`, or a failure that says what never came."""
    end = time.monotonic() + limit
    while time.monotonic() < end:
        answer = condition()
        if answer:
            return answer
        time.sleep(0.05)
    pytest.fail(f"after {limit} s, still waiting for: {what}")


def write(folder, files):
    """A project: {"relative/path.py": "source"}. PORT in a source becomes a free port."""
    for name, source in files.items():
        path = folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(source.replace("PORT", str(free_port())), encoding="utf-8")
    return folder


NO_OPENHOOD = {"PYTEST_VERSION": "0"}  # an app started with it runs without OpenHood, which does nothing under pytest


def clean_env(data, **more):
    """The environment of a normal terminal: nothing of pytest, nothing of OpenHood but its data folder."""
    env = {k: v for k, v in os.environ.items() if not k.startswith(("PYTEST_", "OPENHOOD"))}
    env.update(OPENHOOD_DATA=str(data), PYTHONDONTWRITEBYTECODE="1", PYTHONIOENCODING="utf-8")
    env.update({k: str(v) for k, v in more.items()})
    return env


class Server:
    """An app served by uvicorn in its own process, and its dashboard."""

    def __init__(self, folder, env, logs, args=("main:app",), limits=None):
        self.port = free_port()
        self.url = f"http://127.0.0.1:{self.port}"
        self._out, self._err = logs.with_suffix(".out"), logs.with_suffix(".err")
        with open(self._out, "w") as out, open(self._err, "w") as err:
            self.process = subprocess.Popen(
                [sys.executable, "-m", "uvicorn", "--port", str(self.port), *args],
                cwd=folder, env=env, stdout=out, stderr=err,
                start_new_session=True, preexec_fn=limits)

    out = property(lambda self: self._out.read_text(encoding="utf-8", errors="replace"))
    err = property(lambda self: self._err.read_text(encoding="utf-8", errors="replace"))

    def up(self):
        def listening():
            if self.process.poll() is not None:
                pytest.fail(f"the server ended with {self.process.returncode}:\n{self.err[-3000:]}")
            return is_open(self.port)
        wait_for(listening, "the app's port")
        return self

    def get(self, path, **options):
        return httpx.get(self.url + path, trust_env=False, timeout=10, **options)

    def dashboards(self, count=1):
        """The printed addresses, once there are `count` of them."""
        def printed():
            found = PRINTED.findall(self.out)
            return found if len(found) >= count else None
        return wait_for(printed, f"{count} line(s) '[openhood] http://...' on stdout; stderr:\n{self.err[-2000:]}")

    def ready(self):
        """Wait until the dashboard has read the code: from then on, functions are recorded."""
        for address in self.dashboards():
            wait_for(lambda: self._ask(address, "/api/live"), "GET /api/live to answer 200")
        return self

    def _ask(self, address, path):
        try:
            answer = httpx.get(address + path, trust_env=False, timeout=5)
        except httpx.TransportError:
            return None
        return answer if answer.status_code == 200 else None

    def saved(self, address=None):
        """What GET /api/runs says."""
        address = address or self.dashboards()[0]
        return wait_for(lambda: self._ask(address, "/api/runs"), "GET /api/runs to answer 200", limit=6).json()

    def paths(self, count, address=None):
        """The paths of the saved runs, once there are at least `count`."""
        def enough():
            runs = self.saved(address)["runs"]
            return [run["path"] for run in runs] if len(runs) >= count else None
        return wait_for(enough, f"{count} saved run(s)", limit=6)

    def functions(self, path):
        """The functions recorded for one request to `path`, made now."""
        self.ready()
        assert self.get(path).status_code == 200
        return self.functions_of(path)

    def functions_of(self, path):
        """The functions recorded for the last request to `path`, once a dashboard shows it."""
        def shown():
            for address in self.dashboards():
                for run in self.saved(address)["runs"]:
                    if run["path"] == path:
                        return address, run["id"]
        address, run = wait_for(shown, f"the run of {path}", limit=6)
        return {call["qualname"] for call in self._ask(address, f"/api/saved?id={run}").json()["calls"]}

    def saved_or_explained(self, path):
        """True when the run of `path` is saved, or when the dashboard says why it is not."""
        def told():
            answer = self.saved()
            return answer["failed"] or path in [run["path"] for run in answer["runs"]]
        return wait_for(told, f"the run of {path}, or a reason in `failed`", limit=6)

    def stop(self, sign=signal.SIGTERM, limit=6):
        """Ask the server to stop, as a terminal or Docker does. Returns its exit code."""
        self.process.send_signal(sign)
        return self.ended(limit)

    def ended(self, limit=6):
        try:
            return self.process.wait(limit)
        except subprocess.TimeoutExpired:
            pytest.fail(f"the process is still running after {limit} s:\n{self.err[-2000:]}")

    def kill(self):
        """End the process and its workers: they are alone in the session this object started."""
        try:
            os.killpg(self.process.pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            pass
        self.process.wait(5)


@pytest.fixture
def data(tmp_path):
    """The folder of OPENHOOD_DATA. It does not exist yet."""
    return tmp_path / "saved runs"


@pytest.fixture
def serve(tmp_path, data):
    """serve(folder, *uvicorn arguments, VARIABLE=value) starts a server; all are ended after the test."""
    started = []

    def start(folder, *args, limits=None, **env):
        logs = tmp_path / f"server{len(started)}"
        server = Server(folder, clean_env(data, **env), logs, args or ("main:app",), limits)
        started.append(server)
        return server

    yield start
    for server in started:
        server.kill()


@pytest.fixture
def python(data):
    """python(folder, *arguments, VARIABLE=value) runs Python there until it ends."""
    def run(folder, *args, **env):
        return subprocess.run([sys.executable, *args], cwd=folder, env=clean_env(data, **env),
                              capture_output=True, text=True, timeout=30)
    return run
