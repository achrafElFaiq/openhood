"""What the Map shows after the code of the project was changed.

A call is written "caller > called"; a function that is not in shop.py has the name of its file: "main.buy > pay".
`shows(now, old)` compares ALL the calls of the project's functions
(those of the routes themselves are left out) with the two lists: what the code makes now, what only a previous code made.
"""
import http.client
import os
from concurrent.futures import ThreadPoolExecutor
from textwrap import dedent

import httpx
import pytest
from conftest import Server, clean_env, wait_for, write


def words(text):
    return {" ".join(part.split()) for part in text.split(",") if part.strip()}


class Project:
    """A project in a folder. Its app is started again each time its code must be loaded again."""

    def __init__(self, folder, data, files):
        self.folder, self.data, self.server, self.count = folder, data, None, 0
        write(folder, {name: dedent(source) for name, source in files.items()})

    def edit(self, before, after, file="shop.py"):
        path = self.folder / file
        source = path.read_text(encoding="utf-8")
        assert source.count(before) == 1, f"{before!r} is {source.count(before)} times in {file}"
        path.write_text(source.replace(before, after), encoding="utf-8")

    def put(self, source, file="shop.py"):
        (self.folder / file).write_text(dedent(source), encoding="utf-8")

    def start(self, *args):
        self.stop()
        self.count += 1
        logs = self.folder.parent / f"{self.folder.name}-server{self.count}"
        self.server = Server(self.folder, clean_env(self.data), logs, args or ("main:app",))
        self.server.up().ready()
        return self

    def stop(self):
        if self.server:
            self.server.kill()
        self.server = None

    def ask(self, *paths):
        """Request each path, then wait until all these runs are saved."""
        before = self.server.saved()["total"]
        for path in paths:
            assert self.server.get(path).status_code == 200, self.server.err[-2000:]
        wait_for(lambda: self.server.saved()["total"] >= before + len(paths), f"the runs of {paths}", limit=6)
        return self

    def run(self, *paths):
        """Load the code as it is in the files now, and request each path."""
        return self.start().ask(*paths)

    def json(self, path, **params):
        answer = httpx.get(self.server.dashboards()[-1] + path, params=params, trust_env=False, timeout=5)
        assert answer.status_code == 200, answer.text
        return answer.json()

    def route(self, path):
        return next(r["id"] for r in self.json("/api/known", route=0)["routes"] if r["path"] == path)

    def known(self, path=None):
        """/api/known of one route or of all, and {id: name} of its functions."""
        known = self.json("/api/known", route=self.route(path) if path else 0)
        return known, {f["id"]: ("" if f["file"] == "shop.py" else f["file"].removesuffix("py")) + f["qualname"]
                       for f in known["functions"]}

    def calls(self, path=None):
        """{"caller > called": old} of one route or of all. The caller is "route" for the route itself."""
        known, name = self.known(path)
        return {f"{'route' if c['a'] is None else name[c['a']]} > {name[c['b']]}": c["old"] for c in known["calls"]}

    def shows(self, now, old="", path=None):
        expected = {**dict.fromkeys(words(now), 0), **dict.fromkeys(words(old), 1)}
        seen = {}

        def same():
            seen.clear()
            seen.update({k: v for k, v in self.calls(path).items() if not k.startswith("route > ")})
            return seen == expected
        try:
            wait_for(same, "the calls", limit=2)
        except pytest.fail.Exception:
            pass
        assert seen == expected

    def panel(self, function, path=None):
        """(what it calls, who calls it, the whole answer) in the panel of one function."""
        id = next(id for id, name in self.known()[1].items() if name == function)
        answer = self.json("/api/function", id=id, route=self.route(path) if path else 0)
        return ({f["callee"] for f in answer["facts"] if f["kind"] == "call"},
                {c["qualname"] or c["route"] for c in answer["callers"]}, answer)


MAIN = """
from fastapi import FastAPI
from openhood import openhood
import shop

app = FastAPI()

@app.get("/buy")
def buy(n: int = 0):
    return shop.pay(n)

@app.get("/quote")
def quote():
    return shop.tax()

openhood(app, port=PORT)
"""

TAX = """
def tax():
    return 1

def fee():
    return 2

def gift():
    return 3

def pay(n):
    return tax()
"""

FEE = TAX.replace("return tax()", "return fee()")
BOTH = TAX.replace("return tax()", "return tax() + gift()")


