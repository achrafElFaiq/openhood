"""Several watched apps in one process: each dashboard lists the requests of its own app, and only them."""
import sys
from pathlib import Path

import client
import server as servers
from call_projects import page_of
from compare import WAIT_FOR_LIST, Entry, check_list

FOLDER = Path(__file__).resolve().parent / "several_apps"
ROUNDS = 20


def names():
    return ["twins_one_loop", "twins_two_threads", "app_and_mounted_app"]


def run(name, kind="uvicorn"):
    if name == "app_and_mounted_app":
        return app_and_mounted_app(kind)
    if not kind.startswith("uvicorn"):
        return 0, [], "the script starts uvicorn itself"
    make = lambda port: [sys.executable, "run.py"]  # noqa: E731
    env = {"TOGETHER": name.removeprefix("twins_").replace("_", " ")}
    with servers.Server(make, FOLDER, env=env, dashboards=2) as server:
        servers.wait_until(lambda: servers.accepts_connections(server.second_port))
        one, two = Lines(server.port), Lines(server.second_port)
        for n in range(1, ROUNDS + 1):
            call_twins(one, two, n)
        return one.sent + two.sent, check_both(server, one, two), None


def call_twins(one, two, n):
    """The same addresses on both apps, in turn; only the numbers differ: 1000 more for the second one."""
    for app, number in ((one, n), (two, 1000 + n)):
        app.get(f"/shared/{number}", "/shared/{n}")
        app.get(f"/part/items/{number}", "/part/items/{n}")
        app.get(f"/same/{number}", "/same/{n}")
        app.websocket(f"/live/{number}", "/live/{n}")
        app.get(f"/unknown/{number}", None)
    one.get(f"/asks-two/{n}", "/asks-two/{n}")
    two.lines.append(Entry("GET", f"/shared/{n}", "/shared/{n}", 200))  # asked by the first app
    one.get(f"/only-two/{n}", None)
    two.get(f"/only-two/{n}", "/only-two/{n}")


def app_and_mounted_app(kind):
    """The mounted app receives its requests too: its list has them, with the route as it declares it."""
    make = lambda port: servers.server_command(kind, "app:app", port)  # noqa: E731
    with servers.Server(make, FOLDER) as server:
        whole = Lines(server.port)
        part = []
        for n in range(1, ROUNDS + 1):
            whole.get(f"/books/{n}", "/books/{n}")
            status = whole.get(f"/part/items/{n}", "/part/items/{n}")
            part.append(Entry("GET", f"/part/items/{n}", "/items/{n}", status))
        servers.wait_until(lambda: len(server.find_pages()) >= 2, WAIT_FOR_LIST)
        if len(server.pages) < 2:
            return whole.sent, ["NO DASHBOARD for the mounted app: expected 2 addresses | printed " + str(server.pages)], None

        def part_marker():
            whole.lines.append(Entry("GET", "/part/items/999", "/part/items/{n}", whole.get("/part/items/999", None)))
            return Entry("GET", "/part/items/999", "/items/{n}", 200)

        problems = [f"[mounted app] {p}" for p in check_list(server, part, part_marker, page_of(server, part))]
        problems += [f"[whole app] {p}" for p in check_list(server, whole.lines, whole.send_marker, page_of(server, whole.lines))]
        return whole.sent, problems, None


def check_both(server, *apps):
    pages = [page_of(server, app.lines) for app in apps]
    if len(set(pages)) < len(apps):
        return [f"expected one dashboard for each app | both apps fit dashboard {pages[0]}"]
    return [f"[app {i + 1}] {p}" for i, app in enumerate(apps) for p in check_list(server, app.lines, app.send_marker, pages[i])]


class Lines:
    """Calls one app and keeps what its dashboard must list."""

    def __init__(self, port):
        self.port, self.sent, self.lines = port, 0, []

    def get(self, path, route):
        return self.keep("GET", path, route, client.send(self.port, "GET", path).status)

    def websocket(self, path, route):
        return self.keep("WEBSOCKET", path, route, client.websocket(self.port, path, leave="wait").status)

    def keep(self, method, path, route, status):
        self.sent += 1
        if route:
            self.lines.append(Entry(method, path, route, status))
        return status

    def send_marker(self):
        self.get("/last/1", "/last/{n}")
        return self.lines.pop()
