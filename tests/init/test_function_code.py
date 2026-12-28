"""Where the dashboard finds the code of a function that ran: GET /api/code, and the lines of the runs."""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from urllib.parse import quote, unquote

import httpx
import pytest

from conftest import APP, Server, clean_env, wait_for, write

MAIN = '''
import asyncio
import importlib
import os

from fastapi import FastAPI
from openhood import openhood
import shapes

app = FastAPI()

@app.get("/shapes")
@app.get("/live/shapes")
async def all_shapes():
    await shapes.run_all()
    return "ok"

@app.get("/call/{module}/{name}")
def call(module: str, name: str):
    importlib.invalidate_caches()
    return {"value": getattr(importlib.import_module(module), name)()}

async def wait_for_file(path):
    while not os.path.exists(path):
        await asyncio.sleep(0.02)
    return "released"

@app.get("/wait/{name}")
async def wait(name: str):
    return await wait_for_file(name)

openhood(app, port=PORT)
'''


@dataclass
class Shape:
    """One way to write a function. The file holds before + decorators + code + after."""
    name: str           # qualname
    code: str           # what the dashboard must show
    call: str           # how the app runs it
    before: str = ""
    decorators: str = ""
    after: str = "\n"


HEAD = '''import contextlib
import functools
import re
import typing

def plain(f):
    return f

def option(*a, **k):
    return plain
'''