@pytest.fixture
def project(tmp_path):
    """project(shop.py, other files...) writes a project; its app is ended after the test."""
    made = []

    def make(shop=TAX, **files):
        files = {name.replace("__", "/") + ".py": source for name, source in files.items()}
        made.append(Project(tmp_path / f"project{len(made)}", tmp_path / "data",
                            {"main.py": MAIN, "shop.py": shop, **files}))
        return made[-1]

    yield make
    for one in made:
        one.stop()


# ---------- one running app: its files are edited, it is never started again ----------

STILL_MAIN = """
from fastapi import Depends, FastAPI
from openhood import openhood
import shop, other

app = FastAPI()

def user():
    return shop.leaf(1)

def session():
    yield shop.leaf(1)

@app.get("/all")
async def everything(u=Depends(user), s=Depends(session)):
    shop.marker(), shop.price(1), shop.outer(), shop.down(2), shop.ping(2), shop.ranked(), shop.wrapped()
    shop.first_twin(), shop.twin(), list(shop.stream()), shop.sized(), other.price(1)
    cart = shop.Cart()
    cart.add(), cart.total
    cart.total = 1
    await shop.fetch()
    return {"value": 1}

openhood(app, port=PORT)
"""

STILL_SHOP = '''
import functools
from pydantic import BaseModel, field_validator

LIMIT = 10

def leaf(x):
    return x

def marker():
    return leaf(0)

def tax(x):
    return x

def price(amount, rate=2):
    """The price."""
    total = tax(amount) * rate
    label = "euro"
    return total

def outer():
    def inner():
        return leaf(20)
    return inner() + 21

def down(n):
    return down(n - 1) if n else 30

def ping(n):
    return pong(n - 1) if n else 40

def pong(n):
    return ping(n - 1) if n else 41

def by_size(x):
    return leaf(x) + 50

def ranked():
    return sorted([2, 1], key=by_size) + [51]

def noted(f):
    @functools.wraps(f)
    def wrapper():
        return f() or 60
    return wrapper

@noted
def wrapped():
    return leaf(61)

def twin():
    return leaf(70)

first_twin = twin

def twin():
    return tax(71)

def stream():
    yield leaf(80)

async def fetch():
    return leaf(90)

class Size(BaseModel):
    value: int

    @field_validator("value")
    @classmethod
    def checked(cls, value):
        return leaf(110)

def sized():
    return [Size(value=1), 111]

class Cart:
    size = 100

    def add(self):
        return leaf(101)

    @property
    def total(self):
        return leaf(102)

    @total.setter
    def total(self, value):
        tax(103)
'''

STILL_OTHER = """
def tax(x):
    return x

def price(amount, rate=2):
    return tax(amount)
"""


@pytest.fixture(scope="module")
def running(tmp_path_factory):
    folder = tmp_path_factory.mktemp("still")
    one = Project(folder / "project", folder / "data",
                  {"main.py": STILL_MAIN, "shop.py": STILL_SHOP, "other.py": STILL_OTHER})
    one.run("/all")
    one.first = {path: path.read_text() for path in one.folder.glob("*.py")}
    yield one
    one.stop()


@pytest.fixture
def still(running):
    """The running app, its files as they were when it started, before and after each test."""
    def as_before():
        for path, source in running.first.items():
            path.write_text(source)
    as_before()
    yield running
    as_before()


def old_after(still, *edits):
    """The calls that became old. `marker` is changed too: when it is old, the files were read again."""
    before = still.calls()
    assert set(before.values()) == {0}
    for edit in edits:
        still.edit(*edit)
    still.edit("return leaf(0)", "return leaf(5)")
    wait_for(lambda: still.calls().get("marker > leaf") == 1, "the change of marker", limit=3)
    after = still.calls()
    assert set(after) == set(before)
    return {call for call, old in after.items() if old} - {"marker > leaf"}


