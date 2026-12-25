"""Starts one app of projects/ in its own process, stops it, kills it, and starts it again on the same saved requests."""
import os
import re
import signal
import subprocess
import sys
import threading
import time
import traceback
from pathlib import Path

from client import accepts_connections
from dashboard import Dashboard
from ports import free_port

PROJECTS = Path(__file__).parent / "projects"
LIMIT = 300  # seconds: a guard against a hang. Reaching it means that it never happens
ADDRESS = re.compile(r"\[openhood\] http://127\.0\.0\.1:(\d+)")


STARTING, INTERRUPTED = threading.Lock(), threading.Event()  # once the run is interrupted, no server starts any more


class CouldNotRun(Exception):
    """The test itself has a problem: nothing is known about OpenHood."""


def wait_for(condition):
    """The first true value of the condition. The test fails when it never comes."""
    if value := happens(condition):
        return value
    caller = traceback.extract_stack(limit=2)[0]
    raise AssertionError(f"expected this to happen, got nothing in {LIMIT} s: {caller.line} ({caller.name})")


def happens(condition, limit=LIMIT):
    """The same, for a test that says itself what is wrong: the last value of the condition when the time is over."""
    end = time.monotonic() + limit
    while not (value := condition()) and time.monotonic() < end:
        time.sleep(0.02)
    return value


class Server:
    loop = "asyncio"  # or uvloop: run.py --loop

    def __init__(self, folder, project, data=None, app="app:app", workers=1, env=None, options=(), script=None, expected_dashboards=None, piped=False):
        self.folder, self.project, self.app = Path(folder), PROJECTS / project, app
        self.data = Path(data or self.folder / "data")
        self.workers, self.env, self.options, self.script = workers, env or {}, options, script
        usual = 0 if "WITHOUT_OPENHOOD" in self.env else workers
        self.expected_dashboards = usual if expected_dashboards is None else expected_dashboards
        self.process = self.log = None
        self.piped = piped  # the app writes in a pipe and not in a file: a full disk does not make it silent
        self.pids = set()
        self.starts = 0

    def start(self, wait=True, **env):
        self.port = free_port()
        self.starts += 1
        self.log = self.folder / f"log_{id(self)}_{self.starts}.txt"
        with open(self.log, "w") as log, STARTING:
            if INTERRUPTED.is_set():
                raise CouldNotRun("the run was interrupted")
            self.process = subprocess.Popen(self._command(), cwd=self.project, env=self._environment(env),
                                            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE if self.piped else log,
                                            stderr=subprocess.STDOUT, start_new_session=True)
        if self.piped:
            self.copying = threading.Thread(target=copy_lines, args=(self.process.stdout, self.log), daemon=True)
            self.copying.start()
        self.pids.add(self.process.pid)
        if wait:
            self.wait_until_ready()
        return self

    def _command(self):
        if self.script:
            return [sys.executable, self.script]
        workers = ["--workers", str(self.workers)] if self.workers > 1 else []
        return [sys.executable, "-m", "uvicorn", self.app, "--port", str(self.port), "--log-level", "warning", "--loop", self.loop,
                "--timeout-keep-alive", "600", *workers, *self.options]

    def _environment(self, more):
        clean = {k: v for k, v in os.environ.items() if not k.startswith(("PYTEST_", "OPENHOOD"))}
        return clean | {"OPENHOOD_DATA": str(self.data), "DASHBOARD_PORT": str(free_port()), "APP_PORT": str(self.port),
                        "PYTHONPATH": str(PROJECTS), "PYTHONUNBUFFERED": "1", "PYTHONDONTWRITEBYTECODE": "1"} | self.env | more

    def wait_until_ready(self):
        def ready():
            return accepts_connections(self.port) and len(self.addresses()) >= self.expected_dashboards
        happens(lambda: self.process.poll() is not None or ready())
        if self.process.poll() is not None or not ready():
            raise AssertionError(f"expected the app and its dashboard to start, got exit code {self.process.poll()}: ...{self.output()[-600:]}")

    def output(self):
        return self.log.read_text(errors="replace")

    def addresses(self):
        return list(dict.fromkeys(int(port) for port in ADDRESS.findall(self.output())))

    @property
    def dashboards(self):
        """One for each worker that is alive."""
        return [Dashboard(port) for port in self.addresses() if accepts_connections(port)]

    @property
    def dashboard(self):
        return self.dashboards[-1]

    def stop(self, number=signal.SIGTERM):
        """Ask for the stop, and say how many seconds it took."""
        begin = time.monotonic()
        self.process.send_signal(number)
        try:
            self.process.wait(LIMIT)
        except subprocess.TimeoutExpired:
            raise AssertionError(f"expected the app to stop, got: still running {LIMIT} s after {signal.Signals(number).name}")
        seconds = time.monotonic() - begin
        if self.piped:
            self.copying.join(LIMIT)
        return seconds

    def kill(self):
        """kill -9 of the server and of its workers."""
        if self.process.poll() is None:
            self.process.send_signal(signal.SIGSTOP)  # it must not start a new worker meanwhile
            self.pids |= children(self.process.pid)
        for pid in self.pids:
            kill(pid)
        self.process.wait()
        self.pids.clear()

    def close(self):
        if self.process:
            self.kill()


def copy_lines(pipe, path):
    with pipe, open(path, "wb") as log:
        for line in pipe:
            log.write(line)
            log.flush()


def kill(pid):
    try:
        os.kill(pid, signal.SIGKILL)
    except ProcessLookupError:
        pass


def children(pid):
    listing = subprocess.run(["ps", "-A", "-o", "pid=,ppid="], capture_output=True, text=True).stdout
    pairs = [tuple(map(int, line.split())) for line in listing.splitlines()]
    found, waiting = set(), [pid]
    while waiting:
        parent = waiting.pop()
        new = {child for child, its_parent in pairs if its_parent == parent} - found
        found |= new
        waiting += new
    return found
