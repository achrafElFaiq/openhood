"""Which functions are learned, how they keep their identity, and what is called new."""
import sqlite3
from concurrent.futures import ThreadPoolExecutor

import pytest

from conftest import NO_OPENHOOD, Server, clean_env, wait_for, write

START = """
from fastapi import FastAPI
from openhood import openhood

app = FastAPI()
openhood(app, port=PORT)
"""

SIMPLE = START + """
def helper(n):
    return n * 2

@app.get("/go")
def go():
    return {"value": helper(2)}
"""

PLAIN_ROUTE = START + """
import tools

@app.get("/go")
def go():
    return {"value": tools.work()}
"""

WORK = """
def work():
    return 1
"""


# --- helpers ---------------------------------------------------------------------------------------

def start(serve, folder, *args, **env):
    """A server that is up, and whose dashboard answers."""
    return serve(folder, *args, **env).up().ready()


def ask(server, path):
    """The JSON of the newest dashboard of this server."""
    address = server.dashboards()[-1]
    return wait_for(lambda: server._ask(address, path), f"GET {path} to answer 200").json()


def visit(server, path):
    """Make one request, wait until it is saved, and return the saved run with its calls."""
    before = ask(server, "/api/runs")["total"]
    server.get(path)
    wait_for(lambda: ask(server, "/api/runs")["total"] > before, f"the run of {path}", limit=8)
    return ask(server, f"/api/saved?id={ask(server, '/api/runs')['runs'][0]['id']}")


def ran(run):
    """The names of the functions of a saved run."""
    return {call["qualname"] for call in run["calls"]}


def known(server, name):
    """The functions of the Map with this name."""
    return [f for f in ask(server, "/api/known")["functions"] if f["qualname"] == name]


def known_names(server):
    return sorted(f["qualname"] for f in ask(server, "/api/known")["functions"])


def is_old(server, caller, callee):
    """The `old` mark of the one call from caller to callee on the Map."""
    answer = ask(server, "/api/known")
    ids = {f["qualname"]: f["id"] for f in answer["functions"]}
    found = [c for c in answer["calls"] if c["a"] == ids[caller] and c["b"] == ids[callee]]
    assert len(found) == 1
    return bool(found[0]["old"])


def line_of(folder, file, text):
    """The number of the line that starts with this text."""
    lines = (folder / file).read_text(encoding="utf-8").splitlines()
    return next(number for number, line in enumerate(lines, 1) if line.strip().startswith(text))


def edit(folder, file, old, new):
    path = folder / file
    source = path.read_text(encoding="utf-8")
    assert old in source
    path.write_text(source.replace(old, new), encoding="utf-8")


def functions_in_database(data):
    """How many functions the SQLite files hold."""
    count = 0
    for file in data.rglob("runs.db"):
        with sqlite3.connect(file) as base:
            count += base.execute("SELECT count(*) FROM function").fetchone()[0]
    return count


@pytest.fixture(scope="module")
def shared(tmp_path_factory):
    """shared(files, **env): one server used by several tests. shared(None, again=server) starts it again."""
    started = []

    def begin(files, again=None, **env):
        folder = again.folder if again else tmp_path_factory.mktemp("shared") / "shop"
        if files:
            write(folder, {"requirements.txt": "", **files})
        logs = folder.parent / f"server{len(started)}"
        server = Server(folder, clean_env(folder.parent / "saved", **env), logs)
        server.folder = folder
        started.append(server)
        return server.up()

    yield begin
    for server in started:
        server.kill()


# --- 1. what belongs to the project ----------------------------------------------------------------

SEVERAL_FOLDERS = START + """
import importlib, sys

@app.get("/go")
def go(folder: str, module: str):
    sys.path.insert(0, folder)
    return importlib.import_module(module).work()
"""


@pytest.fixture(scope="module")
def folders(shared):
    """One project with many folders, each holding a module with a function work()."""
    places = LIBRARIES + ORDINARY
    files = {f"{place}/module{n}.py": WORK for n, place in enumerate(places)}
    return shared({"main.py": SEVERAL_FOLDERS, "py stuff/pyvenv.cfg": "", **files}).ready()


LIBRARIES = ["site-packages", "lib/dist-packages", "node_modules/pack", ".hidden", "deep/.cache/inner",
             "py stuff/lib"]
ORDINARY = ["venv", "env", "lib", "build", "my-site-packages", "vendor"]


@pytest.mark.parametrize("place", LIBRARIES)
def test_a_library_folder_inside_the_project_is_not_recorded(folders, place):
    """Tries to get a library recorded because its folder, or its virtual environment, is inside the project."""
    module = f"module{(LIBRARIES + ORDINARY).index(place)}"
    assert ran(visit(folders, f"/go?folder={place}&module={module}")) == {"go"}


@pytest.mark.parametrize("place", ORDINARY)
def test_an_ordinary_folder_that_looks_like_a_library_is_recorded(folders, place):
    """Tries to lose project code because its folder has a name often used by libraries."""
    module = f"module{(LIBRARIES + ORDINARY).index(place)}"
    assert ran(visit(folders, f"/go?folder={place}&module={module}")) == {"go", "work"}


@pytest.mark.parametrize("marker", ["pyproject.toml", ".git/HEAD", "setup.py", "requirements.txt"])
def test_the_project_is_the_folder_that_holds_a_marker(tmp_path, serve, marker):
    """Tries to lose the functions next to the app's folder, in the same project."""
    main = PLAIN_ROUTE.replace("import tools", "import sys; sys.path.insert(0, '..'); import tools")
    folder = write(tmp_path / "shop", {marker: "", "api/main.py": main, "tools.py": WORK})
    assert ran(visit(start(serve, folder / "api"), "/go")) == {"go", "work"}


