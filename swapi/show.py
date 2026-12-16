"""Values as text, for the panel of a step. Reads plain data only: no property, __repr__ or method of the project is called."""

from __future__ import annotations

import dataclasses
import datetime
import decimal
import enum
import re
import uuid
from pathlib import PurePath

TEXT, ITEMS, DEPTH, TOTAL = 2000, 20, 6, 8000                   # characters of one text, items of one list, nesting, characters in all
_SECRET = re.compile(r"password|passwd|secret|api_?key|authorization|cookie|credential|private_key|(^|_)(access|refresh|auth|bearer|id)?_?token$", re.I)
_PLAIN = (datetime.date, datetime.time, datetime.timedelta, uuid.UUID, decimal.Decimal, PurePath)


def show(value) -> str:
    out = _show(value, 0, "", frozenset())
    return out if len(out) <= TOTAL else out[:TOTAL] + f"… +{len(out) - TOTAL:,} characters"


def show_args(pairs) -> list[dict]:
    """[{name, value}] of a function's arguments."""
    return [{"name": k, "value": "•••" if _SECRET.search(k) and v else show(v)} for k, v in pairs]


def _fields(v) -> dict | None:
    """The data held by a Pydantic model, a dataclass or a plain object; None when it holds none."""
    try:
        d = object.__getattribute__(v, "__dict__")
    except AttributeError:
        return None
    return {k: x for k, x in d.items() if isinstance(k, str) and not k.startswith("_")}


def _show(v, depth: int, pad: str, above: frozenset) -> str:
    if v is None or type(v) in (bool, int, float, complex):
        return repr(v)
    if isinstance(v, enum.Enum):
        return f"{type(v).__name__}.{v._name_}"
    if isinstance(v, str):
        s = str.__str__(v)
        return repr(s) if len(s) <= TEXT else repr(s[:TEXT]) + f"… +{len(s) - TEXT:,} characters"
    if isinstance(v, (bytes, bytearray)):
        return f"<{len(v):,} bytes>"
    if type(v) in _PLAIN or isinstance(v, PurePath):
        return str(v)
    if isinstance(v, type):
        return f"<class {v.__name__}>"
    name = type(v).__name__
    if id(v) in above:
        return f"<{name}: already shown above>"
    if depth >= DEPTH:
        return f"<{name}>"
    above, inner = above | {id(v)}, pad + "  "

    def block(a: str, parts: list[str], b: str, rest: int = 0) -> str:
        if rest:
            parts = [*parts, f"… +{rest:,} more"]
        line = ", ".join(parts)
        if len(line) + len(pad) < 70 and "\n" not in line:
            return a + line + b
        return f"{a}\n" + "".join(f"{inner}{p},\n" for p in parts) + pad + b

    def pair(k, x, sep: str) -> str:
        hide = isinstance(k, str) and _SECRET.search(k) and isinstance(x, (str, bytes)) and x
        return f"{k if sep == '=' else _show(k, DEPTH, inner, above)}{sep}" + ("•••" if hide else _show(x, depth + 1, inner, above))

    if isinstance(v, dict):
        items = list(dict.items(v))
        return block("{", [pair(k, x, ": ") for k, x in items[:ITEMS * 2]], "}", max(0, len(items) - ITEMS * 2))
    if isinstance(v, (list, tuple, set, frozenset)):
        items = list(v) if type(v) in (list, tuple, set, frozenset) else [*(list.__iter__(v) if isinstance(v, list) else tuple.__iter__(v) if isinstance(v, tuple) else ())]
        if isinstance(v, tuple) and hasattr(type(v), "_fields"):
            return block(f"{name}(", [pair(k, x, "=") for k, x in zip(type(v)._fields, items)], ")")
        a, b = ("[", "]") if isinstance(v, list) else ("(", ")") if isinstance(v, tuple) else ("{", "}")
        return block(a, [_show(x, depth + 1, inner, above) for x in items[:ITEMS]], b, max(0, len(items) - ITEMS))
    data = hasattr(type(v), "model_fields") or hasattr(type(v), "__fields__") or dataclasses.is_dataclass(v)
    fields = _fields(v) if data else None                       # other objects (clients, sessions...) by their class only
    if fields is None:
        return f"<{name}>"
    items = [(k, x) for k, x in fields.items() if x is not None and not (isinstance(x, (dict, list)) and not x)]      # what is set
    return block(f"{name}(", [pair(k, x, "=") for k, x in items[:ITEMS * 2]], ")", max(0, len(items) - ITEMS * 2))
