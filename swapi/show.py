"""Values as text, for the panel of a step. Reads plain data only: no property, __repr__ or method of the project is called."""

from __future__ import annotations

import dataclasses
import datetime
import decimal
import enum
import re
import uuid
from itertools import islice
from pathlib import PurePath

TEXT, ITEMS, DEPTH, TOTAL = 2000, 20, 6, 8000                   # characters of one text, items of one list, nesting, characters in all
_NAMES = re.compile(r"password|passwd|pwd|passphrase|secret(?!ar)|credential|apikey|authorization|cookie|(private|access|stripe|signing|encryption)key|signature|jwt|ssn$|cardnumber|^cvv|^cvc|^dsn$|databaseurl|connectionstring|sessionid|(^|[a-z])token$|^otp$|^pin$")
_HIDE = [(re.compile(p, re.S), r) for p, r in (
    (r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*?(-----END [A-Z ]*PRIVATE KEY-----|$)", "•••"),
    (r"\beyJ[\w-]{8,}\.[\w-]{8,}\.[\w-]*", "•••"),                                                     # JWT
    (r"(?i)\b(bearer|basic)\s+[\w.~+/=-]{8,}", r"\1 •••"),
    (r"(?i)\b([a-z][a-z0-9+.-]*://[^\s:/@'\"]*):[^\s/@'\"]+@", r"\1:•••@"),                             # user:password@host
    (r"\b(sk|pk|rk)[-_][\w-]{12,}|\bgh[pousr]_\w{20,}|\bgithub_pat_\w{20,}|\bAKIA[0-9A-Z]{16}\b|\bxox[a-z]-[\w-]{10,}|\bAIza[\w-]{30,}", "•••"),
    (r"(?i)\b((?:[a-z]+[_-])*(?:password|passwd|pwd|secret|api[_-]?key|token|signature|sig|x-amz-[a-z-]+)['\"]?\s*[=:]\s*['\"]?)[^\s'\"&,;}•)]+", r"\1•••"))]
_PLAIN = (datetime.date, datetime.time, datetime.timedelta, uuid.UUID, decimal.Decimal, PurePath)


def secret(name) -> bool:
    """The name of something that must not be shown: api_key, X-Api-Key, stripeKey."""
    return isinstance(name, str) and bool(_NAMES.search(re.sub(r"[^a-z0-9]", "", name.lower())))


def hide(text: str) -> str:
    """Text without the secrets that can be recognised by their form. A secret written as plain words cannot be."""
    for rx, to in _HIDE:
        text = rx.sub(to, text)
    return text


def hide_data(v):
    """JSON data without the values of secret names."""
    if isinstance(v, dict):
        return {k: "•••" if secret(k) and x not in (None, "") else hide_data(x) for k, x in v.items()}
    if isinstance(v, list):
        return [hide_data(x) for x in v]
    return hide(v) if isinstance(v, str) else v


def show(value) -> str:
    try:
        out = hide(_show(value, 0, "", frozenset()))
    except Exception as e:                                         # an int too long to print: the project's function must not see it
        return f"<{type(value).__name__}: {type(e).__name__}>"
    return out if len(out) <= TOTAL else out[:TOTAL] + f"… +{len(out) - TOTAL:,} characters"


def show_args(pairs) -> list[dict]:
    """[{name, value}] of a function's arguments."""
    return [{"name": k, "value": "•••" if secret(k) and v else show(v)} for k, v in pairs]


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
        masked = secret(k) and x not in (None, "", b"")
        return f"{k if sep == '=' else _show(k, DEPTH, inner, above)}{sep}" + ("•••" if masked else _show(x, depth + 1, inner, above))

    if isinstance(v, dict):
        items = list(dict.items(v))
        return block("{", [pair(k, x, ": ") for k, x in items[:ITEMS * 2]], "}", max(0, len(items) - ITEMS * 2))
    if isinstance(v, (list, tuple, set, frozenset)):
        base = next(t for t in (list, tuple, set, frozenset) if isinstance(v, t))
        count, items = base.__len__(v), list(islice(base.__iter__(v), ITEMS))
        if isinstance(v, tuple) and hasattr(type(v), "_fields"):
            return block(f"{name}(", [pair(k, x, "=") for k, x in zip(type(v)._fields, items)], ")")
        a, b = ("[", "]") if isinstance(v, list) else ("(", ")") if isinstance(v, tuple) else ("{", "}")
        return block(a, [_show(x, depth + 1, inner, above) for x in items], b, max(0, count - ITEMS))
    data = hasattr(type(v), "model_fields") or hasattr(type(v), "__fields__") or dataclasses.is_dataclass(v)
    fields = _fields(v) if data else None                       # other objects (clients, sessions...) by their class only
    if fields is None:
        return f"<{name}>"
    items = [(k, x) for k, x in fields.items() if x is not None and not (isinstance(x, (dict, list)) and not x)]      # what is set
    return block(f"{name}(", [pair(k, x, "=") for k, x in items[:ITEMS * 2]], ")", max(0, len(items) - ITEMS * 2))