CHANGES = {
    "body": ("label = \"euro\"", "label = \"dollar\""),
    "same length": ("tax(amount) * rate", "tax(amount) + rate"),
    "1 and True": ("def price(amount, rate=2)", "def price(amount, rate=True)"),
    "2 and 2.0": ("def price(amount, rate=2)", "def price(amount, rate=2.0)"),
    "text and bytes": ("label = \"euro\"", "label = b\"euro\""),
    "new argument": ("def price(amount, rate=2)", "def price(amount, rate=2, more=0)"),
    "order of arguments": ("def price(amount, rate=2)", "def price(rate=2, amount=1)"),
    "keyword only": ("def price(amount, rate=2)", "def price(amount, *, rate=2)"),
    "default value": ("def price(amount, rate=2)", "def price(amount, rate=3)"),
    "annotation": ("def price(amount, rate=2)", "def price(amount: int, rate=2)"),
    "return annotation": ("def price(amount, rate=2)", "def price(amount, rate=2) -> int"),
    "annotation of a variable": ("total = tax", "total: int = tax"),
    "decorator": ("def price(amount, rate=2)", "@functools.cache\ndef price(amount, rate=2)"),
    "async": ("def price(amount, rate=2)", "async def price(amount, rate=2)"),
    "docstring": ('"""The price."""', '"""The price!"""'),
    "indentation that changes the meaning": ("    return total\n", "    if total:\n        return total\n"),
}


@pytest.mark.parametrize("before, after", CHANGES.values(), ids=CHANGES)
def test_a_changed_function_makes_its_calls_old(still, before, after):
    """Each kind of change of `price` must make its call old, and no other call."""
    assert old_after(still, (before, after)) == {"price > tax"}


NOT_CHANGES = {
    "comment inside": ("    label = ", "    # to do\n    label = "),
    "comment at the end of a line": ("* rate\n", "* rate  # to do\n"),
    "comment above": ("def price(", "# to do\ndef price("),
    "blank lines inside": ("    label = ", "\n\n    label = "),
    "arguments on several lines": ("def price(amount, rate=2)", "def price(\n    amount,\n    rate=2,\n)"),
    "spaces": ("tax(amount) * rate", "tax( amount )*rate"),
    "lines above": ("LIMIT = 10", "import os\n\n\nLIMIT = 10"),
    "a constant of the file": ("LIMIT = 10", "LIMIT = 20"),
    "a new function above": ("def price(", "def new():\n    return 1\n\ndef price("),
    "a function of the same name above": ("def twin():\n    return leaf(70)",
                                          "def twin():\n    return 1\n\ndef twin():\n    return leaf(70)"),
    "another class body": ("size = 100", "size = 200"),
    "the called function": ("def tax(x):\n    return x", "def tax(x):\n    return x + 1"),
}


@pytest.mark.parametrize("before, after", NOT_CHANGES.values(), ids=NOT_CHANGES)
def test_what_is_not_a_change_leaves_all_calls(still, before, after):
    """Comments, layout and code outside the callers must not make a call old."""
    assert old_after(still, (before, after)) == set()


def test_a_function_moved_in_its_file_is_not_changed(still):
    """Moves `price` from the top to the end of the file."""
    start, end = STILL_SHOP.index("def price"), STILL_SHOP.index("def outer")
    still.put(STILL_SHOP[:start] + STILL_SHOP[end:] + "\n\n" + STILL_SHOP[start:end])
    still.edit("return leaf(0)", "return leaf(5)")
    wait_for(lambda: still.calls()["marker > leaf"] == 1, "the change of marker", limit=3)
    assert {call for call, old in still.calls().items() if old} == {"marker > leaf"}


def test_windows_line_endings_and_another_indentation_are_layout(still):
    """Rewrites the whole file with CRLF and 8 spaces, as an editor or git can do."""
    changed = STILL_SHOP.replace("return leaf(0)", "return leaf(5)").replace("    ", "        ")
    (still.folder / "shop.py").write_bytes(changed.replace("\n", "\r\n").encode())
    wait_for(lambda: still.calls()["marker > leaf"] == 1, "the change of marker", limit=3)
    assert {call for call, old in still.calls().items() if old} == {"marker > leaf"}


