"""Call every route of the 88 projects, and addresses that are not routes. Each call must be listed once, or not at all."""
import itertools
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from urllib.parse import quote, unquote

import client
import server as servers
from server import wait_until
from compare import WAIT_FOR_LIST, Entry, check_list, entries, unmatched
from requests_for_routes import Document, decoded, fill_path, requests_of, route_accepts

ROOT = Path(__file__).resolve().parent.parent / "part_1"
PROJECTS = ROOT / "projects"
SUPPORT = ROOT / "support"
ONLY_SENDS = {"19_routes_without_decorators": "/api/live/{sensor}"}  # a WebSocket route that sends for ever and never listens
HOSTS = {"74_hosts": {"/feeds/{feed}": "partners.press.example"}}  # routes of one host, which expected.json does not say
NOT_LISTED = {  # static files and plain ASGI functions, which expected.json does not say
    "15_mounted_apps": ["/static/none.txt"],
    "73_mounted_apps": ["/static/index.html", "/static/none.txt", "/metrics/", "/site/index.html"],
}
UNKNOWN_METHOD = "LOCK"


def names():
    return sorted(p.parent.name for p in PROJECTS.glob("*/expected.json"))


def version(text):
    return tuple(int(part) for part in text.split(".")[:3])


def why_skipped(expected):
    import fastapi

    needed = expected.get("needs_fastapi")
    if needed and version(fastapi.__version__) < version(needed):
        return f"needs FastAPI {needed}, this is {fastapi.__version__}"


def run(name, kind="uvicorn"):
    """Check one project. Returns (number of requests sent, problems, reason when skipped)."""
    expected = json.loads((PROJECTS / name / "expected.json").read_text())
    skipped = why_skipped(expected)
    if expected.get("page") == "error":
        return 0, check_refusal(name, kind), None
    if not skipped and name.startswith("55_") and not kind.startswith("uvicorn"):
        skipped = "the project starts uvicorn itself"
    if not skipped and name.startswith("52_") and kind == "granian":
        skipped = "granian gives another name to a module whose folder is in a package: the app cannot start"
    if skipped:
        return 0, [], skipped
    with tempfile.TemporaryDirectory(prefix="part2_project_") as folder:
        copy = Path(folder, name)  # projects write files next to their code
        shutil.copytree(PROJECTS / name, copy)
        check = run_new_project if "start" in str(expected["apps"][0]) else run_old_project
        sent, problems, skipped = check(name, expected, copy, kind)
    if kind in servers.HIDES_WHO_LEFT and name in ONLY_SENDS:  # these requests never end: they cannot be listed
        problems = [p for p in problems if not (p.startswith("MISSING") and f"route={ONLY_SENDS[name]} " in p)]
    return sent, problems, skipped


def check_refusal(name, kind):
    """The project is wrong on purpose: openhood(app) must refuse it aloud, there is nothing to list."""
    make = lambda port: servers.server_command(kind, "main:app", port)  # noqa: E731
    error = servers.error_at_the_start(servers.Server(make, PROJECTS / name))
    return [] if "openhood(app" in error else [f"openhood(app) did not refuse this call | the server says: {error}"]


def run_old_project(name, expected, folder, kind):
    """01 to 50: openhood is added by helpers/watched.py. One server per app."""
    sent, problems = 0, []
    for target in expected["apps"]:
        routes = [r for r in expected["routes"] if r.get("app", target) == target]
        if len(expected["apps"]) > 1:
            routes = [r for r in routes if belongs_to(r, target, folder)]
        env = {**expected["env"], "WATCH_TARGET": target, "WATCH_SUPPORT": str(SUPPORT), "WATCH_ROOT": str(folder)}
        paths = [folder / p for p in env.pop("PYTHONPATH", "").split(os.pathsep) if p]
        make = lambda port: servers.server_command(kind, "watched:app", port)  # noqa: E731
        with servers.Server(make, folder, [*paths, servers.HELPERS], env) as server:
            count, found = check_app(server, name, routes, kind)
        sent, problems = sent + count, problems + found
    return sent, problems, None