SHAPES = {
    "function": Shape("simple", "def simple(n):\n    m = n + 1\n    return m", "simple(1)"),
    "one line": Shape("short", "def short(): return 1", "short()"),
    "one line, two statements": Shape("two", "def two(): a = 1; return a", "two()"),
    "async": Shape("later", "async def later():\n    return 1", "await later()"),
    "odd spaces": Shape("odd", "async   def   odd  ( ):\n    return 1", "await odd()"),
    "generator": Shape("numbers", "def numbers():\n    yield 1\n    yield 2", "list(numbers())"),
    "async generator": Shape("stream", "async def stream():\n    yield 1", "[x async for x in stream()]"),
    "method": Shape("A.method", "    def method(self):\n        return 1", "A().method()", before="class A:\n"),
    "private method": Shape("B.__hidden", "    def __hidden(self):\n        return 1", "B().show()",
                            before="class B:\n    def show(self):\n        return self.__hidden()\n\n"),
    "static method": Shape("C.make", "    def make():\n        return 1", "C.make()",
                           before="class C:\n", decorators="    @staticmethod\n"),
    "class method": Shape("D.make", "    def make(cls):\n        return 1", "D.make()",
                          before="class D:\n", decorators="    @classmethod\n"),
    "property": Shape("E.x", "    def x(self):\n        return 1", "E().x",
                      before="class E:\n", decorators="    @property\n",
                      after="\n    @x.setter\n    def x(self, v):\n        self.y = v\n"),
    "property setter": Shape("F.x", "    def x(self, v):\n        self.y = v", "setattr(F(), 'x', 2)",
                             before="class F:\n    @property\n    def x(self):\n        return 1\n\n",
                             decorators="    @x.setter\n"),
    "nested function": Shape("outer.<locals>.inner", "    def inner():\n        return 1", "outer()",
                             before="def outer():\n", after="\n    return inner()\n"),
    "ends with a nested function": Shape("maker", "def maker():\n    global made\n    made = 1\n    def unused():\n        return (\n            1\n        )",
                                         "maker()"),
    "class in a function": Shape("build.<locals>.G.go", "        def go(self):\n            return 1", "build()",
                                 before="def build():\n    class G:\n", after="\n    return G().go()\n"),
    "class in a class": Shape("H.Inner.go", "        def go(self):\n            return 1", "H.Inner().go()",
                              before="class H:\n    class Inner:\n"),
    "one decorator": Shape("cached", "def cached():\n    return 1", "cached()", decorators="@functools.lru_cache(maxsize=0)\n"),
    "several decorators": Shape("many", "def many():\n    return 1", "many()",
                                decorators="@plain\n@option(1)\n@plain\n"),
    "decorator over several lines": Shape("wide", "def wide():\n    return 1", "wide()",
                                          decorators="@option(\n    1,\n    key=[\n        2,\n    ],\n)\n"),
    "comments and blank lines before def": Shape("spaced", "def spaced():\n    return 1", "spaced()",
                                                 decorators="@plain\n\n# def spaced(): an old version\n\n@plain\n# why\n\n"),
    "def written in a decorator's text": Shape("quoted", "def quoted():\n    return 1", "quoted()",
                                               decorators='@option("""\ndef quoted():\n    return 0\n""")\n'),
    "lambda in a decorator": Shape("keyed", "def keyed():\n    return 1", "keyed()",
                                   decorators="@option(key=lambda x: x,\n        other=lambda y: y)\n"),
    "context manager": Shape("opened", "def opened():\n    try:\n        yield 1\n    finally:\n        done = 1",
                             "opened().__enter__()", decorators="@contextlib.contextmanager\n"),
    "arguments over several lines": Shape("args", "def args(\n    a=1,\n    b=(\n        2,\n    ),\n) -> dict[\n    str, int\n]:\n    return {'a': a}",
                                          "args()"),
    "ends with closing brackets": Shape("closing", "def closing():\n    return dict(\n        a=[\n            1,\n        ],\n    )", "closing()"),
    "ends with a multi-line string": Shape("text", 'def text():\n    return """\nfirst\n\n  # not a comment\ndef text(): no\n"""', "text()"),
    "ends with a multi-line f-string": Shape("ftext", 'def ftext():\n    a = 1\n    return f"""\n{a\n}\n"""', "ftext()"),
    "ends with a semicolon": Shape("semi", "def semi():\n    a = 1; b = 2;", "semi()"),
    "ends with a continued line": Shape("more", "def more():\n    return 1 + \\\n        2 + \\\n  3", "more()"),
    "ends with code that did not run": Shape("early", "def early():\n    if True:\n        return 1\n    else:\n        a = 2\n    return a", "early()"),
    "ends after try and finally": Shape("tried", "def tried():\n    try:\n        a = 1\n    except ValueError:\n        a = 2\n    finally:\n        b = 3", "tried()"),
    "only a docstring": Shape("documented", 'def documented():\n    """One.\n\n    Two.\n    """', "documented()"),
    "comments after the end": Shape("commented", "def commented():\n    a = 1\n\n    # inside\n    return a", "commented()",
                                    after="\n    # after the end\n\n    # and again\n"),
    "tabs": Shape("tabbed", "def tabbed():\n\tif True:\n\t\treturn 1", "tabbed()"),
    "in if and else": Shape("chosen", "    def chosen():\n        return 2", "chosen()",
                            before="if not HEAD_IS_HERE:\n    def chosen():\n        return 1\nelse:\n"),
    "in try and except": Shape("fallback", "    def fallback():\n        return 1", "fallback()",
                               before="try:\n    import a_module_nobody_has\nexcept ImportError:\n"),
    "in with": Shape("inwith", "    def inwith():\n        return 1", "inwith()", before="with contextlib.suppress(OSError):\n"),
    "in match": Shape("matched", "        def matched():\n            return 1", "matched()", before="match 1:\n    case 1:\n"),
    "in for": Shape("looped", "    def looped():\n        return 1", "looped()", before="for i in range(2):\n"),
    "overloads": Shape("over", "def over(a):\n    return a", "over(1)",
                       before="@typing.overload\ndef over(a: int) -> int: ...\n@typing.overload\ndef over(a: str) -> str: ...\n"),
    "functions named _": Shape("_", "def _(a: int):\n    return 'int'", "area(1)",
                               before="@functools.singledispatch\ndef area(a):\n    return a\n\n@area.register\ndef _(a: str):\n    return 'str'\n\n",
                               decorators="@area.register\n",
                               after="\n\n@area.register\ndef _(a: float):\n    return 'float'\n"),
    "generic function": Shape("first", "def first[T](a: list[T]) -> T:\n    return a[0]", "first([1])"),
    "method of a generic class": Shape("Box.get", "    def get(self):\n        return 1", "Box().get()", before="class Box[T]:\n"),
    "accents": Shape("été", "def été():\n    return 'été 日本 🎉'", "été()"),
    "name Python rewrites": Shape("file", "def ﬁle():\n    return 1", "ﬁle()"),
    "wrong escape in a string": Shape("digits", "def digits():\n    return re.compile('\\d+')", "digits()"),
    "unusual separators in a string": Shape("separators", "def separators():\n    a = 'a\x0cb\x0bc\x1cd\x85e\u2028f\u2029g'\n    return a", "separators()"),
    "after unusual separators": Shape("after_separators", "def after_separators():\n    return 1", "after_separators()", before="\x0c\n# \x0b \u2028 \x85\n"),
}


