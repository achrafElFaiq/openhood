"""Start and stop the test projects, each in its own process, and send them requests."""
import os
import re
import shutil
import socket
import ssl
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import httpx

PROJECTS = Path(__file__).parent / "projects"
NO_HTTPS = ssl.create_default_context()  # made once: it is slow to make, and never used
LIMIT = int(os.environ.get("TEST_LIMIT", 120))  # seconds: a generous guard against what never happens


def without_pytest(environment):
    """An app that sees the variables of pytest thinks that it is being tested, and opens no dashboard."""
    return {name: value for name, value in environment.items() if not name.startswith("PYTEST_")}


@dataclass
class Answer:
    """What the client saw of one request."""

    status: int
    sent: float  # the time on the clock of the client, before and after
    received: float
    start: float  # on a clock that only goes forward
    text: str = ""

    @property
    def age(self):
        """How long ago it was sent. A run that is on the page has ended, so it can not be longer.
        It can be a bit longer than what the client waited: the answer arrives before the function of the server is over."""
        return time.monotonic() - self.start


class App:
    """One test project, served by uvicorn on a free port chosen by the system."""

    def __init__(self, project, data_folder, **settings):
        data_folder = Path(data_folder).resolve()
        self.data_folder = str(data_folder)
        self.project = Path(project)
        if not self.project.is_absolute():  # a copy: inside a repository, the repository would be the project
            self.project = data_folder.with_name(f"{data_folder.name}-code") / project
            shutil.copytree(PROJECTS / project, self.project, dirs_exist_ok=True)
        self.settings = settings
        self.process = None
        self.answers = []  # one for each request that was answered

    def start(self, **settings):
        self.settings.update(settings)
        self.output = []
        self.process = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "app:app", "--host", "127.0.0.1", "--port", "0"],
            cwd=self.project,
            env={
                **without_pytest(os.environ),
                **self.settings,
                "OPENHOOD_DATA": self.data_folder,
                "PYTHONUNBUFFERED": "1",
                "PYTHONDONTWRITEBYTECODE": "1",
                "NO_PROXY": "*",
            },
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
        )
        self.reader = threading.Thread(target=self._read_output, daemon=True)
        self.reader.start()
        self.url = self.printed(r"Uvicorn running on (http://[\w.]+:\d+)")
        self.dashboard = self.printed(r"\[openhood\] (http://[\w.]+:\d+)")
        return self

    def _read_output(self):
        for line in self.process.stdout:
            self.output.append(line)

    def printed(self, pattern):
        end = time.monotonic() + LIMIT
        while time.monotonic() < end:
            found = re.search(pattern, "".join(self.output))
            if found:
                return found[1]
            if self.process.poll() is not None:
                break
            time.sleep(0.02)
        raise AssertionError(f"{self.project.name} did not print {pattern!r}:\n" + "".join(self.output))

    def stop(self, at_once=False):
        """`at_once` does not let the requests that are running end."""
        if self.process is None:
            return
        if at_once:
            self.process.kill()
        self.process.terminate()
        try:
            self.process.wait(LIMIT)
        except subprocess.TimeoutExpired:
            self.process.kill()
            self.process.wait()
        self.reader.join()
        self.process.stdout.close()
        self.process = None

    def send(self, method, path, **content):
        """`content` is what httpx takes: json, data, files, headers, content."""
        # A new connection each time: uvicorn closes the connection after an error nobody handled.
        sent, start = time.time(), time.monotonic()
        answer = httpx.request(method, self.url + path, timeout=LIMIT, trust_env=False, verify=NO_HTTPS, **content)
        answer = Answer(answer.status_code, sent, time.time(), start, answer.text)
        self.answers.append(answer)
        return answer

    def get(self, path, times=1):
        """Sends the same request several times, one after the other. Returns the last answer."""
        for _ in range(times):
            answer = self.send("GET", path)
        return answer

    def get_together(self, paths, at_once=20):
        """Sends many requests, several at the same time. Returns the answers in the order of the paths."""
        with ThreadPoolExecutor(at_once) as pool:
            return list(pool.map(self.get, paths))

    @contextmanager
    def in_background(self, path):
        """Sends a request, and waits for its answer at the end of the `with`."""
        with ThreadPoolExecutor(1) as pool:
            answer = pool.submit(self.get, path)
            yield answer
            answer.result()

    def leave(self, path):
        """A client that goes away before the end: once the first bytes came, or once the function holds."""
        address = self.url.removeprefix("http://").split(":")
        with socket.create_connection((address[0], int(address[1])), timeout=LIMIT) as client:
            client.sendall(f"GET {path} HTTP/1.1\r\nHost: localhost\r\n\r\n".encode())
            if path.startswith("/wait"):
                self.printed(f"(holding {path.rpartition('/')[2]}\n)")
            else:
                client.recv(1000)


@contextmanager
def running_app(project, data_folder, **settings):
    app = App(project, data_folder, **settings)
    try:
        yield app.start()
    finally:
        app.stop()


class OutsideHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", "2")
        self.end_headers()
        self.wfile.write(b"{}")

    def log_message(self, *args):
        pass


@contextmanager
def outside_servers(count):
    """Small local servers that play the outside world. Gives their ports."""
    servers = [ThreadingHTTPServer(("127.0.0.1", 0), OutsideHandler) for _ in range(count)]
    threads = [threading.Thread(target=server.serve_forever) for server in servers]
    for thread in threads:
        thread.start()
    try:
        yield [server.server_port for server in servers]
    finally:
        for server, thread in zip(servers, threads):
            server.shutdown()
            thread.join()
            server.server_close()


class Relay:
    """An address that never changes, in front of a dashboard that gets a new port at each start.

    `target` is the port of the dashboard. Without a target every connection is closed at once,
    as when nothing answers at this address.
    """

    def __init__(self):
        self.target = None
        self.listener = socket.create_server(("127.0.0.1", 0))
        self.address = f"http://127.0.0.1:{self.listener.getsockname()[1]}"
        self.connections = []
        self.thread = threading.Thread(target=self._accept, daemon=True)
        self.thread.start()

    def point_to(self, app):
        self.target = int(app.dashboard.rsplit(":", 1)[1])

    def cut(self):
        self.target = None
        for connection in self.connections:
            close(connection)
        self.connections = []

    def _accept(self):
        while True:
            try:
                browser, _ = self.listener.accept()
            except OSError:
                return
            try:
                dashboard = socket.create_connection(("127.0.0.1", self.target or 0))
            except OSError:
                close(browser)
                continue
            self.connections += [browser, dashboard]
            for source, destination in [(browser, dashboard), (dashboard, browser)]:
                threading.Thread(target=copy, args=(source, destination), daemon=True).start()

    def stop(self):
        close(self.listener)
        self.cut()
        self.thread.join(LIMIT)


def copy(source, destination):
    try:
        while data := source.recv(65536):
            destination.sendall(data)
    except OSError:
        pass
    close(source)
    close(destination)


def close(connection):
    try:
        connection.shutdown(socket.SHUT_RDWR)
    except OSError:
        pass
    connection.close()
