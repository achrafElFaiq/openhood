"""A value as text, for the panel of a function. Only plain data is read: no property, `__repr__` or method of the project is called."""

from __future__ import annotations

import dataclasses
import datetime
import decimal
import enum
import uuid
from itertools import islice
from pathlib import PurePath

from .hide_secrets import MASK, hide, is_blank, is_secret_name

MAX_TEXT = 2000                                                  # characters of one text
MAX_ITEMS, MAX_FIELDS = 20, 40                                   # of one list, of one dictionary or object
MAX_DEPTH = 6
MAX_SHOWN = 8000                                                 # characters in all
LINE = 70                                                        # what is longer is laid out on several lines
_PLAIN = (datetime.date, datetime.time, datetime.timedelta, uuid.UUID, decimal.Decimal)
_CONTAINERS = {list: "[]", tuple: "()", set: "{}", frozenset: "{}"}


def show(value, found_secret=lambda name, value: None) -> str:
    """`found_secret(name, value)` is told about each value hidden because of its name."""
    try:
        text = hide(_Writer(found_secret).write(value, 0, frozenset()))
    except Exception as error:                                   # an int too long to print: the project's function must not see it
        return f"<{type(value).__name__}: {type(error).__name__}>"
    return text if len(text) <= MAX_SHOWN else f"{text[:MAX_SHOWN]}… +{len(text) - MAX_SHOWN:,} characters"


def show_args(arguments, found_secret=lambda name, value: None) -> list[dict]:
    """[(name, value)] -> [{name, value as text}]"""
    return [{"name": name, "value": MASK if is_secret_name(name) and not is_blank(value) else show(value, found_secret)}
            for name, value in arguments]


class _Writer:
    def __init__(self, found_secret):
        self.found_secret = found_secret

    def write(self, value, depth: int, above: frozenset) -> str:
        """`above`: the objects that contain this one. An object can contain itself."""
        text = _simple(value)
        if text is not None:
            return text
        if id(value) in above:
            return f"<{type(value).__name__}: already shown above>"
        if depth >= MAX_DEPTH:
            return f"<{type(value).__name__}>"
        above = above | {id(value)}
        kind = type(value)                                       # `isinstance` would ask the value for its __class__
        if issubclass(kind, dict):
            return self._dictionary(value, depth, above)
        for container in _CONTAINERS:
            if issubclass(kind, container):
                return self._container(value, container, depth, above)
        return self._object(value, depth, above)

    def _dictionary(self, value, depth, above) -> str:
        items = list(dict.items(value))
        shown = [f"{self.write(key, MAX_DEPTH, above)}: {self._held_by(key, held, depth, above)}" for key, held in items[:MAX_FIELDS]]
        return _lay_out("{", shown, "}", depth, len(items) - MAX_FIELDS)

    def _container(self, value, container: type, depth, above) -> str:
        count, items = container.__len__(value), list(islice(container.__iter__(value), MAX_ITEMS))
        opens, closes = _CONTAINERS[container]
        if container is tuple and hasattr(type(value), "_fields"):
            return self._fields(value, zip(type(value)._fields, items), depth, above)
        if container is tuple and _is_secret_header(items):
            name, secret = items
            self.found_secret(_text(name), secret)
            return _lay_out(opens, [self.write(name, depth + 1, above), MASK], closes, depth)
        return _lay_out(opens, [self.write(item, depth + 1, above) for item in items], closes, depth, count - MAX_ITEMS)

    def _object(self, value, depth, above) -> str:
        """A Pydantic model or a dataclass, with the fields that are set. The others (clients, sessions...) by their class only."""
        fields = data_of(value)
        if fields is None:
            return f"<{type(value).__name__}>"
        are_set = [(name, held) for name, held in fields.items() if held is not None and not (type(held) in (dict, list) and not held)]
        return self._fields(value, are_set[:MAX_FIELDS], depth, above, len(are_set) - MAX_FIELDS)

    def _fields(self, value, fields, depth, above, more: int = 0) -> str:
        shown = [f"{name}={self._held_by(name, held, depth, above)}" for name, held in fields]
        return _lay_out(f"{type(value).__name__}(", shown, ")", depth, more)

    def _held_by(self, name, value, depth, above) -> str:
        if is_secret_name(name) and not is_blank(value):
            self.found_secret(name, value)
            return MASK
        return self.write(value, depth + 1, above)


def _simple(value) -> str | None:
    """The text of a value that contains no other one. None for the others."""
    kind = type(value)
    if value is None or kind in (bool, int, float, complex):
        return repr(value)
    if issubclass(kind, enum.Enum):
        return f"{kind.__name__}.{value._name_}"
    if issubclass(kind, str):
        text = str.__str__(value)
        shown = _quoted(text[:MAX_TEXT])
        return shown if len(text) <= MAX_TEXT else f"{shown}… +{len(text) - MAX_TEXT:,} characters"
    if issubclass(kind, (bytes, bytearray)):
        return f"<{len(value):,} bytes>"
    if kind in _PLAIN or issubclass(kind, PurePath):
        return str(value)
    if issubclass(kind, type):
        return f"<class {value.__name__}>"
    return None


def _quoted(text: str) -> str:
    """As Python writes it. `\\n` before a secret would look like a part of it: it is hidden before."""
    quoted = repr(text)
    return repr(hide(text)) if "\\" in quoted else quoted


def _lay_out(opens: str, parts: list[str], closes: str, depth: int, more: int = 0) -> str:
    """On one line when it is short, else one part per line."""
    if more > 0:
        parts = [*parts, f"… +{more:,} more"]
    margin, line = "  " * depth, ", ".join(parts)
    if len(line) + len(margin) < LINE and "\n" not in line:
        return opens + line + closes
    return f"{opens}\n" + "".join(f"{margin}  {part},\n" for part in parts) + margin + closes


def data_of(value) -> dict | None:
    """The fields of a Pydantic model or a dataclass. None for any other object."""
    kind = type(value)
    if not (hasattr(kind, "model_fields") or hasattr(kind, "__fields__") or dataclasses.is_dataclass(kind)):
        return None
    try:
        held = object.__getattribute__(value, "__dict__")
    except AttributeError:
        return None
    return {name: field for name, field in held.items() if issubclass(type(name), str) and not name.startswith("_")}


def _is_secret_header(items: list) -> bool:
    """(name, value), as the headers of a request are kept."""
    return len(items) == 2 and is_secret_name(_text(items[0])) and not is_blank(items[1])


def _text(name):
    return name.decode("latin-1") if type(name) is bytes else name