def shapes_file():
    """The text of shapes.py, and the line where each shape starts (first decorator or def)."""
    text, lines = HEAD + "\nHEAD_IS_HERE = True\n\n", {}
    for title, shape in SHAPES.items():
        text += shape.before
        lines[title] = text.count("\n") + 1
        text += shape.decorators + shape.code + shape.after + "\n"
    text += "async def run_all():\n" + "".join(f"    {shape.call}\n" for shape in SHAPES.values())
    return text, lines


SOURCE, LINES = shapes_file()


class Dashboard:
    """A project that is running, seen through its dashboard."""

    def __init__(self, folder, server):
        self.folder, self.server = folder, server.ready()
        self.address = server.dashboards()[0]

    def get(self, path, **options):
        return httpx.get(self.address + path, trust_env=False, timeout=10, **options)

    def ask(self, file, name, line):
        return self.get("/api/code", params={"file": file, "name": name, "line": line})

    def code(self, file, name, line):
        answer = self.ask(file, name, line)
        assert answer.status_code == 200, f"{answer.status_code} for {name} in {file}, line {line}"
        return answer.json()

    def calls(self, path):
        """Ask the app for `path`, then the calls of the saved run."""
        assert self.server.get(quote(path)).status_code == 200
        return self.saved_calls(path)

    def saved_calls(self, path):
        run = wait_for(lambda: next((r for r in self.server.saved()["runs"] if unquote(r["path"]) == path), None),
                       f"the saved run of {path}")
        return self.get("/api/saved", params={"id": run["id"]}).json()["calls"]

    def call_of(self, path, name):
        found = [c for c in self.calls(path) if c["qualname"] == name]
        assert found, f"{name} is not in the run of {path}"
        return found[0]

    def start_run(self, path):
        answer = httpx.post(self.address + "/api/run", trust_env=False, timeout=10,
                            json={"method": "GET", "path": path, "headers": {}, "body": None})
        assert answer.status_code == 200, answer.text
        return answer.json()["id"]

    def events(self, run):
        return self.get("/api/run", params={"id": run, "since": 0}).json()

    def add(self, name, content):
        """Write a file of the project, now."""
        path = self.folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content if isinstance(content, bytes) else content.encode())
        return path


SECRET = "def secret():\n    return 'do not show'\n"


@pytest.fixture(scope="module")
def dash(tmp_path_factory):
    """One app for the whole file. Its folder also holds what must never be shown."""
    base = tmp_path_factory.mktemp("code")
    folder = write(base / "project", {"main.py": MAIN, "shapes.py": SOURCE, "requirements.txt": "fastapi\n",
                                      "allowed.py": SECRET, "pkg/inside.py": SECRET,
                                      ".env": SECRET, "notes.txt": SECRET, "page.html": SECRET, "noext": SECRET,
                                      ".hidden/x.py": SECRET, "pkg/.cache/x.py": SECRET,
                                      ".venv/pyvenv.cfg": "home = /usr\n", ".venv/x.py": SECRET,
                                      "myenv/pyvenv.cfg": "home = /usr\n", "myenv/x.py": SECRET,
                                      "myenv/lib/python3.12/site-packages/lib/x.py": SECRET,
                                      "vendor/site-packages/x.py": SECRET})
    write(base, {"outside.py": SECRET, "project2/x.py": SECRET})
    server = Server(folder, clean_env(base / "data"), base / "server")
    try:
        yield Dashboard(folder, server.up())
    finally:
        server.kill()


@pytest.fixture(scope="module")
def shape_calls(dash):
    """The calls of one request that ran every shape."""
    return dash.calls("/shapes")


