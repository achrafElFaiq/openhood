"""Start an app on a real server, find OpenHood's dashboard, read its list, stop the server."""
import contextlib
import http.client
import importlib.util
import json
import os
import re
import signal
import socket
import struct
import subprocess
import sys
import tempfile
import time
from collections import Counter
from pathlib import Path
from urllib.parse import urlsplit

HERE = Path(__file__).resolve().parent
sys.path.append(str(HERE.parent))
from ports import free_port  # noqa: E402

HELPERS = HERE / "helpers"
WITHOUT_OPENHOOD = HERE.parent / "part_1" / "support" / "without"
LIMIT = 30  # seconds: the longest wait for anything; reaching it is a failure
STUCK = 8  # seconds: a server that has not stopped is asked what it is doing; granian kills its workers after 10
ANNOUNCE = re.compile(r"\[openhood\] (http://[\w.-]+:\d+)")  # several workers may print on one line
# What some servers do differently, whatever the app is
KILLS_ITS_WORKERS = {"hypercorn"}  # with several workers, it does not wait for the end of their lifespan
HIDES_WHO_LEFT = {"granian", "hypercorn"}  # a WebSocket route that only sends is never told that its visitor left: it runs for ever
KEEPS_THE_ADDRESS = {"granian", "hypercorn"}  # their root path is not added to the address
CHOOSES_THE_STATUS_OF_A_CRASH = {"granian"}  # 403 for a WebSocket, 500 for a stream that already said 200
NEEDS = {
    "uvicorn": ["uvicorn"],
    "uvicorn-uvloop": ["uvicorn", "uvloop", "httptools"],
    "hypercorn": ["hypercorn"],
    "granian": ["granian"],
}


def status_to_list(kind, method, received):
    """The status the visitor received; None, not checked, when it may be the server's own choice after a crash."""
    own_choice = received == (403 if method == "WEBSOCKET" else 500)
    return None if kind in CHOOSES_THE_STATUS_OF_A_CRASH and own_choice else received


def missing_modules(kind):
    """The modules this kind of server needs and that are not installed."""
    return [name for name in NEEDS[kind] if importlib.util.find_spec(name) is None]


def server_command(kind, target, port, workers=1, root_path="", factory=False):
    """The command line that serves `target` (module:app) with this kind of server."""
    python = [sys.executable, "-m"]
    if kind.startswith("uvicorn"):
        loop = ["--loop", "uvloop", "--http", "httptools"] if kind == "uvicorn-uvloop" else ["--loop", "asyncio", "--http", "h11"]
        command = [*python, "uvicorn", target, "--host", "127.0.0.1", "--port", str(port), "--workers", str(workers), *loop]
        return command + (["--root-path", root_path] if root_path else []) + (["--factory"] if factory else [])
    if kind == "hypercorn":
        target = target + "()" if factory else target
        command = [*python, "hypercorn", target, "--bind", f"127.0.0.1:{port}", "--workers", str(workers)]
        return command + (["--root-path", root_path] if root_path else [])
    command = [*python, "granian", target, "--interface", "asgi", "--host", "127.0.0.1", "--port", str(port), "--workers", str(workers)]
    command += ["--backlog", "4096", "--backpressure", "4096"]  # by default, it lets about 1,000 requests in at once
    command += ["--workers-kill-timeout", "10"]  # else it waits for ever for a WebSocket that never ends
    return command + (["--url-path-prefix", root_path] if root_path else []) + (["--factory"] if factory else [])


def clean_environment(folders, extra):
    """The environment of the app: no PYTEST_*, no proxy, sets always in the same order, the given folders importable."""
    env = {k: v for k, v in os.environ.items() if not k.startswith("PYTEST_") and k.lower() not in ("http_proxy", "https_proxy", "all_proxy")}
    env.update(PYTHONUNBUFFERED="1", PYTHONDONTWRITEBYTECODE="1", PYTHONHASHSEED="0", PYTHONPATH=os.pathsep.join(str(f) for f in [*folders, HELPERS / "where_stuck"]))
    env.update(extra)
    return env


class OneMessage(http.client.HTTPConnection):
    """Sends the headers and the body together. Sent apart, the body can arrive when the server has already answered
    and closed: the system then throws the answer away, or not, depending on the moment."""

    pieces = None

    def endheaders(self, message_body=None, *, encode_chunked=False):
        self.pieces = []
        try:
            super().endheaders(message_body, encode_chunked=encode_chunked)
            message = b"".join(self.pieces)
        finally:
            self.pieces = None
        self.send(message)

    def send(self, data):
        if self.pieces is None:
            super().send(data)
        else:
            self.pieces.append(data)


class ShortConnection(OneMessage):
    """A connection that leaves nothing behind when it is closed: with tens of thousands of them, the system
    would have no free port left, because it keeps the port of a closed connection for a while."""

    def connect(self):
        super().connect()
        close_at_once(self.sock)


def close_at_once(sock):
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack("ii", 1, 0))