KINDS = {
    "recursion": ("else 30", "else 31", {"down > down"}),
    "one of two functions calling each other": ("else 41", "else 42", {"pong > ping"}),
    "callback of sorted": ("leaf(x) + 50", "leaf(x) + 55", {"by_size > leaf"}),
    "caller of sorted": ("[51]", "[55]", {"ranked > by_size"}),
    "callback of a library": ("leaf(110)", "leaf(115)", {"Size.checked > leaf"}),
    "caller of a library": ("111]", "115]", {"sized > Size.checked"}),
    "decorated function": ("leaf(61)", "leaf(65)", {"wrapped > leaf"}),
    "wrapper of a decorator": ("f() or 60", "f() or 65", {"noted.<locals>.wrapper > wrapped"}),
    "first of two functions of one name": ("leaf(70)", "leaf(75)", {"twin > leaf"}),
    "second of two functions of one name": ("tax(71)", "tax(75)", {"twin > tax"}),
    "generator": ("leaf(80)", "leaf(85)", {"stream > leaf"}),
    "async function": ("leaf(90)", "leaf(95)", {"fetch > leaf"}),
    "method": ("leaf(101)", "leaf(105)", {"Cart.add > leaf"}),
    "property": ("leaf(102)", "leaf(105)", {"Cart.total > leaf"}),
    "setter of a property": ("tax(103)", "tax(105)", {"Cart.total > tax"}),
    "function around a nested one": ("inner() + 21", "inner() + 25", {"outer > outer.<locals>.inner"}),
}


@pytest.mark.parametrize("before, after, old", KINDS.values(), ids=KINDS)
def test_each_kind_of_function_is_followed_alone(still, before, after, old):
    """Changes one function of each kind: its own calls must be old, those of its neighbours not."""
    assert old_after(still, (before, after)) == old


def test_a_changed_nested_function_makes_its_calls_old(still):
    """The nested function is changed, the code around it is the same."""
    assert "outer.<locals>.inner > leaf" in old_after(still, ("leaf(20)", "leaf(25)"))


def test_two_functions_of_one_name_change_places(still):
    """The two `twin` are moved, one in the place of the other: neither is changed."""
    one, two = "def twin():\n    return leaf(70)", "def twin():\n    return tax(71)"
    assert old_after(still, (one, "HERE"), (two, one), ("HERE", two)) == set()


def test_same_name_in_two_files(still):
    """`price` is in two files: changing the one of other.py must not touch the one of shop.py."""
    assert old_after(still, ("return tax(amount)", "return tax(amount) + 1", "other.py")) == {"other.price > other.tax"}


def test_a_changed_dependency_makes_its_calls_old(still):
    """`session` is a dependency with a yield; the other dependency, `user`, is not changed."""
    assert old_after(still, ("yield shop.leaf(1)", "yield shop.leaf(2)", "main.py")) == {"main.session > leaf"}


def test_the_calls_of_a_route_are_never_old(still):
    """The handler is changed and no longer asks for its dependency `user`."""
    old = old_after(still, ("u=Depends(user), ", "", "main.py"))
    assert "main.everything > price" in old
    assert not [call for call in old if call.startswith("route > ")]


def test_a_removed_function_takes_its_calls_away_and_back(still):
    """`tax` is removed from the file, then put back: the calls to it leave, then return, all current."""
    before = still.calls()
    text = "def tax(x):\n    return x\n"
    still.edit(text, "")
    without = {call: 0 for call in before if not call.endswith("> tax")}
    wait_for(lambda: still.calls() == without, "no call to tax", limit=3)
    still.edit("def marker", text + "\ndef marker")
    wait_for(lambda: still.calls() == before, "all the calls again", limit=3)


def test_a_removed_file_takes_its_calls_away_and_back(still):
    """other.py is deleted, then written again."""
    before, path = still.calls(), still.folder / "other.py"
    path.unlink()
    without = {call: 0 for call in before if "other." not in call}
    wait_for(lambda: still.calls() == without, "no call of other.py", limit=3)
    path.write_text(STILL_OTHER)
    wait_for(lambda: still.calls() == before, "all the calls again", limit=3)


@pytest.mark.parametrize("broken", ["def price(:\n", "", "\0", "\udcff"],
                         ids=["syntax error", "empty", "null byte", "not utf-8"])
def test_a_file_broken_for_a_moment(still, broken):
    """While shop.py cannot be read the app and the dashboard must answer; after, all is as before."""
    before, path, saved = still.calls(), still.folder / "shop.py", still.server.saved()["total"]
    path.write_bytes(broken.encode("utf-8", "surrogateescape"))
    still.calls()
    assert still.server.get("/all").json() == {"value": 1}
    assert "Traceback" not in still.server.err
    wait_for(lambda: still.server.saved()["total"] > saved, "the run of /all")
    path.write_text(STILL_SHOP)
    wait_for(lambda: still.calls() == before, "all the calls again", limit=3)
    assert old_after(still) == set()


