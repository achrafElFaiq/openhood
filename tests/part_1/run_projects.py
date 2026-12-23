"""Run every labelled project on a real server and compare what openhood reads with the labels.

    python run_projects.py                       every project: apps/ and ../projects
    python run_projects.py 58_plugins_added_later    one project (or several), by folder name
    python run_projects.py --projects DIR        another folder

Exit code 0 when everything is right, 1 otherwise. See TESTED.md for the projects.
Each project is copied to a temporary folder and served twice: without openhood, then with it.
"""
import argparse
import json
import os
import re
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import threading
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import fastapi
import httpx

HERE = Path(__file__).resolve().parent
SUPPORT = HERE / "support"
PRINTED = re.compile(r"^\[openhood\] (http://\S+)", re.M)
LIMIT = 30  # seconds before a server that says nothing is a failure
STOP_LIMIT = 10
ROUTE_FIELDS = ("function", "file", "line", "summary", "description", "tags", "deprecated", "in_schema", "openapi_extra", "parameters_known")
PARAMETER_FIELDS = ("type", "required", "default", "media_type")
APP_FIELDS = ("name", "version", "summary", "description", "tags")
NOTHING = (None, "", {}, [])

_ports, _lock = set(), threading.Lock()


class Broken(Exception):
    """A server that did not do what was waited for."""


def free_port():
    with _lock:
        while True:
            with socket.socket() as s:
                s.bind(("127.0.0.1", 0))
                port = s.getsockname()[1]
            if port not in _ports:
                _ports.add(port)
                return port


def numbers(version):
    return [int(n) for n in re.findall(r"\d+", version)[:3]]


def too_old_for(source):
    """The version of FastAPI a project needs, when the installed one is older."""
    needed = json.loads((source / "expected.json").read_text("utf-8")).get("needs_fastapi")
    return needed if needed and numbers(fastapi.__version__) < numbers(needed) else None


# ---------------------------------------------------------------- one server

class Server:
    def __init__(self, command, cwd, env, ports, logs):
        self.ports = ports
        self.out_file, self.err_file = Path(f"{logs}.out"), Path(f"{logs}.err")
        with open(self.out_file, "wb") as out, open(self.err_file, "wb") as err:
            self.process = subprocess.Popen(command, cwd=cwd, env=env, stdout=out, stderr=err, start_new_session=True)

    out = property(lambda self: self.out_file.read_text("utf-8", "replace"))
    err = property(lambda self: self.err_file.read_text("utf-8", "replace"))

    def wait(self, condition, what):
        end = time.monotonic() + LIMIT
        while time.monotonic() < end:
            answer = condition()
            if answer:
                return answer
            if self.process.poll() is not None:
                raise Broken(f"the process ended with {self.process.returncode} while waiting for {what}: {last_lines(self.err)}")
            time.sleep(0.03)
        raise Broken(f"{what}: nothing after {LIMIT} s: {last_lines(self.err)}")

    def up(self):
        for port in self.ports.values():
            self.wait(lambda: is_open(port), f"the port of the app")
        return self

    def pages(self, count):
        return self.wait(lambda: (lambda found: found if len(found) >= count else None)(PRINTED.findall(self.out)),
                         f"{count} printed line(s) '[openhood] http://...' (printed: {self.out.strip()!r})")

    def stop(self):
        """Ask it to stop as Docker does. Returns its exit code and how long it took."""
        started = time.monotonic()
        self.process.send_signal(signal.SIGTERM)
        try:
            return self.process.wait(STOP_LIMIT), time.monotonic() - started
        except subprocess.TimeoutExpired:
            raise Broken(f"still running {STOP_LIMIT} s after SIGTERM: {last_lines(self.err)}")

    def kill(self):
        if self.process.poll() is None:
            os.killpg(self.process.pid, signal.SIGKILL)  # its own session, started above
            self.process.wait(5)