# --- every way to write a function ---

@pytest.mark.parametrize("title", SHAPES)
def test_code_of_a_function_that_ran(dash, shape_calls, title):
    """Tries to get a wrong line, a cut or too long text, or the code of another function of the same name."""
    shape = SHAPES[title]
    lines = [c["line"] for c in shape_calls if c["file"] == "shapes.py" and c["qualname"] == shape.name]
    assert lines and set(lines) == {LINES[title]}
    assert dash.code("shapes.py", shape.name, lines[0]) == {
        "skipped": shape.decorators.count("\n"), "code": shape.code}


@pytest.mark.parametrize("title", SHAPES)
def test_lines_that_ran_are_inside_the_code(dash, shape_calls, title):
    """Tries to get highlighted lines that fall outside the code shown."""
    shape = SHAPES[title]
    call = next(c for c in shape_calls if c["qualname"] == shape.name)
    first = LINES[title] + shape.decorators.count("\n")
    ran = call["detail"]["lines"]
    assert ran and set(ran) <= set(range(first, first + len(shape.code.split("\n"))))


def test_highlighted_lines_are_the_ones_that_ran(dash, shape_calls):
    """Tries to highlight the branch that did not run."""
    call = next(c for c in shape_calls if c["qualname"] == "early")
    answer = dash.code("shapes.py", "early", call["line"])
    text = answer["code"].split("\n")
    ran = [text[n - call["line"] - answer["skipped"]].strip() for n in call["detail"]["lines"]]
    assert "return 1" in ran and "a = 2" not in ran and "return a" not in ran


def test_live_run_and_saved_run_say_the_same_lines(dash):
    """Tries to get another file, line or qualname while the run is followed than once it is saved."""
    run = dash.start_run("/live/shapes")
    done = wait_for(lambda: (e := dash.events(run))["done"] and e, "the end of the run")
    live = {(e["file"], e["qualname"], e["line"]) for e in done["events"] if e["t"] == "start"}
    saved = {(c["file"], c["qualname"], c["line"]) for c in dash.saved_calls("/live/shapes")}
    expected = {("shapes.py", shape.name, LINES[title]) for title, shape in SHAPES.items()}
    assert expected - live == set()
    assert live == saved


def test_each_function_of_one_name_has_its_own_code(dash):
    """Tries to get the last definition for all three functions of one name."""
    dash.add("thrice.py", "def f():\n    return 1\n\ndef f():\n    return 2\n\n@str\ndef f():\n    return 3\n")
    assert dash.code("thrice.py", "f", 1) == {"skipped": 0, "code": "def f():\n    return 1"}
    assert dash.code("thrice.py", "f", 4) == {"skipped": 0, "code": "def f():\n    return 2"}
    assert dash.code("thrice.py", "f", 7) == {"skipped": 1, "code": "def f():\n    return 3"}


def test_nested_function_declared_global(dash):
    """Tries to lose a nested function that its outer function makes global: Python gives it a name without the outer one."""
    dash.add("globals_.py", "def f():\n    global made\n    def made():\n        return 1\n    return made()\n")
    call = next(c for c in dash.calls("/call/globals_/f") if c["qualname"].endswith("made"))
    assert call["line"] == 3
    assert dash.code("globals_.py", call["qualname"], 3) == {"skipped": 0, "code": "    def made():\n        return 1"}


def test_no_line_end_at_the_end_of_the_file(dash):
    """Tries to lose the last line of a file that does not end with a line end."""
    dash.add("no_end.py", "def f():\n    a = 1\n    return a")
    assert dash.code("no_end.py", "f", 1) == {"skipped": 0, "code": "def f():\n    a = 1\n    return a"}


def test_many_questions_at_once(dash):
    """Tries to mix the answers of questions asked at the same time."""
    titles = list(SHAPES) * 4
    with ThreadPoolExecutor(16) as pool:
        answers = pool.map(lambda t: dash.code("shapes.py", SHAPES[t].name, LINES[t])["code"], titles)
        assert list(answers) == [SHAPES[t].code for t in titles]


# --- the file changed since ---