def test_the_closest_marker_wins(tmp_path, serve):
    """Tries to get a neighbour project recorded, in a repository that holds several."""
    main = PLAIN_ROUTE.replace("import tools", "import sys; sys.path.insert(0, '../other'); import tools")
    folder = write(tmp_path / "mono", {"pyproject.toml": "", "api/requirements.txt": "",
                                       "api/main.py": main, "other/tools.py": WORK})
    assert ran(visit(start(serve, folder / "api"), "/go")) == {"go"}


def test_root_replaces_the_guessed_folder(tmp_path, serve):
    """Tries to have `root` ignored because a closer folder holds a marker."""
    main = PLAIN_ROUTE.replace("import tools", "import sys; sys.path.insert(0, '../other'); import tools")
    main = main.replace("port=PORT", "port=PORT, root='..'")
    folder = write(tmp_path / "mono", {"api/requirements.txt": "", "api/main.py": main, "other/tools.py": WORK})
    assert ran(visit(start(serve, folder / "api"), "/go")) == {"go", "work"}


def test_a_src_layout_with_relative_imports(tmp_path, serve):
    """Tries to confuse files of the same name in packages that import each other relatively."""
    folder = write(tmp_path / "shop", {
        "pyproject.toml": "",
        "src/shop/__init__.py": "",
        "src/shop/main.py": START + """
from .users import tools as users
from .orders import tools as orders

@app.get("/go")
def go():
    return users.work() + orders.work()
""",
        "src/shop/users/__init__.py": "", "src/shop/users/tools.py": WORK,
        "src/shop/orders/__init__.py": "", "src/shop/orders/tools.py": WORK})
    server = start(serve, folder, "--app-dir", "src", "shop.main:app")
    visit(server, "/go")
    assert sorted(f["file"] for f in known(server, "work")) == [
        "src/shop/orders/tools.py", "src/shop/users/tools.py"]


# --- 2. however the file is reached ----------------------------------------------------------------

LATE = START + """
import importlib

@app.get("/go/{name}")
def go(name: str):
    return importlib.import_module(name).work()
"""


def test_a_module_imported_inside_a_route(tmp_path, serve):
    """Tries to lose a function whose module is imported by the request itself."""
    folder = write(tmp_path / "shop", {"requirements.txt": "", "main.py": LATE, "tools.py": WORK})
    assert ran(visit(start(serve, folder), "/go/tools")) == {"go", "work"}


def test_a_file_created_after_the_start(tmp_path, serve):
    """Tries to lose a function whose file did not exist when the server started."""
    folder = write(tmp_path / "shop", {"requirements.txt": "", "main.py": LATE})
    server = start(serve, folder)
    write(folder, {"plugin.py": WORK})
    assert ran(visit(server, "/go/plugin")) == {"go", "work"}
    assert len(known(server, "work")) == 1


def test_a_project_opened_through_a_symbolic_link(tmp_path, serve):
    """Tries to lose the functions, or to have them twice, by starting from the link then from the folder."""
    folder = write(tmp_path / "real", {"requirements.txt": "", "main.py": SIMPLE})
    link = tmp_path / "link"
    link.symlink_to(folder, target_is_directory=True)
    first = start(serve, link, "--app-dir", str(link), "main:app")
    assert ran(visit(first, "/go")) == {"go", "helper"}
    first.stop()
    second = start(serve, folder)
    visit(second, "/go")
    assert [f["runs"] for f in known(second, "helper")] == [2]


def test_a_module_reached_by_a_link_inside_the_project(tmp_path, serve):
    """Tries to have one function twice, by importing its file under its name and under a link's name."""
    folder = write(tmp_path / "shop", {"requirements.txt": "", "main.py": LATE, "tools.py": WORK})
    (folder / "alias.py").symlink_to(folder / "tools.py")
    server = start(serve, folder)
    assert ran(visit(server, "/go/tools")) == {"go", "work"}
    assert ran(visit(server, "/go/alias")) == {"go", "work"}


def test_a_path_with_spaces_and_accents(tmp_path, serve):
    """Tries to lose functions with a path, a file and a function name that are not plain ASCII."""
    main = PLAIN_ROUTE.replace("import tools", "import outils_é as tools").replace("work()", "calculé()")
    folder = write(tmp_path / "Mes projets été 日本", {
        "requirements.txt": "", "main.py": main, "outils_é.py": WORK.replace("work", "calculé")})
    assert ran(visit(start(serve, folder), "/go")) == {"go", "calculé"}


def test_an_app_that_changes_its_working_folder(tmp_path, serve):
    """Tries to lose functions with an app that calls os.chdir when it starts."""
    main = PLAIN_ROUTE + "\nimport os\nos.chdir('/')\n"
    folder = write(tmp_path / "shop", {"requirements.txt": "", "main.py": main, "tools.py": WORK})
    assert ran(visit(start(serve, folder), "/go")) == {"go", "work"}


def test_code_made_by_exec_and_eval_is_ignored(tmp_path, serve):
    """Tries to cause an error with functions that have no file at all."""
    folder = write(tmp_path / "shop", {"requirements.txt": "", "main.py": START + """
space = {}
exec("def made(): return 1", space)
double = eval("lambda n: n * 2")

@app.get("/go")
def go():
    return [space["made"](), double(2)]
"""})
    server = start(serve, folder)
    assert server.get("/go").json() == [1, 4]
    assert ran(visit(server, "/go")) == {"go"}
    assert known_names(server) == ["go"]


