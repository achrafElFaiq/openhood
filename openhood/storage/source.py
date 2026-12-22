"""Where the functions of a file are, and a mark of the code of each. A file is read when one of its functions has run."""

import ast
import hashlib
import tokenize
from pathlib import Path

from ..parse import parse


def read(path: Path):
    """The syntax tree of a file, or None when it cannot be read."""
    try:
        return parse(path.read_bytes())
    except (OSError, ValueError):
        return None


def _defs(tree) -> list[tuple]:
    """[(first line, qualified name, nth of that name, its node)]: the first line is the one of its first decorator."""
    out, seen = [], {}

    def walk(node, prefix, shared=()):
        for child in ast.iter_child_nodes(node):
            if isinstance(child, ast.expr):                        # no function is written in an expression
                continue
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                name = child.name if child.name in shared else prefix + child.name
                seen[name] = seen.get(name, 0) + 1
                line = min([child.lineno, *(d.lineno for d in child.decorator_list)])
                out.append((line, name, seen[name], child))
                walk(child, f"{name}.<locals>.", _globals(child))
            elif isinstance(child, ast.ClassDef):
                walk(child, f"{child.name}." if child.name in shared else f"{prefix}{child.name}.")
            else:
                walk(child, prefix, shared)
    walk(tree, "")
    return out


def _globals(function) -> set[str]:
    """The names this function declares `global`: Python names what it defines under them as if it were outside."""
    names, todo = set(), list(function.body)
    while todo:
        node = todo.pop()
        if isinstance(node, ast.Global):
            names.update(node.names)
        elif not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.expr)):
            todo.extend(ast.iter_child_nodes(node))
    return names


def _mark(node) -> str:
    try:
        return hashlib.sha256(ast.dump(node).encode()).hexdigest()
    except RecursionError:
        return "too deep"


def functions_of(tree) -> list[tuple]:
    """[(first line, qualified name, nth of that name, mark of its code)]: the mark ignores comments and layout."""
    return [(line, name, nth, _mark(node)) for line, name, nth, node in _defs(tree)]


def places(before: list[tuple], marks: set[tuple], now: dict) -> dict:
    """Functions of one name in a file: function -> its place among them now. Its code tells which one it is, else the place it had.
    before: [(function, the place it had)]; marks: {(function, a mark it had)}; now: place -> mark."""
    found = {}
    for same_place in (True, False):
        for place, mark in now.items():
            for function, old in before:
                if function not in found and place not in found.values() and (old == place or not same_place) and (function, mark) in marks:
                    found[function] = place
    for function, old in before:                                   # its code was changed
        if function not in found and old in now and old not in found.values():
            found[function] = old
    return found


def code_of(path: Path, name: str, line: int) -> dict | None:
    """The code of the function whose first line, or first decorator, is this one; when the file was edited since, of the only one of its name.
    `skipped`: the lines of its decorators, which are left out."""
    tree = read(path)
    if tree is None:
        return None
    named = [(first, node) for first, q, _, node in _defs(tree) if q == name]
    found = [x for x in named if x[0] == line] or (named if len(named) == 1 else [])
    if not found:
        return None
    first, node = found[0]
    with tokenize.open(path) as f:
        lines = f.read().split("\n")
    return {"skipped": node.lineno - first, "code": "\n".join(lines[node.lineno - 1:node.end_lineno])}


class Source:
    """The files as they are now. A file is read again only when it has changed."""

    def __init__(self, root: Path):
        self.root, self.known = root, {}

    def find(self, file: str, name: str) -> dict | None:
        """The functions of this name: place among them -> (line, mark). None when the file cannot be read, as in the middle of an edit."""
        try:
            stat = (self.root / file).stat()
        except OSError:
            return {}
        when = stat.st_mtime_ns, stat.st_size
        if self.known.get(file, (None,))[0] != when:
            tree = read(self.root / file)
            functions = None if tree is None else {}
            for line, q, nth, mark in functions_of(tree) if tree else ():
                functions.setdefault(q, {})[nth] = line, mark
            self.known[file] = when, functions
        functions = self.known[file][1]
        return None if functions is None else functions.get(name, {})