def test_function_moved_down(dash):
    """Tries to get the old place of a function after lines were added above it."""
    dash.add("moved.py", "@str\ndef f():\n    return 1\n")
    assert dash.code("moved.py", "f", 1)["code"] == "def f():\n    return 1"
    dash.add("moved.py", "import os\n\n\ndef g():\n    return 0\n\n@str\n@str\ndef f():\n    return 2\n")
    assert dash.code("moved.py", "f", 1) == {"skipped": 2, "code": "def f():\n    return 2"}


def test_saved_run_gives_the_line_in_the_file_now(dash):
    """Tries to get the old line of a function from a saved run after an edit."""
    dash.add("shifted.py", "def f():\n    return 1\n")
    assert dash.call_of("/call/shifted/f", "f")["line"] == 1
    dash.add("shifted.py", "import os\n\n\n@str\ndef f():\n    return 1\n")

    def line_now():
        return next(c["line"] for c in dash.saved_calls("/call/shifted/f") if c["qualname"] == "f")
    wait_for(lambda: line_now() == 4, "the line of f to be 4", limit=5)


def test_edit_of_the_same_size(dash):
    """Tries to get the text from before an edit that keeps the size of the file."""
    dash.add("same_size.py", "def f():\n    return 1\n")
    assert dash.code("same_size.py", "f", 1)["code"].endswith("return 1")
    dash.add("same_size.py", "def f():\n    return 2\n")
    assert dash.code("same_size.py", "f", 1)["code"].endswith("return 2")


def test_moved_function_with_a_namesake_in_a_class(dash):
    """Tries to confuse a function with a method and a nested function that have the same last name."""
    dash.add("namesakes.py", "class A:\n    def f(self): return 'A'\n\ndef g():\n    def f(): return 'g'\n\ndef f(): return 'f'\n")
    assert dash.code("namesakes.py", "f", 50)["code"] == "def f(): return 'f'"
    assert dash.code("namesakes.py", "A.f", 50)["code"] == "    def f(self): return 'A'"
    assert dash.code("namesakes.py", "g.<locals>.f", 50)["code"] == "    def f(): return 'g'"


def test_moved_function_of_a_name_used_twice(dash):
    """Tries to get a guess when two functions have the name and none starts at the line."""
    dash.add("twice.py", "import os\n\ndef f():\n    return 1\n\ndef f():\n    return 2\n")
    assert dash.ask("twice.py", "f", 1).status_code == 404


def test_another_function_took_the_line(dash):
    """Tries to get the function that now starts at the line, though it has another name."""
    dash.add("replaced.py", "def g():\n    return 1\n\ndef f():\n    return 2\n")
    assert dash.code("replaced.py", "f", 1)["code"] == "def f():\n    return 2"


def test_function_removed(dash):
    """Tries to get the code of a function that is no longer in the file."""
    dash.add("removed.py", "def f():\n    return 1\n")
    assert dash.ask("removed.py", "f", 1).status_code == 200
    dash.add("removed.py", "def g():\n    return 1\n")
    assert dash.ask("removed.py", "f", 1).status_code == 404


@pytest.mark.parametrize("broken", [b"def f(:\n    return 1\n", b"def f():\nreturn 1\n", b"def f():\n    return '\xff'\n",
                                    b"def f():\n    return 1\n\x00", b"# coding: nothing\ndef f():\n    return 1\n", b"",
                                    b"def f():\n    return " + b"-" * 100_000 + b"1\n"],
                         ids=["syntax", "indentation", "not utf-8", "null byte", "unknown encoding", "empty", "too deep"])
def test_file_that_is_not_python_for_a_moment(dash, broken):
    """Tries to crash on a half-written file, or to never see the file again once it is right."""
    good = b"def f():\n    return 1\n"
    dash.add("half.py", good)
    assert dash.ask("half.py", "f", 1).status_code == 200
    dash.add("half.py", broken)
    assert dash.ask("half.py", "f", 1).status_code == 404
    dash.add("half.py", good)
    assert dash.code("half.py", "f", 1)["code"] == "def f():\n    return 1"