def test_code_with_the_name_of_a_file_that_does_not_exist_is_ignored(tmp_path, serve):
    """Tries to get generated code recorded because its file name is inside the project."""
    folder = write(tmp_path / "shop", {"requirements.txt": "", "main.py": START + """
from pathlib import Path

space = {}
ghost = str(Path(__file__).parent / "ghost.py")
exec(compile("def haunted(): return 1", ghost, "exec"), space)

@app.get("/go")
def go():
    return space["haunted"]()
"""})
    assert ran(visit(start(serve, folder), "/go")) == {"go"}


def test_a_file_that_starts_with_a_byte_order_mark(tmp_path, serve):
    """Tries to lose the line of a function in a file saved with a BOM, as some Windows editors do."""
    folder = write(tmp_path / "shop", {"requirements.txt": "", "main.py": PLAIN_ROUTE,
                                       "tools.py": "\ufeffx = 1\n" + WORK})
    server = start(serve, folder)
    assert ran(visit(server, "/go")) == {"go", "work"}
    assert [f["line"] for f in known(server, "work")] == [line_of(folder, "tools.py", "def work")]


# --- 3. nothing before it runs ---------------------------------------------------------------------

def test_nothing_is_stored_without_a_request(tmp_path, serve, data):
    """Tries to find functions in the database after a start with no request."""
    folder = write(tmp_path / "shop", {"requirements.txt": "", "main.py": SIMPLE})
    server = start(serve, folder)
    assert ask(server, "/api/known")["functions"] == []
    server.stop()
    assert functions_in_database(data) == 0


def test_a_file_that_never_ran_is_not_stored(tmp_path, serve, data):
    """Tries to find a function of an imported file that no request has used."""
    folder = write(tmp_path / "shop", {"requirements.txt": "", "main.py": SIMPLE + "\nimport tools\n",
                                       "tools.py": WORK})
    server = start(serve, folder)
    visit(server, "/go")
    server.stop()
    names = set()
    for file in data.rglob("runs.db"):
        with sqlite3.connect(file) as base:
            names |= {name for name, in base.execute("SELECT qualname FROM function")}
    assert "helper" in names and "work" not in names


def test_a_function_that_runs_only_at_startup_is_not_stored(tmp_path, serve, data):
    """Tries to have functions learned outside a request: at import and in the lifespan."""
    main = """
from fastapi import FastAPI
from openhood import openhood
import tools

async def lifespan(app):
    tools.work()
    yield

from contextlib import asynccontextmanager
app = FastAPI(lifespan=asynccontextmanager(lifespan))
openhood(app, port=PORT)
tools.work()
"""
    folder = write(tmp_path / "shop", {"requirements.txt": "", "main.py": main, "tools.py": WORK})
    server = start(serve, folder)
    assert ask(server, "/api/known")["functions"] == []
    server.stop()
    assert functions_in_database(data) == 0


# --- 4. identity across restarts -------------------------------------------------------------------

HELPER = """
def helper(n):
    return n * 2
"""

SAME_CODE = {
    "moved": "\n# a new comment\nimport os\n\n" + HELPER,
    "comments": HELPER.replace("    return", "    # a comment\n\n    return"),
    "layout": HELPER.replace("n * 2", "(\n        n\n        * 2\n    )"),
}
CHANGED_CODE = {
    "body": HELPER.replace("n * 2", "n * 3"),
    "default_value": HELPER.replace("(n)", "(n, times=2)"),
    "decorator": HELPER.replace("def", "import functools\n\n@functools.lru_cache\ndef"),
    "annotations": HELPER.replace("(n)", "(n: int) -> int"),
}


@pytest.fixture(scope="module")
def edited(shared):
    """One module per case: each helper runs once, is edited, and runs once after a restart.

    Gives the server after the restart, and the helpers of the Map before it."""
    versions = SAME_CODE | CHANGED_CODE
    main = LATE.replace(".work()", ".helper(2)")
    first = shared({"main.py": main, **{f"{name}.py": HELPER for name in versions}}).ready()
    for name in versions:
        visit(first, f"/go/{name}")
    before = known(first, "helper")
    first.stop()
    write(first.folder, {f"{name}.py": source for name, source in versions.items()})
    second = shared(None, again=first).ready()
    for name in versions:
        visit(second, f"/go/{name}")
    return second, before


def in_file(functions, name):
    return [f for f in functions if f["file"] == f"{name}.py"]


@pytest.mark.parametrize("name", SAME_CODE)
def test_moving_or_laying_out_keeps_the_function(edited, name):
    """Tries to lose a function's identity, or its line, without changing its code."""
    server, before = edited
    [old], [new] = in_file(before, name), in_file(known(server, "helper"), name)
    assert (new["id"], new["runs"]) == (old["id"], 2)
    assert new["line"] == line_of(server.folder, f"{name}.py", "def helper")


@pytest.mark.parametrize("name", CHANGED_CODE)
def test_changed_code_is_still_one_function(edited, name):
    """Tries to have a changed function twice on the Map."""
    server, before = edited
    [old] = in_file(before, name)
    assert [f["id"] for f in in_file(known(server, "helper"), name)] == [old["id"]]


def test_moving_below_another_function_keeps_both(tmp_path, serve):
    """Tries to mix up two functions that trade places in the file."""
    one, two = "def one():\n    return 1\n", "def two():\n    return 2\n"
    route = '\n@app.get("/go")\ndef go():\n    return one()\n'
    folder = write(tmp_path / "shop", {"requirements.txt": "", "main.py": START + one + two + route})
    first = start(serve, folder)
    visit(first, "/go")
    [old] = known(first, "one")
    first.stop()
    edit(folder, "main.py", one + two, two + one)
    second = start(serve, folder)
    visit(second, "/go")
    [new] = known(second, "one")
    assert (new["id"], new["runs"]) == (old["id"], 2)