class Server:
    """A running app. `make_command(port)` gives its command line."""

    def __init__(self, make_command, cwd, folders=(), env=None, dashboards=1, data=None, with_openhood=True):
        self.make_command, self.cwd = make_command, str(cwd)
        self.stuck = ""  # what it was doing when it did not stop
        self.folders = [*([] if with_openhood else [WITHOUT_OPENHOOD]), cwd, *folders]
        self.env = env or {}
        self.dashboards = dashboards if with_openhood else 0
        self.temporary = tempfile.TemporaryDirectory(prefix="part2_", ignore_cleanup_errors=True)
        self.data = data or os.path.join(self.temporary.name, "data")
        self.log_path = os.path.join(self.temporary.name, "log.txt")
        self.pages = []

    def __enter__(self):
        for attempt in range(3):  # another program may take the free port first: then ask for another one
            if self.start():
                return self
        messages = [line for line in self.log().splitlines() if line and not line.startswith(" ")]
        self.close()
        raise RuntimeError("the server did not start:\n" + "\n".join(messages[-8:]))

    def __exit__(self, *error):
        self.close()

    def start(self):
        """Start the process; True once the app and its dashboards are ready."""
        self.port, self.second_port = free_port(), free_port()
        ports = {"PORT": str(self.port), "SECOND_PORT": str(self.second_port), "OPENHOOD_DATA": self.data}
        with open(self.log_path, "wb") as log:
            self.process = subprocess.Popen(
                self.make_command(self.port), cwd=self.cwd, stdout=log, stderr=subprocess.STDOUT,
                env=clean_environment(self.folders, {**ports, **self.env}), start_new_session=True,
            )
        ready = wait_until(lambda: self.process.poll() is not None or self.is_ready())
        if ready and self.process.poll() is None:
            return True
        self.stop()
        return False

    def is_ready(self):
        return len(self.find_pages()) >= self.dashboards and accepts_connections(self.port)

    def find_pages(self):
        """The addresses of the dashboards, as printed."""
        self.pages = ANNOUNCE.findall(self.log())
        return self.pages

    def log(self):
        return Path(self.log_path).read_text(errors="replace")

    def read_list(self, page=0):
        """Every request OpenHood lists, oldest first."""
        runs, before = [], ""
        while True:
            answer = self.read_page(before, page)
            if not answer["runs"]:
                return runs[::-1]
            runs += answer["runs"]
            before = f"?before={answer['runs'][-1]['id']}"

    def read_page(self, before="", page=0):
        connection = ShortConnection(urlsplit(self.pages[page]).netloc, timeout=LIMIT)
        connection.request("GET", "/api/runs" + before)
        answer = json.loads(connection.getresponse().read())
        connection.close()
        return answer

    def stop(self, how=signal.SIGTERM):
        """Ask the server to stop and wait for it. False when it had to be killed."""
        if self.process.poll() is None:
            self.process.send_signal(how)
        stopped = self.ends_within(STUCK)
        if not stopped:
            before = len(self.log())
            self.signal_all(signal.SIGUSR1)
            time.sleep(1)  # the time to print
            self.stuck = self.log()[before:]
            stopped = self.ends_within(LIMIT - STUCK)
        self.signal_all(signal.SIGKILL)  # what is left of our own process group
        self.process.wait()
        return stopped

    def ends_within(self, seconds):
        try:
            self.process.wait(seconds)
            return True
        except subprocess.TimeoutExpired:
            return False

    def signal_all(self, number):
        with contextlib.suppress(ProcessLookupError, PermissionError):
            os.killpg(self.process.pid, number)

    def close(self):
        self.stop()
        self.final_log = self.log()
        if self.stuck:  # known already; the rest is about how the server was ended
            self.final_log = self.final_log.partition(self.stuck)[0]
        self.temporary.cleanup()


def error_at_the_start(server):
    """What an app that must not start prints. Some servers stop at once, others open their port first."""
    try:
        server.start()
        wait_until(lambda: ERROR_LINE.search(server.log()))
        return "\n".join(line for line in server.log().splitlines() if ERROR_LINE.fullmatch(line))
    finally:
        server.close()


NEW_EACH_TIME = re.compile(
    r"(?<=127\.0\.0\.1:)\d+"  # a port
    r"|\[\d{4}-\d\d-\d\d \d\d:\d\d:\d\d [+-]\d{4}\]"  # a date
    r"|(?<=process )\[\d+\]|\[\d+\](?= \[[A-Z]+\])|(?<=PID: )\d+"  # the number of a process
)
VISITOR_GONE = "ASGI transport error"  # granian says it or not, depending on when the visitor closed
ERROR_LINE = re.compile(r"[ |+-]*(\w[\w.]*(Error|Exception|Group|Disconnect|Interrupt)\b.*)")


def log_differences(plain, watched):
    """What the server logged without and with OpenHood: requests, errors, and the app's own lines in the tracebacks.

    The other lines of a traceback are the layers that were crossed. The order is not compared: requests overlap.
    """
    without, with_it = Counter(log_lines(plain)), Counter(log_lines(watched))
    if watched.stuck and not plain.stuck:
        return [f"THE SERVER DOES NOT STOP with OpenHood. What it was doing:\n{watched.stuck}"]
    gone = [f"THE SERVER LOG LOST: {line}" for line in (without - with_it).elements()]
    return gone + [f"THE SERVER LOG GAINED: {line}" for line in (with_it - without).elements()]


def log_lines(server):
    for line in ANNOUNCE.sub("", server.final_log).splitlines():
        if not line.strip() or VISITOR_GONE in line:
            continue
        error = ERROR_LINE.fullmatch(line)
        if error or not line.startswith(" ") or line.lstrip().startswith(f'File "{server.cwd}'):
            yield NEW_EACH_TIME.sub("N", error[1] if error else line.strip())


def accepts_connections(port):
    try:
        socket.create_connection(("127.0.0.1", port), timeout=1).close()
        return True
    except OSError:
        return False


def wait_until(condition, limit=LIMIT):
    """Call `condition` until it is true; its last value."""
    end = time.monotonic() + limit
    while True:
        value = condition()
        if value or time.monotonic() > end:
            return value
        time.sleep(0.03)
