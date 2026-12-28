"""What every test file uses: `test` registers a test, `check` makes it red, `Bench` starts its servers and stops them all."""
import shutil
import sqlite3
import tempfile
import threading
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from server import LIMIT, Server

TESTS, PREPARED, OPEN = [], [], []


@dataclass
class Test:
    set: str
    name: str
    servers: int
    slow: bool
    run: Callable


class Red(AssertionError):
    def __init__(self, problems):
        super().__init__("\n".join(problems))
        self.problems = problems


class Skip(Exception):
    pass


def test(servers=1, slow=False):
    """Register a test of the file's set. `servers`: how many it runs at the same time. `slow` ones begin first."""
    def register(function):
        TESTS.append(Test(function.__module__.removeprefix("test_"), function.__name__, servers, slow, function))
        return function
    return register


def check(*lists_of_problems):
    problems = [problem for problems in lists_of_problems for problem in problems]
    if problems:
        raise Red(problems)


class Bench:
    def __init__(self):
        self.folder = Path(tempfile.mkdtemp(prefix="openhood_test_"))
        self.servers = []
        OPEN.append(self)

    def server(self, project, **options):
        """A server that is not started yet. Two servers share their saved requests unless they get other `data`."""
        self.servers.append(Server(self.folder, project, **options))
        return self.servers[-1]

    def close(self):
        if self in OPEN:
            OPEN.remove(self)
        for server in self.servers:
            server.close()
        for folder in self.folder.rglob("*"):
            if folder.is_dir():
                folder.chmod(0o700)
        shutil.rmtree(self.folder, ignore_errors=True)


def run_script(server):
    """Run a server's script to its end."""
    server.start(wait=False)
    code = server.process.wait(LIMIT)
    if code:
        raise AssertionError(f"expected the script to end well, got exit code {code}: ...{server.output()[-600:]}")


def databases(data):
    return sorted(Path(data).rglob("runs.db"))


def damage_problems(folder, data):
    """What SQLite says of a copy of the files, taken as they are."""
    copy = Path(tempfile.mkdtemp(dir=folder))
    shutil.copytree(data, copy / "data")
    problems = []
    for path in databases(copy):
        try:
            result = sqlite3.connect(path).execute("PRAGMA quick_check").fetchall()
        except sqlite3.DatabaseError as error:
            result = repr(error)
        if result != [("ok",)]:
            problems.append(f"quick_check: expected ok, got {result}")
    return problems


@contextmanager
def locked(data, how="EXCLUSIVE"):
    """Another program holds the file. EXCLUSIVE: it may block the reading too. IMMEDIATE: only the writing."""
    [path] = databases(data)
    other_program = sqlite3.connect(path, isolation_level=None, timeout=LIMIT)
    other_program.execute(f"BEGIN {how}")
    try:
        yield
    finally:
        other_program.execute("ROLLBACK")
        other_program.close()


class Prepared:
    """Saved requests made once by a real server, then copied by each test that needs them."""

    def __init__(self, make):
        self.make, self.lock, self.folder = make, threading.Lock(), None
        PREPARED.append(self)

    def copy_to(self, folder):
        with self.lock:
            if self.folder is None:
                bench = Bench()
                self.make(bench)
                self.folder = bench.folder
                OPEN.remove(bench)
        shutil.copytree(self.folder / "data", folder / "data")

    def close(self):
        if self.folder:
            shutil.rmtree(self.folder, ignore_errors=True)