def is_open(port):
    with socket.socket() as s:
        s.settimeout(1)
        return s.connect_ex(("127.0.0.1", port)) == 0


def last_lines(text):
    return " | ".join(line.strip() for line in text.strip().splitlines()[-4:]) or "(nothing on stderr)"


def ask(url, method="GET"):
    return httpx.request(method, url, trust_env=False, timeout=15)


def answer_of(url):
    """What a user receives, without what changes from one second to the next."""
    response = ask(url)
    headers = sorted((k, v) for k, v in response.headers.items() if k != "date")
    return response.status_code, headers, response.content


# ---------------------------------------------------------------- comparing

def same(expected, got):
    if isinstance(expected, dict) and expected.get("any") is True:
        return True
    if isinstance(expected, dict) and "any_of" in expected:
        return any(same(one, got) for one in expected["any_of"])
    if expected in NOTHING:
        return got in NOTHING
    return type(expected) is type(got) and expected == got


def show(value):
    text = json.dumps(value, ensure_ascii=False)
    return text if len(text) < 300 else text[:300] + "..."


def without_root_path(document, app):
    """FastAPI adds the root path to `servers` when it serves the document: it depends on the request."""
    if "root_path" not in app:
        return document
    servers = [s for s in document.get("servers", []) if s["url"] != app["root_path"]]
    return {k: v for k, v in document.items() if k != "servers"} | ({"servers": servers} if servers else {})


def inside(one, two, where=""):
    """Where two JSON documents differ, the deepest places: one sentence each."""
    if isinstance(one, dict) and isinstance(two, dict):
        return [line for key in sorted({*one, *two}) for line in (
            inside(one[key], two[key], f"{where} > {key}") if key in one and key in two
            else [f"{where} > {key}: {'missing in the second' if key in one else 'only in the second'}"])]
    return [] if one == two else [f"{where}: {show(one)} / {show(two)}"]


def differences_of_route(expected, got):
    where, found = f"{expected['method']} {expected['path']}", []
    for field in ROUTE_FIELDS:
        value = got.get(field)
        if field == "deprecated":
            value = value or False  # not deprecated: False or nothing, SPEC.md does not say which
        if field in expected and not same(expected[field], value):
            found.append(f"{where} {field}: expected {show(expected[field])}, got {show(got.get(field))}")
    if "parameters" not in expected:
        return found
    wanted, given = list(expected["parameters"]), list(got.get("parameters") or [])
    for one in wanted:
        match = next((g for g in given if (g.get("in"), g.get("name")) == (one["in"], one["name"])), None)
        if match is None:
            found.append(f"{where} parameter {one['in']} {one['name']}: expected, missing")
            continue
        given.remove(match)
        for field in PARAMETER_FIELDS:
            if not same(one[field], match.get(field)):
                found.append(f"{where} parameter {one['in']} {one['name']} {field}: expected {show(one[field])}, got {show(match.get(field))}")
    return found + [f"{where} parameter {g.get('in')} {g.get('name')}: not expected, got {show(g)}" for g in given]


def differences_of_routes(expected, got):
    """Routes are matched on method and path; the same pair twice is matched with the closest one."""
    found, left = [], list(got)
    for route in expected:
        twins = [g for g in left if (g.get("method"), g.get("path")) == (route["method"], route["path"])]
        if not twins:
            found.append(f"{route['method']} {route['path']}: expected, missing")
            continue
        best = min(twins, key=lambda g: len(differences_of_route(route, g)))
        left.remove(best)
        found += differences_of_route(route, best)
    return found + [f"{g.get('method')} {g.get('path')}: not expected, got function {show(g.get('function'))} file {show(g.get('file'))}" for g in left]