# --- 5. functions of the same name -----------------------------------------------------------------

def test_a_property_and_its_setter_are_two_functions(tmp_path, serve):
    """Tries to merge the reader and the setter of a property."""
    folder = write(tmp_path / "shop", {"requirements.txt": "", "main.py": START + """
class Box:
    @property
    def size(self):
        return 3

    @size.setter
    def size(self, value):
        self.kept = value

@app.get("/read")
def read():
    return Box().size

@app.get("/write")
def write():
    Box().size = 4
"""})
    server = start(serve, folder)
    visit(server, "/read")
    visit(server, "/read")
    visit(server, "/write")
    assert sorted(f["runs"] for f in known(server, "Box.size")) == [1, 2]


def test_a_function_defined_in_both_branches_of_an_if(tmp_path, serve):
    """Tries to merge two definitions of which only one exists in each process."""
    folder = write(tmp_path / "shop", {"requirements.txt": "", "main.py": START + """
import os

if os.environ.get("FAST"):
    def pick():
        return "fast"
else:
    def pick():
        return "slow"

@app.get("/go")
def go():
    return pick()
"""})
    first = start(serve, folder)
    visit(first, "/go")
    first.stop()
    second = start(serve, folder, FAST="1")
    visit(second, "/go")
    visit(second, "/go")
    runs_by_line = [f["runs"] for f in sorted(known(second, "pick"), key=lambda f: f["line"])]
    assert runs_by_line == [2, 1]


def test_an_overloaded_function_is_its_implementation(tmp_path, serve):
    """Tries to have a run counted on an @overload line instead of the code that ran."""
    folder = write(tmp_path / "shop", {"requirements.txt": "", "main.py": START + """
from typing import overload

@overload
def twice(n: int) -> int: ...
@overload
def twice(n: str) -> str: ...
def twice(n):
    return n * 2

@app.get("/go")
def go():
    return twice(2)
"""})
    server = start(serve, folder)
    visit(server, "/go")
    assert [f["line"] for f in known(server, "twice") if f["runs"]] == [line_of(folder, "main.py", "def twice(n):")]


def test_the_same_method_name_in_two_classes(tmp_path, serve):
    """Tries to merge methods of the same name and the same code."""
    folder = write(tmp_path / "shop", {"requirements.txt": "", "main.py": START + """
class Cat:
    def speak(self):
        return "..."

class Dog:
    def speak(self):
        return "..."

@app.get("/go")
def go():
    return Cat().speak() + Dog().speak()
"""})
    server = start(serve, folder)
    assert ran(visit(server, "/go")) == {"go", "Cat.speak", "Dog.speak"}
    assert known(server, "Cat.speak")[0]["id"] != known(server, "Dog.speak")[0]["id"]


def test_nested_functions_of_the_same_name(tmp_path, serve):
    """Tries to merge two inner functions of the same name and the same code."""
    folder = write(tmp_path / "shop", {"requirements.txt": "", "main.py": START + """
def first():
    def inner():
        return 1
    return inner()

def second():
    def inner():
        return 1
    return inner()

@app.get("/go")
def go():
    return first() + second()
"""})
    server = start(serve, folder)
    visit(server, "/go")
    found = [f for f in ask(server, "/api/known")["functions"] if f["qualname"].endswith("inner")]
    assert [f["runs"] for f in found] == [1, 1]


def test_a_new_function_of_the_same_name_above_an_older_one(tmp_path, serve):
    """Tries to give the runs of a function to a new one of the same name, written above it."""
    folder = write(tmp_path / "shop", {"requirements.txt": "", "main.py": START + """
from functools import singledispatch

@singledispatch
def show(value):
    return "other"

# for text
@show.register
def _(value: str):
    return "text"

@app.get("/text")
def text():
    return show("a")
"""})
    first = start(serve, folder)
    visit(first, "/text")
    [old] = known(first, "_")
    first.stop()
    edit(folder, "main.py", "# for text", "@show.register\ndef _(value: int):\n    return 'number'\n\n# for text")
    second = start(serve, folder)
    visit(second, "/text")
    assert [(f["id"], f["runs"]) for f in known(second, "_") if f["runs"]] == [(old["id"], 2)]


# --- 6. deleted functions --------------------------------------------------------------------------

def test_a_function_deleted_from_the_code_leaves_the_map(tmp_path, serve):
    """Tries to keep a deleted function on the Map, or to lose it from the past run."""
    folder = write(tmp_path / "shop", {"requirements.txt": "", "main.py": SIMPLE})
    first = start(serve, folder)
    past = visit(first, "/go")["run"]["id"]
    first.stop()
    edit(folder, "main.py", "def helper(n):\n    return n * 2\n", "")
    edit(folder, "main.py", "helper(2)", "4")
    second = start(serve, folder)
    visit(second, "/go")
    assert known_names(second) == ["go"]
    assert ran(ask(second, f"/api/saved?id={past}")) == {"go", "helper"}


def test_a_function_whose_file_is_deleted_leaves_the_map(tmp_path, serve):
    """Tries to keep on the Map a function whose whole file is gone, or to lose it from the past run."""
    folder = write(tmp_path / "shop", {"requirements.txt": "", "main.py": PLAIN_ROUTE, "tools.py": WORK})
    first = start(serve, folder)
    past = visit(first, "/go")["run"]["id"]
    first.stop()
    (folder / "tools.py").unlink()
    edit(folder, "main.py", "import tools", "")
    edit(folder, "main.py", "tools.work()", "1")
    second = start(serve, folder)
    visit(second, "/go")
    assert known_names(second) == ["go"]
    assert ran(ask(second, f"/api/saved?id={past}")) == {"go", "work"}


