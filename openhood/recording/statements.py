"""The statements of a function, read from its file and its code object: which lines they cover, which variables they use."""

from __future__ import annotations

import ast
import dis
import functools
import linecache
import re

from .values import hide


@functools.lru_cache(500)
def statements(filename: str) -> dict[int, tuple[int, int]]:
    """Each line of a file -> (first, last) line of the statement it belongs to. A block (if, for, with, def...) counts by its header only."""
    try:
        tree = ast.parse("".join(linecache.getlines(filename)))
    except (SyntaxError, ValueError):
        return {}
    out = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.stmt):
            body = [x for f in ("body", "orelse", "finalbody", "handlers", "cases") for x in (getattr(node, f, None) or [])
                    if hasattr(x, "lineno")]
            a = node.lineno
            b = min(x.lineno for x in body) - 1 if body else (node.end_lineno or a)
            for line in range(a, max(a, b) + 1):
                if line not in out or out[line][0] < a:       # the innermost statement owns the line
                    out[line] = (a, max(a, b))
    return out


@functools.lru_cache(2000)
def lines_of(code) -> dict:
    """own: the lines whose code is this function's, not a function written inside it; head: last line of its `def`, parameters included."""
    spans, first = statements(code.co_filename), code.co_firstlineno
    head = next((spans[n][1] for n in range(first, first + 60) if n in spans and spans[n][0] >= first), first)
    return {"own": sorted({n for _, _, n in code.co_lines() if n}), "head": head}


@functools.lru_cache(2000)
def variables(code) -> dict[int, tuple[str, ...]]:
    """First line of each statement -> the variables of the function it reads or writes."""
    spans, out = statements(code.co_filename), {}
    for ins in dis.get_instructions(code):
        if ("FAST" in ins.opname or "DEREF" in ins.opname) and ins.positions and ins.positions.lineno:
            at = spans.get(ins.positions.lineno, (ins.positions.lineno,))[0]
            for name in ins.argval if isinstance(ins.argval, tuple) else (ins.argval,):
                if isinstance(name, str) and name != "__class__":
                    out.setdefault(at, {})[name] = None
    return {k: tuple(v) for k, v in out.items()}


@functools.lru_cache(2000)
def statement(code, line: int) -> str:
    """The statement on a line, without layout: it tells two `raise` of a function apart and stays the same when the code moves."""
    # the innermost statement: in a `try`, the line that raised, not the whole block
    a, b = statements(code.co_filename).get(line, (line, line))
    if b - a > 12:
        a = b = line
    return hide(re.sub(r"\s+", " ", "".join(linecache.getlines(code.co_filename)[a - 1:b])).strip()[:300])
