"""Story 3: a request says the functions of the day it was sent, also when the code changed since, or when names are the same."""
import json
import shutil

from client import flood, get
from compare import different, field_problems, list_problems, note_problems, structure_problems
from framework import check, test
from server import PROJECTS

CALL = ("step", "parent_step", "qualname", "file", "input", "output", "error_no")
VERSIONS = PROJECTS / "11_changed"
# by hand: function, input, output, exception
BEFORE = [("both", "7", "['first 7', 'second 7']", None), ("first", "7", "'first 7'", None), ("second", "7", "'second 7'", None)]
BEFORE_FAILS = [("fails", "7", "'caught'", None), ("forgotten", "7", None, "LookupError")]
AFTER = [("both_of_them", "8", "['new first 8', 'new second 8!']", None), ("helper", "8", "'new first 8'", None), ("first", "8", "'new first 8'", None),
         ("second", "8", "'new second 8!'", None)]


def code(bench, version):
    """The app of a folder made for this test, with the code of one version."""
    project = bench.folder / "project"
    project.mkdir(exist_ok=True)
    shutil.copy(VERSIONS / f"{version}.py", project / "app.py")
    return project


def calls_problems(expected, saved):
    errors = {error["no"]: error["exception"] for error in saved["errors"]}
    calls = [(call["qualname"], call["input"][0]["value"], call["output"], errors.get(call["error_no"])) for call in saved["calls"]]
    return different(f"calls of {saved['run']['path']}", expected, calls) + structure_problems(saved)


def line_problems(version, saved):
    """The line of each call is the one of its function in that version, or of its decorator. 0: the function is not in it."""
    lines = (VERSIONS / f"{version}.py").read_text().splitlines()
    return [f"{call['qualname']}: expected its line in {version}.py, got line {call['line']}" for call in saved["calls"]
            if (f"def {call['qualname']}(" not in " ".join(lines[call["line"] - 1:call["line"] + 1]) if call["line"]
                else any(f"def {call['qualname']}(" in line for line in lines))]


def by_path(dashboard):
    return {saved["run"]["path"]: saved for saved in dashboard.everything()}


@test()
def story_3_old_and_new_requests_when_the_code_changed(bench):
    server = bench.server(code(bench, "before")).start()
    flood(server.port, ["/both/7", "/fails/7"], 1)
    server.dashboard.wait_for(2)
    server.stop()
    code(bench, "after")
    server.start()
    flood(server.port, ["/both/8"], 1)
    listed = server.dashboard.wait_for(3)
    check(list_problems(["/both/7", "/fails/7", "/both/8"], listed))
    saved = by_path(server.dashboard)
    check(calls_problems(BEFORE, saved["/both/7"]), calls_problems(BEFORE_FAILS, saved["/fails/7"]), calls_problems(AFTER, saved["/both/8"]))


@test()
def story_3_a_call_says_where_its_function_is_now(bench):
    """The dashboard opens the code of today at this line."""
    server = bench.server(code(bench, "before")).start()
    flood(server.port, ["/both/7", "/fails/7"], 1)
    server.dashboard.wait_for(2)
    saved = by_path(server.dashboard)
    check(line_problems("before", saved["/both/7"]), line_problems("before", saved["/fails/7"]))
    server.stop()
    code(bench, "after")
    server.start()
    flood(server.port, ["/both/8"], 1)
    server.dashboard.wait_for(3)
    saved = by_path(server.dashboard)
    check(line_problems("after", saved["/both/8"]), line_problems("after", saved["/both/7"]), line_problems("after", saved["/fails/7"]))


@test()
def story_3_the_old_requests_do_not_change_when_the_code_goes_and_comes_back(bench):
    server, sent, first_reading = bench.server(code(bench, "before")), [], {}
    for turn, version in enumerate(("before", "after", "before", "after")):
        code(bench, version)
        server.start()
        flood(server.port, new := [f"/both/{turn}", f"/fails/{turn}"], 1)
        sent += new
        check(list_problems(sent, server.dashboard.wait_for(len(sent))))
        now = by_path(server.dashboard)
        for path, old in first_reading.items():
            check(different(f"number of calls of {path}", len(old["calls"]), len(now[path]["calls"])), field_problems(old["run"], now[path]["run"]),
                  *[field_problems({name: before[name] for name in CALL}, after) for before, after in zip(old["calls"], now[path]["calls"])])
        first_reading |= {path: now[path] for path in new}
        server.stop()


@test()
def story_3_functions_with_the_same_name(bench):
    """The app writes down the line of each function that ran."""
    notebook = bench.folder / "notebook"
    server = bench.server("12_same_names", env={"NOTEBOOK": str(notebook)}).start()
    for start in range(2):
        notebook.write_text("")
        get(server.port, f"/same/{start + 2}")
        saved = server.dashboard.saved(server.dashboard.wait_for(start + 1)[0]["id"])
        notes = [json.loads(line) for line in notebook.read_text().splitlines()]
        check(different("number of notes", 13, len(notes)), different("number of calls", 15, len(saved["calls"])),
              note_problems(notes, saved), structure_problems(saved))
        server.stop()
        server.start()
    check(note_problems(notes, server.dashboard.saved(saved["run"]["id"])))