def test_a_deleted_function_that_comes_back(tmp_path, serve):
    """Tries to lose a function for good, or to have it twice, by deleting it then restoring it."""
    folder = write(tmp_path / "shop", {"requirements.txt": "", "main.py": SIMPLE})
    original = (folder / "main.py").read_text()
    first = start(serve, folder)
    visit(first, "/go")
    first.stop()
    edit(folder, "main.py", "def helper(n):\n    return n * 2\n", "")
    edit(folder, "main.py", "helper(2)", "4")
    second = start(serve, folder)
    visit(second, "/go")
    second.stop()
    (folder / "main.py").write_text(original)
    third = start(serve, folder)
    visit(third, "/go")
    assert known_names(third) == ["go", "helper"]


# --- 7. old calls ----------------------------------------------------------------------------------

CALLER = START + """
def helper():
    return 1

def caller(deep=True):
    return helper() if deep else 0

@app.get("/go")
def go():
    return caller()
"""


def test_a_call_is_old_when_a_new_default_value_no_longer_makes_it(tmp_path, serve):
    """Tries to keep a call as present when only a default value of the caller changed."""
    folder = write(tmp_path / "shop", {"requirements.txt": "", "main.py": CALLER})
    first = start(serve, folder)
    visit(first, "/go")
    assert is_old(first, "caller", "helper") is False
    first.stop()
    edit(folder, "main.py", "deep=True", "deep=False")
    second = start(serve, folder)
    visit(second, "/go")
    assert is_old(second, "caller", "helper") is True
    assert is_old(second, "go", "caller") is False


def test_a_call_seen_again_after_the_change_is_not_old(tmp_path, serve):
    """Tries to leave a call marked old although the new code makes it too."""
    folder = write(tmp_path / "shop", {"requirements.txt": "", "main.py": CALLER})
    first = start(serve, folder)
    visit(first, "/go")
    first.stop()
    edit(folder, "main.py", "helper() if deep else 0", "helper() if deep else 5")
    second = start(serve, folder)
    visit(second, "/go")
    assert is_old(second, "caller", "helper") is False


def test_a_call_is_not_old_when_only_the_called_function_changed(tmp_path, serve):
    """Tries to mark a call old because of a change that is not in the caller."""
    main = CALLER.replace("def go():\n    return caller()", "def go(deep: bool = True):\n    return caller(deep)")
    folder = write(tmp_path / "shop", {"requirements.txt": "", "main.py": main})
    first = start(serve, folder)
    visit(first, "/go")
    first.stop()
    edit(folder, "main.py", "return 1", "return 2")
    second = start(serve, folder)
    visit(second, "/go?deep=false")
    assert is_old(second, "caller", "helper") is False


def test_a_call_is_present_again_when_the_caller_is_put_back(tmp_path, serve):
    """Tries to leave a call marked old after the caller's change is undone and the call is made."""
    folder = write(tmp_path / "shop", {"requirements.txt": "", "main.py": CALLER})
    marks = []
    for old, new in [("deep=True", "deep=True"), ("deep=True", "deep=False"), ("deep=False", "deep=True")]:
        edit(folder, "main.py", old, new)
        server = start(serve, folder)
        visit(server, "/go")
        marks.append(is_old(server, "caller", "helper"))
        server.stop()
    assert marks == [False, True, False]


def test_a_call_made_by_code_edited_before_its_first_request(tmp_path, serve):
    """Tries to have a call of the old code counted as a call of the new code, which was only in the file."""
    folder = write(tmp_path / "shop", {"requirements.txt": "", "main.py": CALLER})
    first = start(serve, folder)
    edit(folder, "main.py", "deep=True", "deep=False")
    visit(first, "/go")
    first.stop()
    second = start(serve, folder)
    visit(second, "/go")
    assert is_old(second, "caller", "helper") is True


# --- 8. editing while the server runs --------------------------------------------------------------

def test_lines_added_above_before_the_first_request(tmp_path, serve):
    """Tries to have the wrong function recorded: after the edit, another one stands on helper's line."""
    folder = write(tmp_path / "shop", {"requirements.txt": "", "main.py": SIMPLE})
    server = start(serve, folder)
    edit(folder, "main.py", "def helper(n):", "def intruder(n):\n    return n * 9\n\ndef helper(n):")
    assert ran(visit(server, "/go")) == {"go", "helper"}


@pytest.mark.parametrize("broken", ["def helper(n:\n", "", "x = 'caf\udce9'\n", "\0\0"],
                         ids=["syntax", "empty", "not utf-8", "null bytes"])
def test_a_file_broken_for_a_moment(tmp_path, serve, broken):
    """Tries to lose functions or runs with a file that is broken during one request."""
    folder = write(tmp_path / "shop", {"requirements.txt": "", "main.py": SIMPLE})
    original = (folder / "main.py").read_text()
    server = start(serve, folder)
    visit(server, "/go")
    (folder / "main.py").write_bytes(broken.encode("utf-8", "surrogateescape"))
    assert ran(visit(server, "/go")) == {"go", "helper"}
    (folder / "main.py").write_text(original)
    visit(server, "/go")
    assert [f["runs"] for f in known(server, "helper")] == [3]