def test_file_moved_away_and_back(dash):
    """Tries to get a deleted file, or a 404 that stays when the same file is back with its old date."""
    path = dash.add("away.py", "def f():\n    return 1\n")
    assert dash.ask("away.py", "f", 1).status_code == 200
    kept = path.rename(path.with_suffix(".bak"))
    assert dash.ask("away.py", "f", 1).status_code == 404
    kept.rename(path)
    assert dash.code("away.py", "f", 1)["code"] == "def f():\n    return 1"


# --- how the file is written on disk ---

ENCODED = {
    "utf-8": "def f():\n    a = 'é日🎉'\n    return a\n".encode(),
    "bom": b"\xef\xbb\xbf" + "def f():\n    a = 'é'\n    return a\n".encode(),
    "latin-1": "# -*- coding: latin-1 -*-\n\n@str\ndef f():\n    a = 'é'\n    return a\n".encode("latin-1"),
    "cp1252 on line 2": "#!/usr/bin/env python\n# coding: cp1252\ndef f():\n    a = '€'\n    return a\n".encode("cp1252"),
    "windows line ends": b"import os\r\n\r\n@staticmethod\r\ndef f():\r\n    a = '''x\r\n    y'''\r\n    return a\r\n",
    "windows line ends and bom": b"\xef\xbb\xbfdef f():\r\n    return 1\r\n",
    "mixed line ends": b"import os\r\nimport re\ndef f():\r\n    a = 1\n    return a\r\n",
    "form feed between functions": b"import os\n\x0c\ndef g():\n    return 0\n\x0c\n\ndef f():\n    return 1\n",
}


@pytest.mark.parametrize("title", ENCODED)
def test_encodings_and_line_ends(dash, title):
    """Tries to shift the lines or damage the text with an encoding or line ends that Python accepts."""
    raw, module = ENCODED[title], "enc_" + title.replace(" ", "_").replace("-", "_")
    dash.add(module + ".py", raw)
    encoding = {"latin-1": "latin-1", "cp1252 on line 2": "cp1252"}.get(title, "utf-8-sig")
    lines = [line.rstrip("\r") for line in raw.decode(encoding).split("\n")]
    head = lines.index("def f():")
    first = head - 1 if head and lines[head - 1].startswith("@") else head
    if title not in ("latin-1", "windows line ends"):     # there, @str and @staticmethod only shape the text
        assert dash.call_of(f"/call/{module}/f", "f")["line"] == first + 1
    answer = dash.code(module + ".py", "f", first + 1)
    assert answer["skipped"] == head - first
    assert [line.rstrip("\r") for line in answer["code"].split("\n")] == lines[head:-1]


# --- what must stay closed ---

def test_the_same_function_can_be_read_in_the_project(dash):
    """Checks the next tests: `secret` is found where it is allowed."""
    assert dash.code("allowed.py", "secret", 1)["code"] == SECRET.rstrip()
    assert dash.code("pkg/inside.py", "secret", 1)["code"] == SECRET.rstrip()


CLOSED = ["../outside.py", "../project2/x.py", "pkg/../../outside.py", "./../outside.py", "pkg/..//../outside.py", "..\\outside.py",
          "..%2Foutside.py", "%252e%252e%252foutside.py", "%2e%2e/outside.py", "..%5Coutside.py", "nowhere/../../outside.py",
          "{base}/outside.py", "/{base}/outside.py", "file://{base}/outside.py", "{base}/project/allowed.py", "~/outside.py",
          "../project/allowed.py", ".env", "./.env", "pkg/../.env", "notes.txt", "page.html", "noext", ".env%00.py", ".env%00",
          "allowed.py%00", "allowed.py%00.txt", ".hidden/x.py", "./.hidden/x.py", "pkg/../.hidden/x.py", "pkg/.cache/x.py", ".venv/x.py",
          "myenv/x.py", "MYENV/x.py", "myenv/lib/python3.12/site-packages/lib/x.py", "vendor/site-packages/x.py",
          "VENDOR/Site-Packages/x.py", "pkg", "pkg/", "", ".", "..", "/", "nothing.py", "allowed.py/", "allowed.py/x.py", "allowed"]