def belongs_to(route, target, folder):
    """Several apps without labels: ask FastAPI, in the app's own process, which app has this route."""
    return (route["method"], route["path"]) in routes_of_app(target, folder)


def routes_of_app(target, folder):
    code = (
        "import sys, json, importlib; sys.path.insert(0, sys.argv[1]); import standins; standins.install(); sys.path.insert(0, sys.argv[2])\n"
        "m, _, a = sys.argv[3].partition(':'); app = getattr(importlib.import_module(m), a)\n"
        "print('ROUTES' + json.dumps([[k.upper(), p] for p, item in app.openapi()['paths'].items() for k in item]))"
    )
    env = servers.clean_environment([servers.WITHOUT_OPENHOOD], {})
    out = subprocess.run([sys.executable, "-c", code, str(SUPPORT), str(folder), target], env=env, cwd=folder, capture_output=True, text=True)
    return [tuple(pair) for pair in json.loads(out.stdout.partition("ROUTES")[2])]


def run_new_project(name, expected, folder, kind):
    """51 to 90: the project calls openhood itself."""
    apps = expected["apps"]
    base = {**expected.get("env", {})}
    libraries = [folder / expected["libraries"]] if "libraries" in expected else []
    libraries += [folder / p for p in expected.get("pythonpath", [])]
    if isinstance(apps[0]["start"], dict):
        make = lambda port: [sys.executable, apps[0]["start"]["python"]]  # noqa: E731
        with servers.Server(make, folder, libraries, base, dashboards=len(apps)) as server:
            return check_apps_of_one_process(server, name, apps, kind)
    sent, problems = 0, []
    for app in apps:
        options = list(app["start"])
        target = options.pop()
        cwd = folder / app.get("cwd", ".")
        paths = [*libraries, *(folder / p for p in app.get("pythonpath", []))]
        if "--app-dir" in options:
            paths.append(cwd / options[options.index("--app-dir") + 1])
        root_path = options[options.index("--root-path") + 1] if "--root-path" in options else ""
        make = lambda port: servers.server_command(kind, target, port, root_path=root_path, factory="--factory" in options)  # noqa: E731
        with servers.Server(make, cwd, paths, base) as server:
            count, found = check_app(server, name, app["routes"], kind, app)
        sent, problems = sent + count, problems + found
    return sent, problems, None


def check_apps_of_one_process(server, name, apps, kind):
    """Two apps, two dashboards: SPEC.md does not say which address is whose, so each app takes the list that fits it best."""
    ports = [server.port, server.second_port]
    wait_until(lambda: servers.accepts_connections(server.second_port))
    calls = [Calls(port, name, app["routes"], app, kind) for port, app in zip(ports, apps)]
    for c in calls:
        c.call_everything()
    problems = [p for c in calls for p in check_list(server, c.expected, c.send_marker, page_of(server, c.expected))]
    return sum(c.sent for c in calls), problems, None


def page_of(server, expected):
    """The dashboard that lists the most of these requests."""

    def missing(page):
        return len(unmatched(expected, entries(server.read_list(page)))[0])

    pages = range(len(server.pages))
    wait_until(lambda: any(missing(page) == 0 for page in pages), WAIT_FOR_LIST)
    return min(pages, key=missing)


def check_app(server, name, routes, kind, app=None):
    calls = Calls(server.port, name, routes, app or {}, kind)
    calls.call_everything()
    if not calls.expected:
        return calls.sent, check_empty_list(server)
    return calls.sent, check_list(server, calls.expected, calls.send_marker)


def check_empty_list(server):
    """An app without routes has no marker: a normal stop saves everything, so read the list after a restart."""
    server.stop()
    if not server.start():
        return ["the server did not start again"]
    return [f"INVENTED: {run}" for run in server.read_list()]


