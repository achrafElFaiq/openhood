"""Prove that run_projects.py can fail: change one label (or one behaviour) in a copy of a project, and see it go red.

    python check_runner.py        exit code 0 when every change is seen
"""
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
CARD, COURSES, OLD = "64_full_card", "90_course_site", "01_single_file"


def app(field, value):
    return lambda labels: labels["apps"][0].__setitem__(field, value)


def route(field, value, number=0):
    return lambda labels: labels["apps"][0]["routes"][number].__setitem__(field, value)


def parameter(field, value):
    return lambda labels: labels["apps"][0]["routes"][0]["parameters"][0].__setitem__(field, value)


def remove_route(labels):
    labels["apps"][0]["routes"].pop()


def add_route(labels):
    labels["apps"][0]["routes"].append({**labels["apps"][0]["routes"][0], "path": "/not/there"})


def twice(labels):
    labels["apps"][0]["routes"].append(labels["apps"][0]["routes"][0])


def remove_parameter(labels):
    labels["apps"][0]["routes"][0]["parameters"].pop()


def old_handler(labels):
    labels["routes"][0]["handler"] = "elsewhere.py:" + labels["routes"][0]["handler"].partition(":")[2]


def old_function(labels):
    labels["routes"][0]["handler"] = labels["routes"][0]["handler"] + "x"


def old_path(labels):
    labels["routes"][0]["path"] += "x"


# (project, what is changed, the change, a text that must be in the output)
LABELS = [(CARD, f, app(f, v), f"{f}: expected") for f, v in (
    ("project", "x"), ("name", "x"), ("version", "0"), ("summary", "x"), ("description", "x"), ("tags", []), ("problem", "x"))]
LABELS += [(COURSES, f, route(f, v), f"{t}") for f, v, t in (
    ("method", "GET", "expected, missing"), ("path", "/x", "expected, missing"), ("function", "x", "function: expected"),
    ("file", "x.py", "file: expected"), ("line", 1, "line: expected"), ("summary", "x", "summary: expected"),
    ("description", "x", "description: expected"), ("tags", ["x"], "tags: expected"), ("deprecated", True, "deprecated: expected"),
    ("in_schema", False, "in_schema: expected"), ("openapi_extra", {"x": 1}, "openapi_extra: expected"),
    ("parameters_known", False, "parameters_known: expected"))]
LABELS += [(COURSES, "parameter " + f, parameter(f, v), t) for f, v, t in (
    ("in", "query", "expected, missing"), ("name", "x", "expected, missing"), ("type", "str", "type: expected"),
    ("required", False, "required: expected"), ("default", "1", "default: expected"), ("media_type", "text/plain", "media_type: expected"))]
LABELS += [(COURSES, "a route less", remove_route, "not expected"), (COURSES, "a route more", add_route, "expected, missing"),
           (COURSES, "a route twice", twice, "expected, missing"), (COURSES, "a parameter less", remove_parameter, "not expected"),
           (OLD, "old label: file", old_handler, "file: expected"), (OLD, "old label: function", old_function, "function: expected"),
           (OLD, "old label: path", old_path, "expected, missing")]

REAL = "\nimport openhood as _package\nif hasattr(_package, '__path__'):\n"  # true with the package, false with the stand-in
CODE = [("a document changed", "    app.title = 'changed'\n", "own documentation"),
        ("an answer changed", "    root.__code__ = (lambda: {'changed': 1}).__code__\n", "answers differently"),
        ("an error at the stop", "    def fail(): raise RuntimeError('stop')\n    app.router.on_shutdown.append(fail)\n", "stop"),
        ("a page that does not answer", "    print('[openhood] http://127.0.0.1:1', flush=True)\n", "ConnectError")]


def run(folder):
    return subprocess.run([sys.executable, HERE / "run_projects.py", "--projects", folder], capture_output=True, text=True, encoding="utf-8")


def main():
    missed = 0
    cases = [(p, what, change, None, text) for p, what, change, text in LABELS]
    cases += [("65_nothing_given", what, None, code, text) for what, code, text in CODE]
    for name in (CARD, COURSES, "65_nothing_given", OLD):
        with tempfile.TemporaryDirectory() as temp:
            shutil.copytree(HERE / "projects" / name, Path(temp) / name)
            green = run(Path(temp)).returncode == 0
            print(f"{'green' if green else 'NOT GREEN'}  {name} as it is")
            missed += not green
    for name, what, change, code, text in cases:
        with tempfile.TemporaryDirectory() as temp:
            copy = Path(temp) / name
            shutil.copytree(HERE / "projects" / name, copy)
            if change:
                labels = json.loads((copy / "expected.json").read_text("utf-8"))
                change(labels)
                (copy / "expected.json").write_text(json.dumps(labels), "utf-8")
            else:
                with open(copy / "main.py", "a", encoding="utf-8") as main_file:
                    main_file.write(REAL + code)
            result = run(Path(temp))
            seen = result.returncode == 1 and text in result.stdout
            missed += not seen
            print(f"{'red' if seen else 'NOT SEEN'}  {name}: {what}" + ("" if seen else "\n" + result.stdout + result.stderr))
    print("every change is seen" if not missed else f"{missed} not seen")
    sys.exit(1 if missed else 0)


if __name__ == "__main__":
    main()