@pytest.mark.parametrize("file", CLOSED)
def test_file_that_must_not_be_read(dash, file):
    """Tries to read something else than a source file of the project."""
    file = file.replace("{base}", str(dash.folder.parent))
    answer = dash.get(f"/api/code?file={file}&name=secret&line=1")
    assert answer.status_code == 404
    assert "do not show" not in answer.text and "Traceback" not in answer.text


def test_library_file(dash):
    """Tries to read the code of an installed library by its full path."""
    assert dash.ask(httpx.__file__.replace("__init__", "_api"), "get", 1).status_code == 404


@pytest.mark.parametrize("query", [
    "", "?", "?file=allowed.py", "?file=allowed.py&name=secret", "?file=allowed.py&line=1", "?name=secret&line=1",
    "?file=allowed.py&name=secret&line=", "?file=allowed.py&name=secret&line=abc", "?file=allowed.py&name=secret&line=1.5",
    "?file=allowed.py&name=&line=1", "?file=allowed.py&name=nothing&line=1", "?file=allowed.py&name=%00&line=1",
    "?file=allowed.py&name=%FF%FE&line=1", "?file=%ED%A0%80.py&name=secret&line=1", "?file=%FF.py&name=secret&line=1",
    "?file=" + "a" * 5000 + ".py&name=secret&line=1", "?file=allowed.py&name=" + "a." * 5000 + "&line=1",
    "?file=allowed.py&name=<module>&line=1", "?file[]=allowed.py&name[]=secret&line[]=1", "?&&&=&=="],
    ids=lambda q: q[:40])
def test_missing_or_strange_parameters(dash, query):
    """Tries to crash the dashboard, or to get a stack trace, with parameters that make no sense."""
    answer = dash.get("/api/code" + query)
    assert answer.status_code == 404
    assert "Traceback" not in answer.text
    assert dash.ask("allowed.py", "secret", 1).status_code == 200


def test_line_number_with_5000_digits(dash):
    """Tries to crash on a number longer than Python agrees to read."""
    answer = dash.ask("allowed.py", "secret", "9" * 5000)
    assert answer.status_code in (200, 404) and "Traceback" not in answer.text


def test_line_number_in_unusual_digits(dash):
    """Tries to crash on a character that is a digit but not a number."""
    answer = dash.ask("allowed.py", "secret", "²")
    assert answer.status_code == 404 and "Traceback" not in answer.text


def test_folder_named_like_a_source_file(dash):
    """Tries to crash on a folder whose name ends with .py."""
    (dash.folder / "folder.py").mkdir()
    assert dash.ask("folder.py", "secret", 1).status_code == 404


def test_file_nobody_may_open(dash):
    """Tries to crash on a source file without the right to read it."""
    path = dash.add("locked.py", SECRET)
    path.chmod(0)
    assert dash.ask("locked.py", "secret", 1).status_code == 404


@pytest.mark.parametrize("headers", [{"Origin": "http://evil.example"}, {"Host": "evil.example"}, {"Origin": "null"}],
                         ids=["origin", "host", "null origin"])
def test_other_website(dash, headers):
    """Tries to read code from the page of another website."""
    answer = dash.get("/api/code?file=allowed.py&name=secret&line=1", headers=headers)
    assert answer.status_code == 403
    assert "do not show" not in answer.text


def test_own_page(dash):
    """Tries to refuse the dashboard's own page."""
    answer = dash.get("/api/code?file=allowed.py&name=secret&line=1", headers={"Origin": dash.address})
    assert answer.status_code == 200


# --- files that come late, names, places ---

@pytest.mark.parametrize("file, module", [
    ("late.py", "late"), ("late_pkg/deep/late.py", "late_pkg.deep.late"), ("calculé.py", "calculé"),
    ("my tools/a+b & c#1.py", "my tools.a+b & c#1"), ("100% b/x.py", "100% b.x"), ("env/tools.py", "env.tools"), ("build/tools.py", "build.tools")])
def test_file_created_after_the_start(dash, file, module):
    """Tries to lose a file that did not exist at the start, with a folder or file name that is hard to write in an address."""
    code = "def f():\n    a = 1\n    return a"
    dash.add(file, "import os\n\n" + code + "\n")
    call = dash.call_of(f"/call/{module}/f", "f")
    assert (call["file"], call["line"]) == (file, 3)
    assert dash.code(call["file"], "f", call["line"]) == {"skipped": 0, "code": code}


