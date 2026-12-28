"""Stories 1, 2, 3: a request is listed once, holds what the app saw, and is the same live, saved, and after a restart."""
import json
import socket
import threading
import time

from client import get, talk
from compare import (copy_problems, different, field_problems, live_problems, list_problems, note_problems, order_problems,
                     structure_problems, text_problems)
from framework import check, test
from server import wait_for
from shapes import SHAPES, expected_fields, input_of


class Notebook:
    """What the app wrote down since the last reading."""

    def __init__(self, bench):
        self.path, self.read = bench.folder / "notebook", 0
        self.env = {"NOTEBOOK": str(self.path), "GATE": str(bench.folder / "gate")}

    def new_notes(self):
        lines = self.path.read_text().splitlines() if self.path.exists() else []
        new, self.read = lines[self.read:], len(lines)
        return [json.loads(line) for line in new]


def shapes_app(bench):
    notebook = Notebook(bench)
    return bench.server("01_shapes", env=notebook.env).start(), notebook


def send(server, shape):
    return get(server.port, shape.url, shape.method, shape.body or None, dict(shape.headers))


def named(name, problems):
    return [f"{name}: {problem}" for problem in problems]


@test()
def story_1_a_request_is_listed_once_with_its_fields(bench):
    server, _ = shapes_app(bench)
    before = time.time()
    get(server.port, "/books/3?copies=2")
    after = time.time()
    [*listed] = server.dashboard.wait_for(1)
    seen = time.time()
    check(list_problems(["/books/3"], listed))
    run = server.dashboard.saved(listed[0]["id"])["run"]
    check(field_problems({"method": "GET", "route": "/books/{id}", "path": "/books/3", "status": 200, "source": "http", "stopped": 0,
                          "dropped": 0, "output_type": "application/json", "output_size": 18}, run),
          text_problems("output", '{"id": 3, "price": 8}', run["output"]),
          [] if before - 0.05 <= run["started_at"] / 1e6 <= after else [f"started_at: expected between {before} and {after}, got {run['started_at']}"],
          [] if 0 < run["duration_us"] <= (seen - before) * 1e6 else [f"duration_us: expected at most {(seen - before) * 1e6}, got {run['duration_us']}"])


@test()
def story_3_every_shape_is_saved_as_the_app_saw_it(bench):
    server, notebook = shapes_app(bench)
    problems = []
    for count, (name, shape) in enumerate(SHAPES.items(), 1):
        answer = send(server, shape)
        saved = server.dashboard.saved(server.dashboard.wait_for(count)[0]["id"])
        found = different("status of the answer", shape.status, answer.status) + field_problems(expected_fields(shape, answer), saved["run"])
        found += structure_problems(saved) + note_problems(notebook.new_notes(), saved) + different("number of calls", shape.calls, len(saved["calls"]))
        if shape.input is not None:
            found += different("input", shape.input, input_of(saved))
        if "output_size" in expected_fields(shape, answer):
            found += text_problems("output", answer.body.decode(), saved["run"]["output"])
        problems += named(name, found)
    check(problems)


@test()
def story_3_what_is_followed_live_is_what_is_saved(bench):
    server, notebook = shapes_app(bench)
    problems = []
    for count, (name, shape) in enumerate(SHAPES.items(), 1):
        events = server.dashboard.send(shape.route, shape.path, shape.method, shape.query, shape.headers, shape.body)
        saved = server.dashboard.saved(server.dashboard.wait_for(count)[0]["id"])
        found = field_problems(expected_fields(shape, source="dashboard"), saved["run"]) + live_problems(events, saved)
        problems += named(name, found + structure_problems(saved) + note_problems(notebook.new_notes(), saved))
    check(problems)


@test()
def story_2_everything_is_the_same_after_two_restarts(bench):
    server, _ = shapes_app(bench)
    for shape in SHAPES.values():
        send(server, shape)
    get(server.port, f"/service/{server.port}")
    talk(server.port, "/chat", ["ada", "🙂"])
    count = len(SHAPES) + 2
    server.dashboard.wait_for(count)
    before, known = server.dashboard.everything(), server.dashboard.ask("/api/known")
    for _ in range(2):
        server.stop()
        server.start()
        check(different("number of requests", count, len(before)), copy_problems(before, server.dashboard.everything()),
              different("known", known, server.dashboard.ask("/api/known")))