def differences_of_app(expected, got):
    found = [f"{field}: expected {show(expected[field])}, got {show(got.get(field))}"
             for field in APP_FIELDS if field in expected and not same(expected[field], got.get(field))]
    if got.get("project") != expected["project"]:
        found.append(f"project: expected {show(expected['project'])}, got {show(got.get('project'))}")
    problem = expected.get("problem")
    if (problem is None and got.get("problem") not in NOTHING) or (problem and problem not in str(got.get("problem"))):
        found.append(f"problem: expected {show(problem)}, got {show(got.get('problem'))}")
    return found


def operation_of(route, document):
    """What a FastAPI document says of a route; None when it is not in it."""
    path = re.sub(r"\{(\w+):\w+\}", r"{\1}", route["path"])
    return document.get("paths", {}).get(path, {}).get(route["method"].lower())


def fill_from_documentation(app, document):
    """A text that belongs to Python or a library, not to the project: the right one is what the app itself documents."""
    for route in app["routes"]:
        if route.get("description") == {"from": "documentation"}:
            route["description"] = operation_of(route, document)["description"]


def differences_with_fastapi(app, document):
    """The labels themselves, checked with the document FastAPI makes without openhood."""
    found, seen = [], Counter((r["method"], r["path"]) for r in app["routes"])
    for route in app["routes"]:
        operation = operation_of(route, document)
        if operation is None or seen[route["method"], route["path"]] > 1:
            continue
        where = f"LABEL {route['method']} {route['path']}"
        shown = {(p["in"], p["name"]): p["required"] for p in operation.get("parameters", [])}
        wanted = {(p["in"], p["name"]): p["required"] for p in route["parameters"] if p["in"] != "body"}
        body = [p for p in route["parameters"] if p["in"] == "body"]
        content = operation.get("requestBody", {})
        pairs = [("parameters", {k: v for k, v in wanted.items() if k[1] != "secret"}, shown),
                 ("tags", route["tags"], operation.get("tags", [])),
                 ("deprecated", route["deprecated"], operation.get("deprecated", False)),
                 ("in_schema", route["in_schema"], True),
                 ("media type", sorted({p["media_type"] for p in body}), sorted(content.get("content", {}))),
                 ("body required", any(p["required"] for p in body), content.get("required", False))]
        if route["summary"]:
            pairs.append(("summary", route["summary"], operation["summary"]))
        if isinstance(route["description"], str):
            pairs.append(("description", route["description"], operation.get("description", "")))
        found += [f"{where} {name}: label {a}, FastAPI {b}" for name, a, b in pairs if a != b]
    return found


# ---------------------------------------------------------------- one project

def new_groups(labels):
    """The apps of a project from 51 to 90, those of one process together."""
    groups = {}
    for app in labels["apps"]:
        groups.setdefault(json.dumps(app["start"]), []).append(app)
    return list(groups.values())


def outside_groups(labels):
    groups = []
    for target in labels["apps"]:
        routes = []
        for r in labels["routes"]:
            if r.get("app", target) != target:
                continue
            file, _, function = (r["handler"] or ":").partition(":")
            routes.append({"method": r["method"], "path": r["path"], "function": function.split(".")[-1], "file": file})
        # SPEC.md: HEAD is not listed when the same route also has another method
        routes = [r for r in routes if r["method"] != "HEAD" or not any(
            o is not r and {**o, "method": "HEAD"} == r for o in routes)]
        shared = {(r["method"], r["path"]) for r in labels["routes"] if "app" not in r} if len(labels["apps"]) > 1 else set()
        groups.append([{"target": target, "routes": routes, "shared": shared}])
    return groups


