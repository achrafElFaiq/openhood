"""Stories 3, 13, 14: strange requests next to each other, repeated names, and the same process started again after a trouble."""
import json

from client import get
from compare import different, field_problems, id_problems, list_problems, order_problems
from framework import check, locked, run_script, test
from server import wait_for
from shapes import input_of
from test_round_trip import shapes_app
from trouble import said_at_the_stop

MANY = ["/value/surrogate", "/error/surrogate", "/value/null", "/error/null", "/status/0", "/status/1000", "/refuse/99", f"/status/{2**70}", f"/refuse/{2**70}",
        "/value/endless_integer", "/error/speechless", "/error/huge_message", "/error/no_message", "/error/group", "/error/emoji_name", "/value/circle",
        "/value/nan", "/value/long_text", "/value/unprintable", "/answer/not_a_type", "/answer/text_that_is_not", "/answer/json_surrogate", "/answer/empty_json",
        "/calls/2000", "/down/300", "/down/100000", "/names/4", "/normal/seven", "/normal/7"]


def essential(saved):
    """What must be the same each time that a request is sent. How deep an endless recursion goes is not."""
    run, names = saved["run"], ("step", "parent_step", "qualname", "file", "line", "input", "output", "error_no")
    return {"run": {name: run[name] for name in ("method", "route", "path", "status", "input", "output", "output_type", "output_size")},
            "calls": [] if run["path"] == "/down/100000" else [{name: call[name] for name in names} for call in saved["calls"]],
            "errors": [] if run["path"] == "/down/100000" else [{name: error[name] for name in ("no", "exception", "message", "raised_step", "caught_step", "escaped")} for error in saved["errors"]]}


@test()
def story_13_unusual_requests_side_by_side_are_saved_as_when_they_are_alone(bench):
    """Each one alone, then all in one group: the file is locked while they come. Twice, in two orders."""
    server = bench.server("07_strange").start()
    alone = {}
    for count, path in enumerate(MANY, 1):
        get(server.port, path)
        saved = server.dashboard.saved(server.dashboard.wait_for(count)[0]["id"])
        alone[path] = essential(saved)
    for turn, group in enumerate((MANY, MANY[::-1]), 1):
        with locked(server.data):
            for path in group:
                get(server.port, path)
        count = (turn + 1) * len(MANY)
        newest = server.dashboard.wait_for(count)[:len(MANY)]
        check(different("the list, newest first", group[::-1], [request["path"] for request in newest]), different("lost", 0, server.dashboard.state()["lost"]))
        for request in newest:
            check(field_problems(alone[request["path"]], essential(server.dashboard.saved(request["id"]))))


@test()
def story_13_an_unusual_request_among_good_ones_during_a_trouble(bench):
    """After each unusual request, the good ones that wait with it are saved too, also when the trouble ends with the stop."""
    server = bench.server("07_strange").start()
    get(server.port, "/normal/0")
    server.dashboard.wait_for(1)
    sent = ["/normal/0"]
    with locked(server.data):
        for turn, odd in enumerate(("/error/surrogate", f"/status/{2**70}", "/refuse/0", "/down/100000")):
            group = [f"/normal/{100 * turn + n}" for n in range(1, 21)] + [odd] + [f"/normal/{100 * turn + n}" for n in range(21, 41)]
            for path in group:
                get(server.port, path)
            sent += group
    listed = server.dashboard.wait_for(len(sent))
    check(list_problems(sent, listed), order_problems(sent, listed), different("lost", 0, server.dashboard.state()["lost"]))
    server.stop()
    check(order_problems(sent, server.start().dashboard.requests()))


@test()
def story_3_every_value_of_a_repeated_query_is_kept(bench):
    """How they are written is free: each value must be in the input that is shown for its name."""
    server, _ = shapes_app(bench)
    for count, query in enumerate(("q=first&q=second", "q=first&tag=other&q=second&q=third", "q=&q=second", "zz=first&zz=second"), 1):
        get(server.port, f"/search?{query}")
        shown = input_of(server.dashboard.saved(server.dashboard.wait_for(count)[0]["id"]))["query"]
        for name, value in (pair.split("=") for pair in query.split("&")):
            if value not in json.dumps(shown.get(name)):
                raise AssertionError(f"?{query}: expected {name} to hold {value!r}, got {shown}")


@test()
def story_14_again_after_a_folder_that_could_not_be_used(bench):
    """0 to 9 are sent before the trouble, 10 to 19 during it, 20 to 29 after. Those of the trouble are listed, or counted at the stop.
    The others are listed."""
    script = bench.server("10_started_twice", script="again_after_a_trouble.py")
    run_script(script)
    said, lines = said_at_the_stop(script)
    server = bench.server("10_started_twice").start()
    get(server.port, "/add/100")  # once it is listed, what the start had to write is written too
    wait_for(lambda: any(request["path"] == "/add/100" for request in server.dashboard.state()["runs"]))
    listed = [request for request in server.dashboard.requests() if request["path"] != "/add/100"]
    outside = [f"/add/{n}" for n in (*range(10), *range(20, 30))]
    problems = list_problems(outside, [request for request in listed if request["path"] in outside]) + id_problems(listed) \
        + list_problems({request["path"] for request in listed}, listed) \
        + ([] if len(listed) + said >= 30 else [f"expected 30 requests listed or counted, got {len(listed)} listed"])
    check(problems + ([f"the terminal said {lines}"] if problems else []))
