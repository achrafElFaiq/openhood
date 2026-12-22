"""Where the functions of a file are, and a mark of the code of each. A file is read when one of its functions has run."""

import ast
import hashlib
from pathlib import Path


def read(path: Path):
    """The syntax tree of a file, or None when it cannot be read."""
    try:
        return ast.parse(path.read_text(encoding="utf-8", errors="replace"))
    except (OSError, SyntaxError, ValueError, RecursionError):
        return None


def functions_of(tree) -> list[tuple]:
    """[(first line, qualified name, nth of that name, mark of its code)]: the mark ignores comments and layout."""
    out, seen = [], {}

    def walk(node, prefix):
        for child in ast.iter_child_nodes(node):
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                name = prefix + child.name
                seen[name] = seen.get(name, 0) + 1
                line = min([child.lineno, *(d.lineno for d in child.decorator_list)])
                out.append((line, name, seen[name], hashlib.sha256(ast.dump(child).encode()).hexdigest()))
                walk(child, f"{name}.<locals>.")
            else:
                walk(child, f"{prefix}{child.name}." if isinstance(child, ast.ClassDef) else prefix)
    walk(tree, "")
    return out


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
