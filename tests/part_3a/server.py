"""Starts one test app on a free port, reads what it says of itself (the truth) and what OpenHood says of it."""
import contextlib
import json
import os
import re
import signal
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.append(str(HERE.parent))
from client import accepts_connections, get  # noqa: E402
from ports import free_port  # noqa: E402

LIMIT = 60  # seconds: the longest wait for anything; reaching it is a failure
LISTED = 10  # seconds: the longest wait for a request in the list; it takes less than one
ANNOUNCE = re.compile(r"\[openhood\] http://[\w.-]+:(\d+)")


class Server:
    loop = "asyncio"  # or uvloop: run.py --loop

    def __init__(self, project, with_openhood=True):
        self.project, self.with_openhood = Path(project), with_openhood
        self.temporary = tempfile.TemporaryDirectory(prefix="part_3a_", ignore_cleanup_errors=True)
        self.folder = Path(self.temporary.name)
        self.truth_file, self.log_file = self.folder / "truth.jsonl", self.folder / "log.txt"
        self.truth_file.touch()
        self.saved_ids, self.newest = {}, 0  # path -> ids of its requests, as far as the list was read
        self.reading, self.never_listed = threading.Lock(), set()

    def __enter__(self):
        for _ in range(3):  # another program may take the free port first
            self.start()
            if wait_until(lambda: self.process.poll() is not None or self.is_ready()) and self.process.poll() is None:
                return self
            self.stop()
        log = self.log()
        self.temporary.cleanup()
        raise RuntimeError(f"{self.project.name} did not start:\n{log[-1500:]}")

    def __exit__(self, *error):
        self.stop()
        self.temporary.cleanup()

    def start(self):
        self.port = free_port()
        folders = [*([] if self.with_openhood else [HERE / "without"]), HERE / "library"]
        environment = {k: v for k, v in os.environ.items() if not k.startswith("PYTEST_")}
        environment.update(
            PYTHONPATH=os.pathsep.join(map(str, folders)), PYTHONUNBUFFERED="1", PYTHONDONTWRITEBYTECODE="1", PYTHONHASHSEED="0",
            OPENHOOD_DATA=str(self.folder / "data"), TRUTH_FILE=str(self.truth_file), DASHBOARD_PORT=str(free_port()),
        )
        command = [sys.executable, "-m", "uvicorn", "app:app", "--host", "127.0.0.1", "--port", str(self.port), "--loop", self.loop, "--http", "h11"]
        with open(self.log_file, "wb") as log:
            self.process = subprocess.Popen(command, cwd=self.project, env=environment, stdin=subprocess.DEVNULL,
                                            stdout=log, stderr=subprocess.STDOUT, start_new_session=True)

    def is_ready(self):
        if self.with_openhood:
            printed = ANNOUNCE.search(self.log())
            if not printed:
                return False
            self.dashboard = int(printed[1])
        return accepts_connections(self.port)

    def stop(self):
        """What the app does when it stops is not the subject here."""
        self.process.terminate()
        try:
            self.process.wait(3)
        except subprocess.TimeoutExpired:
            with contextlib.suppress(ProcessLookupError, PermissionError):
                os.killpg(self.process.pid, signal.SIGKILL)
            self.process.wait()

    def log(self):
        return self.log_file.read_text(errors="replace")

    def truth(self, name):
        """What the functions of the request `name` said, in order."""
        needle = json.dumps({"request": name})[:-1]
        lines = self.truth_file.read_bytes().split(b"\n")[:-1]
        return [json.loads(line) for line in lines if line.startswith(needle.encode() + b",")]

    def saved(self, path):
        """What the dashboard says of the request sent to `path`, as text. None if it is not listed."""
        ids = wait_until(lambda: self.find(path), 0 if path in self.never_listed else LISTED)
        if not ids:
            self.never_listed.add(path)
        return self.read(f"/api/saved?id={ids[0]}") if ids else None

    def find(self, path):
        with self.reading:
            if path not in self.saved_ids:
                self.read_new_ones()
            return self.saved_ids.get(path)

    def read_new_ones(self):
        """Read the list from the newest to the last one already known."""
        before, found = "", []
        while True:
            page = json.loads(self.read("/api/runs" + before))["runs"]
            fresh = [run for run in page if run["id"] > self.newest]
            found += fresh
            if not page or len(fresh) < len(page):
                break
            before = f"?before={page[-1]['id']}"
        for run in reversed(found):
            self.saved_ids.setdefault(run["path"], []).append(run["id"])
        self.newest = max([self.newest, *(run["id"] for run in found)])

    def read(self, address):
        return get(self.dashboard, address).body.decode()


def wait_until(condition, limit=LIMIT):
    """Call `condition` until it is true; its last value."""
    end = time.monotonic() + limit
    while True:
        value = condition()
        if value or time.monotonic() > end:
            return value
        time.sleep(0.03)
