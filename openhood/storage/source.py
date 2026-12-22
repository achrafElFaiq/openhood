"""Where the functions of a file are, and a mark of the code of each. A file is read when one of its functions has run."""

import ast
import hashlib
import tokenize
from pathlib import Path


def read(path: Path):
    """The syntax tree of a file, or None when it cannot be read."""
    try:
        return ast.parse(path.read_bytes())
    except (OSError, SyntaxError, ValueError, RecursionError):
        return None


def _defs(tree) -> list[tuple]:
    """[(first line, qualified name, nth of that name, its node)]: the first line is the one of its first decorator."""
    out, seen = [], {}

    def walk(node, prefix):
        for child in ast.iter_child_nodes(node):
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                name = prefix + child.name
                seen[name] = seen.get(name, 0) + 1
                line = min([child.lineno, *(d.lineno for d in child.decorator_list)])
                out.append((line, name, seen[name], child))
                walk(child, f"{name}.<locals>.")
            else:
                walk(child, f"{prefix}{child.name}." if isinstance(child, ast.ClassDef) else prefix)
    walk(tree, "")
    return out


def functions_of(tree) -> list[tuple]:
    """[(first line, qualified name, nth of that name, mark of its code)]: the mark ignores comments and layout."""
    return [(line, name, nth, hashlib.sha256(ast.dump(node).encode()).hexdigest()) for line, name, nth, node in _defs(tree)]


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

    def find(self, file: str, name: str, nth: int):
        """(line, mark) of a function; None when it is no longer there; (0, None) when the file cannot be read, as in the middle of an edit."""
        try:
            stat = (self.root / file).stat()
        except OSError:
            return None
        when = stat.st_mtime_ns, stat.st_size
        if self.known.get(file, (None,))[0] != when:
            tree = read(self.root / file)
            self.known[file] = when, tree and {(q, n): (line, mark) for line, q, n, mark in functions_of(tree)}
        functions = self.known[file][1]
        return (0, None) if functions is None else functions.get((name, nth))