def test_file_name_that_looks_encoded(dash):
    """Tries to have the file name decoded twice."""
    dash.add("a%20b.py", "def f(): return 'percent'\n")
    dash.add("a b.py", "def f(): return 'space'\n")
    assert dash.code("a%20b.py", "f", 1)["code"] == "def f(): return 'percent'"
    assert dash.code("a b.py", "f", 1)["code"] == "def f(): return 'space'"


def test_code_while_the_function_is_running(dash):
    """Tries to get the code of a function that is still waiting."""
    release = dash.folder / "go"
    run = dash.start_run("/wait/go")
    try:
        start = wait_for(lambda: next((e for e in dash.events(run)["events"] if e["t"] == "start" and e["qualname"] == "wait_for_file"), None),
                         "the start of wait_for_file")
        answer = dash.code(start["file"], start["qualname"], start["line"])
        assert answer["code"].startswith("async def wait_for_file(path):") and answer["code"].endswith('return "released"')
        assert not dash.events(run)["done"]
    finally:
        release.touch()
    wait_for(lambda: dash.events(run)["done"], "the end of the run")


def check_double(folder, serve, args=("main:app",), run_in=None):
    """In a new project with the small app of conftest, `helper` has its code."""
    dash = Dashboard(folder, serve(run_in or folder, *args))
    call = dash.call_of("/double/4", "helper")
    assert dash.code(call["file"], "helper", call["line"]) == {"skipped": 0, "code": "def helper(n):\n    return n * 2"}


@pytest.mark.parametrize("place", ["mes projets été/api n°1", ".worktrees/api", "env/api", "a%20b+c/api"])
def test_place_of_the_project(serve, tmp_path, place):
    """Tries to lose the code because of the folders above the project."""
    check_double(write(tmp_path / place, {"main.py": APP, "requirements.txt": ""}), serve)


def test_project_behind_a_link(serve, tmp_path):
    """Tries to take the project's own files for outside files when its folder is reached through a link."""
    write(tmp_path / "real", {"main.py": APP, "requirements.txt": ""})
    (tmp_path / "link").symlink_to(tmp_path / "real")
    check_double(tmp_path / "link", serve, ("--app-dir", str(tmp_path / "link"), "main:app"))


def test_app_in_a_subfolder(serve, tmp_path):
    """Tries to give a path from the start folder in the run and to search it from the project folder."""
    folder = write(tmp_path / "mono", {"pyproject.toml": "", "backend/src/main.py": APP})
    check_double(folder, serve, run_in=folder / "backend" / "src")


# --- the app is not affected ---

def test_reading_does_not_run_the_file(dash):
    """Tries to have the file imported when its code is asked."""
    dash.add("effects.py", "import pathlib\npathlib.Path(__file__).with_name('was_run').touch()\n\ndef f():\n    return 1\n")
    assert dash.code("effects.py", "f", 4)["code"] == "def f():\n    return 1"
    assert not (dash.folder / "was_run").exists()


def test_app_answers_while_the_dashboard_is_asked(dash):
    """Tries to slow or break the app with many questions, good and bad, to the dashboard."""
    dash.add("steady.py", "def f():\n    return 1\n")
    with ThreadPoolExecutor(8) as pool:
        asked = [pool.submit(dash.ask, file, "secret", 1) for file in ["allowed.py", "../outside.py", "nothing.py"] * 20]
        answers = [dash.server.get("/call/steady/f") for _ in range(10)]
        assert {a.result().status_code for a in asked} == {200, 404}
    assert all(a.status_code == 200 and a.json() == {"value": 1} for a in answers)


def test_nothing_was_printed_as_an_error(dash):
    """Tries to fill the app's terminal with stack traces: bad questions are asked, then its output is read."""
    before = len(dash.server.err)
    for query in ["", "?file=%00&name=%00&line=x", "?file=../outside.py&name=secret&line=1", "?file=" + "a" * 5000 + ".py&name=f&line=1"]:
        dash.get("/api/code" + query)
    assert "Traceback" not in dash.server.err[before:]