def test_a_changed_file_with_an_older_date(still):
    """The changed file has a date in the past, as after a copy or an unpacked archive."""
    path = still.folder / "shop.py"
    still.edit("return leaf(0)", "return leaf(5)")
    os.utime(path, (1_600_000_000, 1_600_000_000))
    wait_for(lambda: still.calls()["marker > leaf"] == 1, "the change of marker", limit=3)


def test_the_panel_follows_the_file(still):
    """`tax` was called by `price` and by the second `twin`; `price` is changed."""
    calls, callers, before = still.panel("tax")
    assert callers == {"price", "twin", "Cart.total"}
    still.edit("def price(amount, rate=2)", "def price(amount, rate=3)")
    wait_for(lambda: still.panel("tax")[1] == {"twin", "Cart.total"}, "the callers without price", limit=3)
    assert still.panel("price")[0] == set()
    assert still.panel("price")[1] == {"everything"}
    assert still.panel("tax")[2]["stats"] == before["stats"]


# ---------- the changed code runs: the app is started again ----------

def test_the_new_code_replaces_the_calls_of_the_old_one(project):
    """`pay` called `tax`, now calls `fee`, then `tax` again: each time only the calls of the code in the file count."""
    p = project(TAX).run("/buy")
    p.shows("main.buy > pay, pay > tax")
    p.put(FEE)
    p.shows("main.buy > pay", old="pay > tax")
    p.run("/buy")
    p.shows("main.buy > pay, pay > fee", old="pay > tax")
    p.put(TAX)
    p.shows("main.buy > pay, pay > tax", old="pay > fee")


def test_a_call_that_both_versions_make(project):
    """The changed code still calls `tax`: the call is old until a run makes it, then current for both versions."""
    p = project(TAX).run("/buy")
    p.put(BOTH)
    p.shows("main.buy > pay", old="pay > tax")
    p.run("/buy")
    p.shows("main.buy > pay, pay > tax, pay > gift")
    p.put(TAX)
    p.shows("main.buy > pay, pay > tax", old="pay > gift")


def test_many_versions_in_any_order(project):
    """Five versions run, one of them twice, then each is put back without a run."""
    versions = {TAX: "tax", FEE: "fee", BOTH: "tax gift",
                TAX.replace("return tax()", "return gift() + fee()"): "gift fee",
                TAX.replace("return tax()", "return tax() + fee() + gift()"): "tax fee gift"}
    p, order = project(), list(versions)
    for number in (0, 1, 2, 0, 3, 4):
        p.put(order[number])
        p.run("/buy")
    for number in (2, 0, 4, 1, 3, 0, 1):
        made = versions[order[number]].split()
        p.put(order[number])
        p.shows("main.buy > pay," + ",".join(f"pay > {name}" for name in made),
                old=",".join(f"pay > {name}" for name in {"tax", "fee", "gift"} - set(made)))


BRANCHES = """
def tax():
    return 1

def fee():
    return 2

def pay(n):
    if n:
        return tax()
    return fee()
"""


def test_paths_of_the_changed_code_come_back_one_by_one(project):
    """`pay` calls `tax` or `fee`: after a change, each is old until a run takes its path."""
    p = project(BRANCHES).run("/buy?n=1", "/buy?n=0")
    p.edit("if n:", "if n > 0:")
    p.run("/buy?n=1")
    p.shows("main.buy > pay, pay > tax", old="pay > fee")
    p.ask("/buy?n=0")
    p.shows("main.buy > pay, pay > tax, pay > fee")


def test_undo_brings_back_paths_of_different_runs(project):
    """The first code took its two paths in two runs of two processes; another version ran since."""
    p = project(BRANCHES).run("/buy?n=1")
    p.run("/buy?n=0")
    p.edit("return fee()", "return 0")
    p.run("/buy?n=0")
    p.shows("main.buy > pay", old="pay > tax, pay > fee")
    p.put(BRANCHES)
    p.shows("main.buy > pay, pay > tax, pay > fee")


def test_only_the_layout_differs_when_the_code_comes_back(project):
    """The first code is put back with comments and more lines."""
    p = project(TAX).run("/buy")
    p.put(FEE)
    p.run("/buy")
    p.put(TAX.replace("def pay(n):\n", "\n\n# pays\ndef pay(\n    n,\n):\n    # with tax\n"))
    p.shows("main.buy > pay, pay > tax", old="pay > fee")


def test_a_change_while_the_app_is_stopped(project):
    """The code is changed when nothing runs; the next start makes no request."""
    p = project(TAX).run("/buy")
    p.stop()
    p.put(FEE)
    p.start()
    p.shows("main.buy > pay", old="pay > tax")


