"""The statements of a function, read from its file and its code object: which lines they cover, which variables they use."""

from __future__ import annotations

import ast
import dis
import functools
import linecache
import re

from ...parse import parse
from .hide_secrets import hide

LONG_STATEMENT = 12                                              # lines


@functools.lru_cache(500)
def statements(filename: str) -> dict[int, tuple[int, int]]:
    """Each line of a file -> (first, last) line of the statement it belongs to."""
    tree = parse("".join(linecache.getlines(filename)))
    of_line: dict[int, tuple[int, int]] = {}
    for node in ast.walk(tree) if tree else ():
        if isinstance(node, ast.stmt):
            first, last = _lines_covered(node)
            for line in range(first, last + 1):
                if line not in of_line or of_line[line][0] < first:       # the innermost statement owns the line
                    of_line[line] = first, last
    return of_line


def _lines_covered(statement: ast.stmt) -> tuple[int, int]:
    """A block (if, for, with, def...) counts by its header only."""
    inside = [node for part in ("body", "orelse", "finalbody", "handlers", "cases") for node in getattr(statement, part, None) or []
              if hasattr(node, "lineno")]
    first = statement.lineno
    last = min(node.lineno for node in inside) - 1 if inside else statement.end_lineno or first
    return first, max(first, last)


@functools.lru_cache(2000)
def lines_of(code) -> dict:
    """own: the lines whose code is this function's, not a function written inside it; head: last line of its `def`, parameters included."""
    lines, first = statements(code.co_filename), code.co_firstlineno
    head = next((lines[line][1] for line in range(first, first + 60) if line in lines and lines[line][0] >= first), first)
    return {"own": sorted({line for _, _, line in code.co_lines() if line}), "head": head}


@functools.lru_cache(2000)
def variables(code) -> dict[int, tuple[str, ...]]:
    """First line of each statement -> the variables of the function it reads or writes, in order."""
    lines = statements(code.co_filename)
    used: dict[int, dict[str, None]] = {}
    for instruction in dis.get_instructions(code):
        line = instruction.positions and instruction.positions.lineno
        if not line or not ("FAST" in instruction.opname or "DEREF" in instruction.opname):
            continue
        first = lines.get(line, (line,))[0]
        names = instruction.argval if isinstance(instruction.argval, tuple) else (instruction.argval,)
        for name in names:
            if isinstance(name, str) and name != "__class__":
                used.setdefault(first, {})[name] = None
    return {first: tuple(names) for first, names in used.items()}


@functools.lru_cache(2000)
def statement(code, line: int) -> str:
    """The text of the statement on a line, without layout: it tells two `raise` of a function apart, and stays the same when the code moves."""
    first, last = statements(code.co_filename).get(line, (line, line))
    if last - first > LONG_STATEMENT:
        first = last = line
    text = "".join(linecache.getlines(code.co_filename)[first - 1:last])
    return hide(re.sub(r"\s+", " ", text).strip()[:300])