class Project:
    def __init__(self, source, temp):
        self.name = source.name
        self.labels = json.loads((source / "expected.json").read_text("utf-8"))
        self.outside = "outcome" in self.labels  # 01 to 50: support/launcher.py adds openhood, their code does not call it
        self.base = Path(temp) / self.name
        self.folder = self.base / self.name
        shutil.copytree(source, self.folder, ignore=shutil.ignore_patterns("__pycache__", "expected.json"))
        self.libraries = None
        if self.labels.get("libraries"):  # an installed library lives outside the project
            self.libraries = self.base / "site-packages"
            shutil.move(self.folder / self.labels["libraries"], self.libraries)
        if self.labels.get("git"):  # a .git folder cannot be kept in a repository
            (self.folder / ".git").mkdir()
        self.count, self.placed = 0, set()

    def start(self, app, real):
        folder = self.folder
        env = {k: v for k, v in os.environ.items() if not k.startswith(("PYTEST_", "OPENHOOD", "OTEL_")) and k != "PYTHONPATH"}
        # PYTHONHASHSEED: FastAPI names a route with several methods after the first of a set, which changes at each start
        env.update(OPENHOOD_DATA=str(self.base / "data"), PYTHONDONTWRITEBYTECODE="1", PYTHONIOENCODING="utf-8", PYTHONHASHSEED="0")
        env.update(self.labels.get("env") or {})
        ports, python_path = {"PORT": free_port()}, []
        if self.outside:
            command = [sys.executable, str(SUPPORT / "launcher.py"), str(folder), app["target"], str(ports["PORT"])]
            env["PAGE_PORT"] = str(free_port())
            python_path += [str(folder / p) for p in env.pop("PYTHONPATH", "").split(os.pathsep) if p]
            cwd = folder
        else:
            cwd = folder / app.get("cwd", ".")
            python_path += [str(folder / p) for p in self.labels.get("pythonpath", []) + app.get("pythonpath", [])]
            if isinstance(app["start"], dict):
                ports["SECOND_PORT"] = free_port()
                env.update({k: str(v) for k, v in ports.items()})
                command = [sys.executable, app["start"]["python"]]
            else:
                command = [sys.executable, "-m", "uvicorn", "--port", str(ports["PORT"]), *app["start"]]
        if self.libraries:
            python_path.append(str(self.libraries))
        if not real:
            python_path.insert(0, str(SUPPORT / "without"))
        if python_path:
            env["PYTHONPATH"] = os.pathsep.join(python_path)
        self.count += 1
        return Server(command, cwd, env, ports, self.base / f"server{self.count}")

    def url(self, server, app):
        return f"http://127.0.0.1:{server.ports[app.get('port', 'PORT')]}"

    def document(self, server, app):
        """What the app itself serves as its documentation: status and content."""
        address = app.get("openapi_url", "/openapi.json")
        if address is None:
            return None
        response = ask(self.url(server, app) + address)
        return response.status_code, response.json() if response.status_code == 200 else response.text

    def simple_answers(self, server, app):
        """The answers of the GET routes that need nothing, twice: those that change by themselves are left out."""
        if self.outside:
            return {}
        answers = {}
        for path in [r["path"] for r in app["routes"] if r["method"] == "GET" and "{" not in r["path"]
                     and not any(p["required"] for p in r["parameters"])] + ["/no/such/address"]:
            one, two = (answer_of(self.url(server, app) + path) for _ in range(2))
            answers[path] = one if one == two else "changes"
        return answers

    def observe(self, group, server, pages):
        """What each app of a group gives, at the start and after each step."""
        seen = []
        for app in group:
            before = self.document(server, app)
            record = {"documents": [before], "read": [], "answers": None, "page": None}
            page = pages.get(app.get("name")) if pages and not self.outside else pages and next(iter(pages.values()))
            for step in [None] + app.get("then", []):
                if step:
                    status = ask(self.url(server, app) + step["request"][1], step["request"][0]).status_code
                    if status != step["status"]:
                        raise Broken(f"{step['request']} answered {status}")
                if page:
                    answer = ask(page + "/")
                    if answer.status_code != 200 or "text/html" not in answer.headers["content-type"]:
                        raise Broken(f"the page answered {answer.status_code}")
                    answer = ask(page + "/api/app")
                    if answer.status_code != 200:
                        raise Broken(f"/api/app answered {answer.status_code}: {answer.text[:300]}")
                    record["read"].append(json.loads(answer.text))
                record["documents"].append(self.document(server, app))
            record["answers"] = self.simple_answers(server, app)
            seen.append(record)
        return seen

    def run_group(self, group):
        found, routes = [], 0
        server = self.start(group[0], real=False)
        try:
            plain, (plain_code, _), plain_errors = self.observe(group, server.up(), {}), server.stop(), server.err
        finally:
            server.kill()

        server = self.start(group[0], real=True)
        try:
            if self.labels.get("page") == "error":
                try:
                    server.process.wait(LIMIT)
                except subprocess.TimeoutExpired:
                    return ["root is not a folder: expected an error at the call, the app runs"], 0
                if "root" not in server.err or "Error" not in server.err:
                    found.append(f"expected an error about root, got: {last_lines(server.err)}")
                return found, 0
            server.up()
            pages = {}
            for page in server.pages(len(group)):
                pages[ask(page + "/api/app").json()["name"]] = page
            if len(pages) != len(group) or (not self.outside and set(pages) != {a["name"] for a in group}):
                found.append(f"pages: expected {[a.get('name') for a in group]}, got {sorted(pages)}")
                pages = {a.get("name"): next(iter(pages.values())) for a in group}
            real = self.observe(group, server, pages)
            if len(PRINTED.findall(server.out)) != len(group):
                found.append(f"addresses printed: expected {len(group)}, got {len(PRINTED.findall(server.out))}")
            if self.labels.get("message"):
                said = [line for line in (server.out + server.err).splitlines() if "openhood" in line.lower() and not PRINTED.match(line)]
                if len(said) != self.labels["message"]:
                    found.append(f"messages of openhood: expected {self.labels['message']}, got {said}")
            code, seconds = server.stop()
            if code != plain_code:
                found.append(f"stop: expected exit code {plain_code} as without openhood, got {code}: {last_lines(server.err)}")
            if seconds > 5:
                found.append(f"stop: took {seconds:.0f} s")
            if server.err.count("Traceback") > plain_errors.count("Traceback"):
                found.append(f"stderr: a Traceback that is not there without openhood: {last_lines(server.err)}")
        finally:
            server.kill()

        for app, one, two in zip(group, plain, real):
            if app.get("shared"):  # labels of two apps that do not say which one: FastAPI's document of each app does
                paths = one["documents"][0][1]["paths"]
                app["routes"] = [r for r in app["routes"] if (r["method"], r["path"]) not in app["shared"]
                                 or r["method"].lower() in paths.get(r["path"], {})]
                self.placed |= {(r["method"], r["path"]) for r in app["routes"]}
            routes += len(app["routes"])
            if not self.outside and one["documents"][0] and one["documents"][0][0] == 200 and not any("legacy/{anything}" in p for p in one["documents"][0][1]["paths"]):
                fill_from_documentation(app, one["documents"][0][1])
                found += differences_with_fastapi(app, one["documents"][0][1])
            for moment, (a, b) in enumerate(zip(one["documents"], two["documents"])):
                if a != b:
                    when = "before the page is opened" if moment == 0 else "after the page is opened" if moment == 1 else \
                        f"after {' '.join(app['then'][moment - 2]['request'])}, page opened"
                    found.append(f"the app's own documentation, without openhood / with it, {when}: status {a[0]} / {b[0]}" + "; ".join(inside(a[1], b[1])[:5]))
            for path, answer in one["answers"].items():
                if "changes" not in (answer, two["answers"][path]) and answer != two["answers"][path]:
                    found.append(f"GET {path} answers differently: without {str(answer)[:200]}, with {str(two['answers'][path])[:200]}")
            for step, read in enumerate(two["read"]):
                where = f"after {' '.join(app['then'][step - 1]['request'])}: " if step else ""
                expected = app["then"][step - 1]["routes"] if step else app["routes"]
                if self.outside:
                    differences = differences_of_routes(expected, read["routes"])
                    if read.get("problem") not in NOTHING:
                        differences.append(f"problem: expected null, got {show(read['problem'])}")
                    if read.get("project") != self.name:
                        differences.append(f"project: expected {show(self.name)}, got {show(read.get('project'))}")
                else:
                    differences = differences_of_app({"project": self.name, **app}, read) + differences_of_routes(expected, read["routes"])
                served = two["documents"][step + 1]
                if served and served[0] == 200 and without_root_path(served[1], app) != read.get("openapi"):
                    differences.append("openapi, served by the app / given by /api/app:" + "; ".join(inside(without_root_path(served[1], app), read.get("openapi"))[:5]))
                if served and served[0] != 200 and read.get("openapi") not in NOTHING:
                    differences.append(f"openapi: the app serves none, got {show(read['openapi'])}")
                found += [where + d for d in differences]
        return found, routes

    def run(self):
        found, total = [], 0
        try:
            for group in (outside_groups if self.outside else new_groups)(self.labels):
                differences, routes = self.run_group(group)
                found += differences
                total += routes
            if self.outside and len(self.labels["apps"]) > 1:
                found += [f"{r['method']} {r['path']}: in the labels, in no app" for r in self.labels["routes"] if (r["method"], r["path"]) not in self.placed]
        except (Broken, httpx.HTTPError, OSError, ValueError) as error:
            found.append(f"{type(error).__name__}: {error}")
        return found, total