def test_a_file_already_broken_at_the_first_request(tmp_path, serve):
    """Tries to lose the functions of a file that cannot be read when they are first seen."""
    folder = write(tmp_path / "shop", {"requirements.txt": "", "main.py": SIMPLE})
    server = start(serve, folder)
    (folder / "main.py").write_text("def helper(n:\n")
    assert ran(visit(server, "/go")) == {"go", "helper"}


def test_a_function_deleted_from_the_file_while_it_still_runs(tmp_path, serve):
    """Tries to lose a function that the running process still has, but not the file."""
    folder = write(tmp_path / "shop", {"requirements.txt": "", "main.py": SIMPLE})
    server = start(serve, folder)
    edit(folder, "main.py", "def helper(n):\n    return n * 2\n", "")
    assert ran(visit(server, "/go")) == {"go", "helper"}


def test_an_edit_with_reload(tmp_path, serve):
    """Tries to have a function twice, or at its old line, after uvicorn --reload restarts the app."""
    folder = write(tmp_path / "shop", {"requirements.txt": "", "main.py": SIMPLE})
    server = start(serve, folder, "--reload", "main:app")
    visit(server, "/go")
    edit(folder, "main.py", "def helper(n):", "# one\n# two\ndef helper(n):")
    server.dashboards(2)
    wait_for(lambda: server.get("/go").status_code == 200, "the app after its reload")
    server.ready()
    visit(server, "/go")
    assert [f["line"] for f in known(server, "helper")] == [line_of(folder, "main.py", "def helper")]


# --- 9. at the same time ---------------------------------------------------------------------------

def get_at_the_same_time(servers, path):
    """Twenty requests at once, shared between the servers. Returns their status codes."""
    with ThreadPoolExecutor(20) as pool:
        return list(pool.map(lambda n: servers[n % len(servers)].get(path).status_code, range(20)))


def check_twenty_runs(server):
    wait_for(lambda: ask(server, "/api/runs")["total"] == 20, "20 saved runs", limit=10)
    runs = ask(server, "/api/runs")["runs"]
    assert [ran(ask(server, f"/api/saved?id={run['id']}")) for run in runs] == [{"go", "work"}] * 20
    assert [f["runs"] for f in known(server, "work")] == [20]


def test_twenty_first_requests_at_once(tmp_path, serve):
    """Tries to have a new function twice, or a run without its calls, with 20 requests at once."""
    folder = write(tmp_path / "shop", {"requirements.txt": "", "main.py": LATE, "tools.py": WORK})
    server = start(serve, folder)
    assert get_at_the_same_time([server], "/go/tools") == [200] * 20
    check_twenty_runs(server)


def test_two_processes_learn_the_same_function(tmp_path, serve):
    """Tries to have a new function twice, or to lose runs, with two processes and one data folder."""
    folder = write(tmp_path / "shop", {"requirements.txt": "", "main.py": LATE, "tools.py": WORK})
    servers = [serve(folder), serve(folder)]
    for server in servers:
        server.up().ready()
    assert get_at_the_same_time(servers, "/go/tools") == [200] * 20
    check_twenty_runs(servers[0])


def test_two_apps_of_one_project_have_separate_runs(tmp_path, serve):
    """Tries to mix the runs of two apps of the same project: both can have a route of the same path."""
    folder = write(tmp_path / "shop", {"requirements.txt": "", "main.py": PLAIN_ROUTE,
                                       "admin.py": PLAIN_ROUTE, "tools.py": WORK})
    main, admin = start(serve, folder), start(serve, folder, "admin:app")
    visit(main, "/go")
    visit(admin, "/go")
    assert [f["runs"] for f in known(main, "work")] == [1]
    assert [f["runs"] for f in known(admin, "work")] == [1]


# --- 10. late routes -------------------------------------------------------------------------------

def test_a_route_added_after_openhood(tmp_path, serve):
    """Tries to lose a router included after openhood(app)."""
    folder = write(tmp_path / "shop", {"requirements.txt": "", "main.py": START + """
from fastapi import APIRouter
import tools
router = APIRouter(prefix="/late")

@router.get("/{n}")
def late(n: int):
    return tools.work()

app.include_router(router)
""", "tools.py": WORK})
    run = visit(start(serve, folder), "/late/7")
    assert (run["run"]["route"], ran(run)) == ("/late/{n}", {"late", "work"})


def test_a_route_added_while_the_app_runs(tmp_path, serve):
    """Tries to lose a route that a request adds, with a handler from a file not yet imported."""
    folder = write(tmp_path / "shop", {"requirements.txt": "", "main.py": START + """
@app.get("/add")
def add():
    import extra
    app.add_api_route("/extra/{n}", extra.show)
""", "extra.py": "def show(n: int):\n    return inside(n)\n\ndef inside(n):\n    return n\n"})
    server = start(serve, folder)
    visit(server, "/add")
    run = visit(server, "/extra/7")
    assert (run["run"]["route"], ran(run)) == ("/extra/{n}", {"show", "inside"})


# --- 11. what is new -------------------------------------------------------------------------------

MODELS = """
from dataclasses import dataclass
from typing import NotRequired, Optional, TypedDict
from pydantic import BaseModel

class Base(BaseModel):
    note: Optional[str] = None

class Item(BaseModel):
    price: float

class Order(Base):
    items: list[Item]
    first: Item

@dataclass
class Parent:
    name: str

@dataclass
class Child(Parent):
    age: int | None

class Row(TypedDict):
    id: int
    label: NotRequired[str]
"""