class Calls:
    """Sends the requests of one app and keeps what must be listed."""

    def __init__(self, port, name, routes, app, kind):
        self.kind = kind
        self.port, self.routes, self.app = port, routes, app
        self.hosts, self.not_listed = HOSTS.get(name, {}), NOT_LISTED.get(name, [])
        self.numbers = itertools.count(1)
        self.sent = 0
        self.expected = []
        self.openapi_url = app.get("openapi_url") or "/openapi.json"  # null: the project has none
        self.document = Document(self.ask("GET", self.openapi_url).body)

    def ask(self, method, target, headers=None, body=None):
        self.sent += 1
        return client.send(self.port, method, target, headers, body)

    def call_everything(self):
        for route in self.routes:
            self.call_route(route)
        for step in self.app.get("then", []):
            self.change_routes(step)
        self.call_what_is_not_listed()

    def call_route(self, route):
        for path, target, headers, body in requests_of(route, self.document, self.numbers):
            owner = self.owner(route["method"], path)
            if route["path"] in self.hosts:
                headers["Host"] = self.hosts[route["path"]]
            for method in ("GET", "POST") if route["method"] == "ANY" else (route["method"],):
                self.call(method, target, headers, body, owner)

    def call(self, method, target, headers, body, route_path):
        """Send one request; it must be listed when `route_path` is given."""
        if method == "WEBSOCKET":
            self.sent += 1
            answer = client.websocket(self.port, target, headers=headers)
        else:
            answer = self.ask(method, target, headers, body)
        if route_path is not None:
            self.expected.append(Entry(method, decoded(target), route_path, servers.status_to_list(self.kind, method, answer.status)))
        return answer

    def owner(self, method, path):
        """The declared path of the only route that accepts this address."""
        accepting = {r["path"] for r in self.routes if r["method"] in (method, "ANY") and route_accepts(r["path"], path)}
        if path in accepting:  # a route without parameters, next to one with parameters
            return path
        if len(accepting) != 1:
            raise AssertionError(f"cannot say which route answers {method} {path}: {accepting}")
        return accepting.pop()

    def change_routes(self, step):
        """The project changes its routes while it runs: call the new ones, and the ones that are gone."""
        method, path = step["request"]
        self.call(method, path, {}, None, self.owner(method, path))
        gone = [r for r in self.routes if (r["method"], r["path"]) not in [(s["method"], s["path"]) for s in step["routes"]]]
        self.routes = step["routes"]
        for route in self.routes:
            self.call_route(route)
        for route in gone:
            self.call(route["method"], fill_path(route["path"], {}, next(self.numbers)), {}, None, None)

    def call_what_is_not_listed(self):
        """FastAPI's pages, unknown addresses, a method nobody accepts, a last / too many."""
        paths = {r["path"] for r in self.routes}
        for path in dict.fromkeys([self.openapi_url, "/docs", "/redoc", "/docs/oauth2-redirect", "/no/such/page", "/%2e%2e/x", *self.not_listed]):
            if not self.is_route(path):
                self.call("GET", path, {}, None, None)
        for path in sorted(paths):
            filled = quote(fill_path(path, {}, next(self.numbers)))
            if not any(r["method"] == "ANY" and r["path"] == path for r in self.routes):
                self.call(UNKNOWN_METHOD, filled, {}, None, None)
            slash = filled.rstrip("/") if filled.endswith("/") else filled + "/"
            if slash and not self.is_route(unquote(slash)):
                self.call("GET", slash, {}, None, None)

    def is_route(self, path):
        return any(route_accepts(r["path"], path) for r in self.routes)

    def send_marker(self):
        """A last request that must be listed: the first route again, with a new number."""
        route = self.routes[0]
        path, target, headers, body = next(requests_of(route, self.document, self.numbers))
        headers["Host"] = self.hosts.get(route["path"], client.HOST)
        answer = self.call(route["method"], target, headers, body, None)
        return Entry(route["method"], decoded(target), self.owner(route["method"], path), answer.status)