def test_an_overload_added_and_removed(project):
    """`@overload` lines, which have the same name, are added above `pay`; this runs, then they are removed."""
    p = project(TAX).run("/buy")
    p.edit("def pay(n):", "from typing import overload\n\n@overload\ndef pay(n: int): ...\n\ndef pay(n):")
    p.run("/buy")
    p.shows("main.buy > pay, pay > tax")
    p.put(TAX)
    p.shows("main.buy > pay, pay > tax")


def test_a_change_right_after_the_answer(project):
    """The file is saved the moment the first request is answered: its run was made by the code before the change."""
    p = project(TAX).start()
    assert p.server.get("/buy").status_code == 200
    p.put(FEE)
    p.server.paths(1)
    p.shows("main.buy > pay", old="pay > tax")


def test_a_function_renamed_and_renamed_back(project):
    """`tax` becomes `vat` in the whole file, runs, and becomes `tax` again."""
    p = project(TAX).run("/buy")
    p.put(TAX.replace("tax", "vat"))
    p.run("/buy")
    p.shows("main.buy > pay, pay > vat")
    p.put(TAX)
    p.shows("main.buy > pay, pay > tax")


def test_a_function_moved_to_another_file_and_back(project):
    """`tax` moves to taxes.py, runs there, and comes back to shop.py."""
    text = "def tax():\n    return 1\n"
    p = project(TAX, taxes="").run("/buy")
    p.put("from taxes import tax\n" + TAX.replace(text, ""))
    p.put(text, "taxes.py")
    p.shows("main.buy > pay")
    p.run("/buy")
    p.shows("main.buy > pay, pay > taxes.tax")
    p.put(TAX)
    p.put("", "taxes.py")
    p.shows("main.buy > pay, pay > tax")


def test_switching_between_two_branches(project):
    """The two branches differ in three files, one of which exists in one branch only."""
    first = {"shop.py": "import prices\n\ndef pay(n):\n    return prices.price()\n",
             "prices.py": "import rates\n\ndef price():\n    return rates.rate()\n",
             "rates.py": "def rate():\n    return 1\n"}
    second = {"shop.py": "import prices\n\ndef pay(n):\n    return prices.price() + prices.extra()\n",
              "prices.py": "def price():\n    return extra()\n\ndef extra():\n    return 2\n"}

    def switch(files):
        for name in first:
            (p.folder / name).unlink(missing_ok=True)
        for name, source in files.items():
            p.put(source, name)

    in_first = "main.buy > pay, pay > prices.price, prices.price > rates.rate"
    in_second = "main.buy > pay, pay > prices.price, pay > prices.extra, prices.price > prices.extra"
    p = project()
    switch(first)
    p.run("/buy")
    p.shows(in_first)
    switch(second)
    p.run("/buy")
    p.shows(in_second)
    switch(first)
    p.shows(in_first)
    switch(second)
    p.shows(in_second)


def test_a_route_keeps_what_another_route_no_longer_reaches(project):
    """`tax` is called by both routes; only /buy goes through the changed `pay`."""
    p = project(TAX).run("/buy", "/quote")
    p.put(FEE)
    p.run("/buy")
    p.shows("main.buy > pay, pay > fee", old="pay > tax", path="/buy")
    p.shows("main.quote > tax", path="/quote")


def test_a_run_of_one_route_counts_for_the_other(project):
    """Both routes go through `pay`. After its change only /again runs: `pay > tax` is made by the code in the file."""
    p = project(TAX)
    p.edit("openhood(app", "@app.get('/again')\ndef again():\n    return shop.pay(1)\n\nopenhood(app", "main.py")
    p.run("/buy", "/again")
    p.put(BOTH)
    p.run("/again")
    assert p.calls()["pay > tax"] == 0
    assert p.calls()["pay > gift"] == 0


def test_the_panel_shows_current_calls_and_counts_all_runs(project):
    """`pay` ran twice with the first code and once with the second."""
    p = project(TAX).run("/buy", "/buy")
    p.put(FEE)
    p.run("/buy")
    calls, callers, answer = p.panel("pay", "/buy")
    assert (calls, callers) == ({"fee"}, {"buy"})
    assert (answer["stats"]["calls"], answer["stats"]["runs"], len(answer["recent"])) == (3, 3, 3)
    calls, callers, answer = p.panel("tax", "/buy")
    assert (callers, answer["stats"]["calls"]) == (set(), 2)