CASES = """
import models
from typing import TYPE_CHECKING, Annotated, Iterator, Literal, Optional, Self
from models import Child, Item, Order, Row
if TYPE_CHECKING:
    from models import Parent

Number = int

def plain(n: int) -> str: return "a"
def optional(n: Optional[int]) -> str | None: return None
def in_a_list(n: list[int]) -> dict[str, int]: return {"a": 1}
def in_quotes(n: "Order") -> "Order": return n
def alias(n: Number) -> Number: return n
def annotated(n: Annotated[int, "doc"]) -> Annotated[int, "doc"]: return n
def literal(n: Literal["a", "b"]) -> Literal["a"]: return "a"
def model(n: Order) -> Order: return n
def dataclass_value(n: Child) -> Child: return n
def typed_dict(n: Row) -> Row: return n
def list_of_models(n: list[Order]) -> list[Child]: return [Child("a", None)]
async def coroutine(n: int) -> int: return n
def generator(n: int) -> Iterator[int]: yield n
def type_checking(n: "Parent") -> None: return None
def many(*n: int) -> None: return None
def keywords(**n: int) -> None: return None
class Chain:
    def link(self) -> Self: return self

def no_annotation(n): return n
def none_for_int() -> int: return None
def text_for_int(n: int) -> None: return None
def none_in_a_list() -> list[int]: return [1, None]
def none_in_a_field(n: Child) -> None: return None

order = Order(items=[Item(price=1.5)], first=Item(price=2.5))
CALLS = {
    "plain": lambda: plain(1), "optional": lambda: optional(None), "in_a_list": lambda: in_a_list([1]),
    "in_quotes": lambda: in_quotes(order), "alias": lambda: alias(1), "annotated": lambda: annotated(1),
    "literal": lambda: literal("b"), "model": lambda: model(order),
    "dataclass_value": lambda: dataclass_value(Child("a", None)),
    "typed_dict": lambda: typed_dict({"id": 1, "label": "a"}),
    "list_of_models": lambda: list_of_models([order]), "coroutine": lambda: coroutine(1),
    "generator": lambda: list(generator(1)), "type_checking": lambda: type_checking(models.Parent("a")),
    "many": lambda: many(1, 2), "keywords": lambda: keywords(a=1), "Chain.link": lambda: Chain().link(),
    "no_annotation": lambda: no_annotation(1), "none_for_int": lambda: none_for_int(),
    "text_for_int": lambda: text_for_int("a"), "none_in_a_list": lambda: none_in_a_list(),
    "none_in_a_field": lambda: none_in_a_field(Child(None, 3)),
}
"""

CASES_MAIN = START + """
import inspect
import cases

@app.get("/case/{name}")
async def case(name: str):
    answer = cases.CALLS[name]()
    if inspect.isawaitable(answer):
        await answer
"""


@pytest.fixture(scope="module")
def typed(shared):
    return shared({"main.py": CASES_MAIN, "cases.py": CASES, "models.py": MODELS}).ready()


def new_values(run, name):
    """The new values this run showed, received or returned by one function: {(kind, place, type)}."""
    return {(n["kind"], n["place"], n["type"]) for n in run["new"]
            if n["qualname"] == name and n["kind"] in ("input", "output")}


@pytest.mark.parametrize("name", [
    "plain", "optional", "in_a_list", "in_quotes", "alias", "annotated", "literal", "model",
    "dataclass_value", "typed_dict", "list_of_models", "coroutine", "generator",
    "type_checking", "many", "keywords", "Chain.link"])
def test_a_value_the_annotation_says_is_not_new(typed, name):
    """Tries to get a value called new although the code already says it."""
    run = visit(typed, f"/case/{name}")
    assert name in ran(run)
    assert new_values(run, name) == set()


@pytest.mark.parametrize("name, kinds", [
    ("no_annotation", {"input", "output"}), ("none_for_int", {"output"}), ("text_for_int", {"input"}),
    ("none_in_a_list", {"output"}), ("none_in_a_field", {"input"})])
def test_a_value_the_code_does_not_say_is_new(typed, name, kinds):
    """Tries to hide a value that has no annotation, or that contradicts it."""
    run = visit(typed, f"/case/{name}")
    assert {kind for kind, *_ in new_values(run, name)} == kinds


def test_the_same_value_is_new_only_once(tmp_path, serve):
    """Tries to have a value called new again, in a second run and after a restart."""
    folder = write(tmp_path / "shop", {"requirements.txt": "", "main.py": SIMPLE})
    server = start(serve, folder)
    assert new_values(visit(server, "/go"), "helper")
    assert visit(server, "/go")["new"] == []
    server.stop()
    assert visit(start(serve, folder), "/go")["new"] == []


def test_the_overview_shows_only_what_the_code_does_not_say(tmp_path, serve):
    """Tries to get a declared value on the Overview, or to hide a contradicting one."""
    folder = write(tmp_path / "shop", {"requirements.txt": "", "main.py": START + """
def right() -> int:
    return 1

def wrong() -> int:
    return None

@app.get("/go")
def go() -> None:
    right()
    wrong()
"""})
    server = start(serve, folder)
    visit(server, "/go")
    outputs = {n["qualname"] for n in ask(server, "/api/overview")["new"] if n["kind"] == "output"}
    assert "wrong" in outputs and "right" not in outputs


# --- shapes of functions found in real projects ----------------------------------------------------