def serve(source):
    """Print the pages of a project, one JSON line, and keep it running until the standard input closes."""
    with tempfile.TemporaryDirectory(prefix="read-", ignore_cleanup_errors=True) as temp:
        project, servers, shown = Project(source, temp), [], []
        try:
            for group in new_groups(project.labels):
                servers.append(project.start(group[0], real=True).up())
                pages = {ask(p + "/api/app").json()["name"]: p for p in servers[-1].pages(len(group))}
                shown += [{"page": pages[app["name"]], "app": app} for app in group]
            print(json.dumps(shown), flush=True)
            sys.stdin.read()
            for server in servers:
                server.stop()
        finally:
            for server in servers:
                server.kill()


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("names", nargs="*", help="folder names of the projects to run; none: all")
    parser.add_argument("--projects", type=Path, default=HERE / "projects")
    parser.add_argument("--jobs", type=int, default=4, help="servers at the same time")
    parser.add_argument("--serve", action="store_true", help="for page_check.cjs: serve one project until the standard input closes")
    options = parser.parse_args()
    if options.serve:
        return serve(options.projects / options.names[0])

    sources = sorted((p.parent for p in options.projects.glob("*/expected.json")), key=lambda p: p.name)
    unknown = set(options.names) - {s.name for s in sources}
    if unknown or not sources:
        sys.exit(f"no such project: {', '.join(sorted(unknown)) or 'no project at all'}")
    if options.names:
        sources = [s for s in sources if s.name in options.names]

    print(f"FastAPI {fastapi.__version__}")
    skipped = [s for s in sources if too_old_for(s)]
    for source in skipped:
        print(f"skip  {source.name}: needs FastAPI {too_old_for(source)}")
    sources = [s for s in sources if s not in skipped]

    wrong, total, started = 0, 0, time.monotonic()
    with tempfile.TemporaryDirectory(prefix="read-", ignore_cleanup_errors=True) as temp, ThreadPoolExecutor(options.jobs) as pool:
        for source, (found, routes) in zip(sources, pool.map(lambda source: Project(source, temp).run(), sources)):
            print(f"{'WRONG' if found else 'ok   '} {source.name} ({routes} routes)")
            for line in found:
                print(f"        {line}")
            wrong += bool(found)
            total += routes
            sys.stdout.flush()
    print(f"{len(sources) - wrong} of {len(sources)} projects read correctly, {len(skipped)} skipped, {total} routes, {time.monotonic() - started:.0f} s")
    sys.exit(1 if wrong else 0)


if __name__ == "__main__":
    main()