def test_errors_of_the_previous_code_are_still_counted(project):
    """The first code raised an error; the changed one does not."""
    p = project(TAX.replace("return tax()", "try:\n        int('x')\n    except ValueError:\n        return tax()"))
    p.edit("def fee():\n    return 2", "def fee():\n    raise KeyError('x')")
    p.edit("int('x')", "fee()")
    p.edit("except ValueError", "except KeyError")
    p.run("/buy")
    before = p.panel("fee")[2]
    assert before["stats"]["raised"] == 1 and before["errors"]
    p.put(TAX)
    p.run("/buy")
    after = p.panel("fee")[2]
    assert (after["stats"], after["errors"]) == (before["stats"], before["errors"])


def test_recursion_after_a_change(project):
    """Two functions call each other; one of them stops doing it."""
    source = TAX + "\ndef even(n):\n    return n == 0 or odd(n - 1)\n\ndef odd(n):\n    return n > 0 and even(n - 1)\n"
    source = source.replace("return tax()", "return even(4)")
    p = project(source).run("/buy")
    p.shows("main.buy > pay, pay > even, even > odd, odd > even")
    p.edit("n > 0 and even(n - 1)", "n % 2 == 1")
    p.run("/buy")
    p.shows("main.buy > pay, pay > even, even > odd", old="odd > even")


def test_several_requests_at_once_after_a_change(project):
    """40 requests to two async paths of one changed function, 10 at a time."""
    source = """
        import asyncio

        async def tax():
            await asyncio.sleep(0.01)

        async def fee():
            await asyncio.sleep(0.01)

        async def pay(n):
            await asyncio.sleep(0)
            await (tax() if n else fee())
    """
    p = project(source)
    p.edit("def buy(n: int = 0):\n    return shop.pay(n)", "async def buy(n: int = 0):\n    await shop.pay(n)", "main.py")
    p.run("/buy?n=1", "/buy?n=0")
    p.edit("if n else", "if n == 1 else")
    p.start()
    with ThreadPoolExecutor(10) as pool:
        assert {a.status_code for a in pool.map(lambda i: p.server.get(f"/buy?n={i % 2}"), range(40))} == {200}
    p.shows("main.buy > pay, pay > tax, pay > fee")
    p.put(dedent(source))
    p.shows("main.buy > pay, pay > tax, pay > fee")


def test_uvicorn_reload(project):
    """With --reload nobody restarts anything: change, request, undo."""
    p = project(TAX).start("main:app", "--reload")
    p.ask("/buy")

    def reloaded(source, answer, times):
        p.put(source)
        wait_for(lambda: len(p.server.dashboards()) >= times and p.server._ask(p.server.url, "/quote"), "the reload")
        wait_for(lambda: p.server._ask(p.server.dashboards()[-1], "/api/live"), "the dashboard")
        assert p.server.get("/buy").json() == answer

    p.shows("main.buy > pay, pay > tax", path="/buy")
    reloaded(FEE, 2, 2)
    p.shows("main.buy > pay, pay > fee", old="pay > tax", path="/buy")
    reloaded(TAX, 1, 3)
    p.shows("main.buy > pay, pay > tax", old="pay > fee", path="/buy")


def test_calls_stay_known_when_their_runs_are_gone(project):
    """Two versions run, then more than 10,000 other requests push these runs out of the file."""
    p = project(TAX)
    p.edit("openhood(app", "@app.get('/none')\nasync def none():\n    return 1\n\nopenhood(app", "main.py")
    p.run("/buy")
    p.put(FEE)
    p.run("/buy")
    dashboard = p.server.dashboards()[0]
    first_runs = [run["id"] for run in p.server.saved()["runs"]]
    assert len(first_runs) == 2

    def gone():
        link = http.client.HTTPConnection("127.0.0.1", p.server.port)
        for _ in range(500):
            link.request("GET", "/none")
            link.getresponse().read()
        return not any(p.server._ask(dashboard, f"/api/saved?id={id}") for id in first_runs)

    wait_for(gone, "the end of the first runs", limit=60)
    p.shows("main.buy > pay, pay > fee", old="pay > tax")
    p.put(TAX)
    p.shows("main.buy > pay, pay > tax", old="pay > fee")
    p.start()
    p.shows("main.buy > pay, pay > tax", old="pay > fee")