SHAPES = START + """
import asyncio, functools
from contextlib import contextmanager
from fastapi import Depends
from fastapi.responses import StreamingResponse

def logged(function):
    @functools.wraps(function)
    def wrapper(*args):
        return function(*args)
    return wrapper

@logged
def decorated():
    return 1

@app.get("/wraps")
def wraps_route():
    return decorated()

def numbers():
    yield 1
    yield 2

@app.get("/generator")
def generator_route():
    return list(numbers())

async def chunks():
    yield b"a"
    yield b"b"

@app.get("/stream")
async def stream_route():
    return StreamingResponse(chunks())

async def wait(n):
    await asyncio.sleep(0.01)
    return n

@app.get("/gather")
async def gather_route():
    return await asyncio.gather(wait(1), wait(2))

@contextmanager
def opened():
    yield 1

@app.get("/context")
def context_route():
    with opened() as value:
        return value

def session():
    yield 1

@app.get("/dependency")
def dependency_route(value=Depends(session)):
    return value

class Tool:
    @classmethod
    def build(cls):
        return cls()

    @staticmethod
    def add(a, b):
        return a + b

    @functools.cached_property
    def total(self):
        return self.add(1, 2)

@app.get("/methods")
def methods_route():
    return Tool.build().total

class Handler:
    def __call__(self):
        return self.answer()

    def answer(self):
        return 1

app.add_api_route("/callable", Handler())

def partial_target(n, extra):
    return extra

app.add_api_route("/partial", functools.partial(partial_target, 1, extra=2))
"""


@pytest.fixture(scope="module")
def shapes(shared):
    return shared({"main.py": SHAPES}).ready()


@pytest.mark.parametrize("path, expected", [
    ("/wraps", {"wraps_route", "logged.<locals>.wrapper", "decorated"}),
    ("/generator", {"generator_route", "numbers"}),
    ("/stream", {"stream_route", "chunks"}),
    ("/gather", {"gather_route", "wait"}),
    ("/context", {"context_route", "opened"}),
    ("/dependency", {"dependency_route", "session"}),
    ("/methods", {"methods_route", "Tool.build", "Tool.total", "Tool.add"}),
    ("/callable", {"Handler.__call__", "Handler.answer"}),
    ("/partial", {"partial_target"}),
])
def test_every_shape_of_function_is_recorded(shapes, path, expected):
    """Tries to lose a function because of the way it is written or called."""
    assert ran(visit(shapes, path)) == expected


def test_a_very_large_file(tmp_path, serve):
    """Tries to lose a function, or the request, with a file of 3,000 functions."""
    many = "".join(f"def f{n}():\n    return {n}\n\n" for n in range(3_000))
    main = PLAIN_ROUTE.replace("tools.work()", "tools.f2999()")
    folder = write(tmp_path / "shop", {"requirements.txt": "", "main.py": main, "tools.py": many})
    server = start(serve, folder)
    assert ran(visit(server, "/go")) == {"go", "f2999"}
    assert [f["line"] for f in known(server, "f2999")] == [line_of(folder, "tools.py", "def f2999")]


# --- 12. the app answers as without openhood -------------------------------------------------------

ODD = START + """
import inspect, sys
from fastapi import HTTPException
from fastapi.responses import StreamingResponse

class Hostile:
    def __repr__(self): raise RuntimeError("repr")
    def __len__(self): raise RuntimeError("len")
    def __eq__(self, other): raise RuntimeError("eq")
    def __bool__(self): raise RuntimeError("bool")
    def __getattr__(self, name): raise RuntimeError("getattr")

class Counter:
    read = 0
    @property
    def value(self):
        Counter.read += 1
        return Counter.read

def same(x): return x

@app.get("/hostile")
def hostile():
    thing = same(Hostile())
    return thing is same(thing)

@app.get("/property")
def property_read_once():
    counter = same(Counter())
    return same(counter).value

@app.get("/iterator")
def iterator_not_consumed():
    numbers = same(n for n in range(3))
    return list(same(numbers))

def deep(n): return deep(n + 1)

@app.get("/recursion")
def recursion():
    try:
        return deep(0)
    except RecursionError:
        return "too deep"

@app.get("/fails")
def fails():
    raise ValueError("no")

@app.get("/refused")
def refused():
    raise HTTPException(418, "tea", headers={"X-Tea": "yes"})

def caller_name(): return inspect.stack()[1].function

@app.get("/stack")
def stack():
    return [caller_name(), inspect.signature(same).parameters.keys().__len__(), sys.gettrace() is None]

def loop():
    big = [1, 2]
    big.append(big)
    return big

@app.get("/loop")
def value_that_holds_itself():
    return len(same(loop()))

async def parts():
    yield "a"
    raise_nothing = same(1)
    yield "b" * raise_nothing

@app.get("/parts")
def streamed():
    return StreamingResponse(parts())
"""


@pytest.fixture(scope="module")
def with_and_without(shared):
    return shared({"main.py": ODD}).ready(), shared({"main.py": ODD}, **NO_OPENHOOD)


@pytest.mark.parametrize("path", [
    "/hostile", "/property", "/iterator", "/recursion", "/fails", "/refused", "/stack", "/loop",
    "/parts", "/nowhere", "/openapi.json"])
def test_the_answer_is_the_same_as_without_openhood(with_and_without, path):
    """Tries to change an answer with values, errors and calls that are hard to record."""
    one, two = [server.get(path) for server in with_and_without]
    ignored = ("date",)
    assert (one.status_code, one.content) == (two.status_code, two.content)
    assert [h for h in one.headers.items() if h[0] not in ignored] == [
        h for h in two.headers.items() if h[0] not in ignored]


@pytest.mark.parametrize("path", ["/hostile", "/iterator", "/recursion", "/loop"])
def test_a_request_that_is_hard_to_record_is_saved(with_and_without, path):
    """Tries to lose the run, or its functions, with values that are hard to record."""
    run = visit(with_and_without[0], path)
    assert len(ran(run)) >= 2
