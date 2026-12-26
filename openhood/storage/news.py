"""Tells which facts are news: what the runs showed and the code does not already say."""

from __future__ import annotations

import ast
import re
import sys
from pathlib import Path

from ..parse import parse
from ..recording.details.describe_value import name_in_path
from .declared import Declared, types_of
from .source import functions_of, read


class KnownCode:
    """The project's files, each read once, when one of its functions has run."""

    def __init__(self, root: Path, files, started: float):
        self.root, self.files, self.started = root, files, started
        self.declared = Declared(self._files_of)
        self.functions: dict[tuple[str, int], tuple[str, int, str]] = {}      # (file, first line) -> (name, which one, mark of its code)
        self.files_read: set[str] = set()

    def function_at(self, file: str, line: int) -> tuple[str, int, str] | None:
        if file not in self.files_read:
            self._read(file)
        return self.functions.get((file, line))

    def functions_in(self, file: str) -> list[tuple[int, str, int, str]]:
        return [(line, *function) for (of, line), function in self.functions.items() if of == file]

    def shown(self, path: str | None) -> str | None:
        return self.files[path] if path else None

    def _read(self, file: str) -> None:
        self.files_read.add(file)
        changed, source = self.files.source(file)
        tree = parse(source)
        if tree is None:
            return
        self.declared.read(file, tree)
        if changed <= self.started:                              # edited since the start: not the code that runs
            self.functions.update({(file, line): function for line, *function in map(tuple, functions_of(tree))})

    def _files_of(self, cls: str) -> list[tuple]:
        """The project files that hold a class of this name, among the modules the app has imported."""
        files = set()
        for module in list(sys.modules.values()):
            found = getattr(module, "__dict__", {}).get(cls)
            if isinstance(found, type):
                files.add(self.shown(getattr(sys.modules.get(found.__module__), "__file__", None)))
        return [(file, tree) for file in sorted(files - {None}) if (tree := read(self.root / file))]


class News:
    """Marks the facts that the code already says (`declared`)."""

    def __init__(self, code: KnownCode, routes: dict):
        self.code, self.routes = code, routes                    # (method, path) -> what the code says about this route

    def look_at(self, db, which: str, values: tuple) -> None:
        rows = db.execute(f"""SELECT f.id, f.kind, f.place, f.type, f.number, f.declared, fn.file, fn.qualname, fn.nth, t.method,
                              t.path FROM fact f
                             LEFT JOIN function fn ON fn.id = f.function_id LEFT JOIN route t ON t.id = f.route_id
                             WHERE {which}""", values).fetchall()
        db.executemany("UPDATE fact SET declared = ? WHERE id = ?",
                       [(new, row[0]) for row in rows if (new := int(self._said(db, *row[1:5], row[6:9], row[9:]))) != row[5]])

    def _said(self, db, kind, place, type, number, function, route) -> bool:
        if kind == "call":
            return function[0] is None                           # a route runs its own function
        if kind not in ("input", "output"):
            return False
        if type == "empty":
            return True
        name, path = re.match(r"([^.\[{<]*)(.*)", place, re.S).groups()
        if function[0] is not None:
            given, back = self.code.declared.functions.get(tuple(function), ({}, []))
            return self.code.declared.says(back if kind == "output" else given.get(name, []), path, type)
        return self._said_by_route(db, self.routes.get(tuple(route)) or {}, name, path, type, number)

    def _said_by_route(self, db, about: dict, name: str, path: str, type: str, number: int) -> bool:
        says = self.code.declared.says
        if name == "query":
            return not path or path[1:] in map(name_in_path, about.get("query", ()))
        handler = self._handler(about)
        if name == "body" and not about.get("input"):            # several values in one body: each is an argument
            return handler is not None and self._said_by_an_argument(db, handler, path, type)
        if text := about.get("input" if name == "body" else "output") if not number or number < 300 else None:
            return says(types_of(ast.Constant(text)), path, type, True)
        if name == "response" and handler and number < 300:      # the same data as what its function returned
            return any(_without_classes(place)[6:] == path for place in _places(db, handler, "output"))
        return False

    def _said_by_an_argument(self, db, handler: tuple, path: str, type: str) -> bool:
        name, rest = re.match(r"\.?([^.\[{<]*)(.*)", path, re.S).groups()
        arguments = self.code.declared.functions.get(handler, ({}, []))[0]
        if name and self.code.declared.says(arguments.get(name, []), rest, type, True):
            return True
        return any(_without_classes(place) in (path[1:], re.match(r"[^.\[{<]*", place)[0] + path) for place in _places(db, handler, "input"))

    def _handler(self, about: dict) -> tuple[str, str, int] | None:
        """The function of the route: (file, name, which one)."""
        path, line, _ = about.get("function") or (None, None, None)
        file = self.code.shown(path)
        found = self.code.function_at(file, line) if file else None
        return found and (file, *found[:2])


def _places(db, function: tuple, kind: str) -> list[str]:
    return [place for place, in db.execute("SELECT place FROM fact WHERE kind = ? AND function_id = "
                                           "(SELECT id FROM function WHERE file = ? AND qualname = ? AND nth = ?)", (kind, *function))]


def _without_classes(place: str) -> str:
    return re.sub(r"<[^<>]*>", "", place)