@test()
def story_3_errors_say_where_they_were_raised_and_caught(bench):
    server, _ = shapes_app(bench)
    problems = []
    for count, (path, caught_by, escaped) in enumerate([("/crash", None, 1), ("/forgiven", "forgive", 0)], 1):
        get(server.port, path)
        saved = server.dashboard.saved(server.dashboard.wait_for(count)[0]["id"])
        names = {call["step"]: call["qualname"] for call in saved["calls"]}
        check(different(f"{path}: number of errors", 1, len(saved["errors"])))
        [error] = saved["errors"]
        problems += named(path, different("exception", "ValueError", error["exception"]) + different("raised by", "refuse", names.get(error["raised_step"]))
                          + different("caught by", caught_by, names.get(error["caught_step"])) + different("escaped", escaped, error["escaped"]))
    check(problems)


@test()
def story_3_outside_calls_are_counted(bench):
    server, _ = shapes_app(bench)
    get(server.port, f"/service/{server.port}")
    saved = server.dashboard.saved(server.dashboard.wait_for(1)[0]["id"])
    given = {call["step"]: {value["name"]: value["value"] for value in call["input"]} for call in saved["calls"]}
    found = sorted((given[call["step"]].get("times"), call["port"], call["times"]) for call in saved["external"])
    check(different("outside calls (times asked, port, times)", [("1", server.port, 1), ("3", server.port, 3)], found), structure_problems(saved))


@test()
def story_3_a_websocket_is_saved_when_it_ends(bench):
    server, notebook = shapes_app(bench)
    talk(server.port, "/chat", ["ada", "bob"])
    listed = server.dashboard.wait_for(1)
    check(list_problems(["/chat"], listed))
    saved = server.dashboard.saved(listed[0]["id"])
    check(field_problems({"route": "/chat", "status": 101, "source": "http"}, saved["run"]), structure_problems(saved),
          note_problems(notebook.new_notes(), saved), different("number of calls", 3, len(saved["calls"])))


@test()
def story_1_a_request_whose_client_left_is_saved(bench):
    server, _ = shapes_app(bench)
    leave_in_the_middle(server.port, "/endless")
    get(server.port, "/shop")
    listed = server.dashboard.wait_for(2)
    check(list_problems(["/endless", "/shop"], listed))
    check(*[structure_problems(saved) for saved in server.dashboard.everything()])


@test()
def story_3_a_failure_after_the_beginning_of_the_answer_is_saved(bench):
    server, notebook = shapes_app(bench)
    problems = []
    for count, (method, path) in enumerate([("POST", "/late_failure"), ("GET", "/broken_stream")], 1):
        get(server.port, path, method)
        saved = server.dashboard.saved(server.dashboard.wait_for(count)[0]["id"])
        problems += named(path, field_problems({"path": path, "status": 200}, saved["run"]) + structure_problems(saved) + note_problems(notebook.new_notes(), saved))
    check(problems)


def leave_in_the_middle(port, path):
    with socket.create_connection(("127.0.0.1", port), timeout=120) as client:
        client.sendall(f"GET {path} HTTP/1.1\r\nHost: here\r\n\r\n".encode())
        received = b""
        while b"tick" not in received:
            received += client.recv(1000)


@test()
def story_1_the_list_follows_the_order_in_which_requests_ended(bench):
    server, notebook = shapes_app(bench)
    slow = threading.Thread(target=get, args=(server.port, "/wait"))
    slow.start()
    for path in ("/books/1", "/books/2", "/books/3"):
        get(server.port, path)
    server.dashboard.wait_for(3)
    (bench.folder / "gate").touch()
    slow.join()
    check(order_problems(["/books/1", "/books/2", "/books/3", "/wait"], server.dashboard.wait_for(4)))


@test()
def story_1_the_pages_of_the_list_fit_together(bench):
    server, _ = shapes_app(bench)
    paths = [f"/books/{n}" for n in range(230)]
    for path in paths:
        get(server.port, path)
    dashboard = server.dashboard
    listed = dashboard.wait_for(230)
    check(order_problems(paths, listed))
    ids = [request["id"] for request in listed]
    first, before, after = (dashboard.ask(f"/api/runs{which}") for which in ("", f"?before={ids[99]}", f"?after={ids[10]}"))
    check(different("total", 230, first["total"]), different("first page", ids[:100], [r["id"] for r in first["runs"]]),
          different("?before", ids[100:200], [r["id"] for r in before["runs"]]), different("?after", sorted(ids[:10]), sorted(r["id"] for r in after["runs"])))
    unknown = get(dashboard.port, f"/api/saved?id={ids[0] + 1000}")
    check(different("status of an unknown id", 404, unknown.status))


@test()
def story_1_what_matches_no_route_is_not_listed(bench):
    server, _ = shapes_app(bench)
    for path in ("/nowhere", "/docs", "/openapi.json", "/books/1"):
        get(server.port, path)
    wait_for(lambda: server.dashboard.state()["total"] >= 1)
    server.stop()  # everything that waited is written
    check(list_problems(["/books/1"], server.start().dashboard.requests()))
