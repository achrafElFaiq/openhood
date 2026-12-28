"""What a value is made of, without the value: a set of (path, type), such as ("return.items[].price", "float").

It tells when a function starts to give something new. Lengths, order and values say nothing about that.
Only plain data is read: no property, `__repr__` or `__iter__` of the project is called.
"""

from __future__ import annotations

import datetime
import decimal
import enum
import re
import uuid
from itertools import islice
from pathlib import PurePath
from typing import NamedTuple

from .show_value import data_of

MAX_DEPTH = 8
MAX_ITEMS = 200                                                  # read in one container
MAX_VALUES = 600                                                 # read in all
MAX_NAMES = 50                                                   # learned at one place
ABSENT = "absent"                                                # the field was missing once: it is optional
_PLAIN = (enum.Enum, datetime.datetime, datetime.date, datetime.time, datetime.timedelta, uuid.UUID, decimal.Decimal)
_BASIC = (bool, int, float, str, bytes)
_CONTAINERS = (list, tuple, set, frozenset)
_IDENTIFIER = re.compile(                                        # a number, a UUID, a date, an email, `user_12ab34`, a sentence...
    r"^(\d+|[0-9a-f]{12,}|[0-9a-f]{8}-[0-9a-f-]{27}|\d{4}-\d\d-\d\d.*|.*@.*\..*|[a-z]{1,8}[_-](?=\w*\d)\w{6,}|.*[\s/:].*|.{41,})$", re.I)


class Around(NamedTuple):
    """What contains the value that is looked at. In a tree, every level is described as the first one."""
    depth: int = 0
    objects: frozenset = frozenset()                             # their ids
    dictionaries: dict = {}                                      # last name of a path -> (path, names) of the one that contains it
    classes: dict = {}                                           # name of a class -> place of the object that contains it
    is_in_a_tree: bool = False


def shape(value, root: str) -> tuple[set, dict]:
    """(facts, names): facts = {(path, type)}, names = {place of an object: the names of its fields}."""
    description = _Description()
    description.look_at(value, root, Around())
    return description.facts, description.names


class _Description:
    def __init__(self):
        self.facts: set[tuple[str, str]] = set()
        self.names: dict[str, set[str]] = {}
        self.values_left = MAX_VALUES

    def look_at(self, value, path: str, around: Around) -> None:
        self.values_left -= 1
        if self.values_left < 0:
            return
        if word := _simple(value) or (id(value) in around.objects and "cycle"):
            self.facts.add((path, word))
            return
        if around.depth > MAX_DEPTH:
            if not around.is_in_a_tree:
                self.facts.add((path, "…"))
            return
        around = around._replace(depth=around.depth + 1, objects=around.objects | {id(value)})
        kind = type(value)                                       # `isinstance` would ask the value for its __class__
        if issubclass(kind, dict):
            self._dictionary(value, path, around)
        elif issubclass(kind, tuple) and hasattr(kind, "_fields"):
            self.facts.add((path, _name(kind)))
            self._fields(f"{path}<{_name(kind)}>", list(zip(kind._fields, tuple.__iter__(value))), around)
        elif container := next((base for base in _CONTAINERS if issubclass(kind, base)), None):
            self.facts.add((path, container.__name__))
            for item in islice(container.__iter__(value), MAX_ITEMS):
                self.look_at(item, path + "[]", around)
        else:
            self._object(value, path, around)

    def _dictionary(self, value, path: str, around: Around) -> None:
        items = list(islice(dict.items(value), MAX_ITEMS))
        if not items:
            self.facts.add((path, "object{}"))                   # says nothing about the names
        elif _names_are_data([key for key, _ in items]):
            kinds = sorted({"str" if issubclass(type(key), str) else type(key).__name__ for key, _ in items})
            self.facts.add((path, f"map[{'|'.join(kinds)}]"))
            for _, held in items:
                self.look_at(held, path + "{}", around)
        else:
            last_name = re.sub(r"\[\]|\{\}", "", path).rsplit(".", 1)[-1]
            names = {key for key, _ in items}
            above = around.dictionaries.get(last_name)
            if above and above[1] & names:
                path, around = above[0], around._replace(is_in_a_tree=True)
            else:
                around = around._replace(dictionaries={**around.dictionaries, last_name: (path, names)})
            self.facts.add((path, "object"))
            self._fields(path, items, around)

    def _object(self, value, path: str, around: Around) -> None:
        name = _name(type(value))
        self.facts.add((path, name))
        fields = data_of(value)
        if fields is None:
            return
        place = f"{path}<{name}>"
        if above := around.classes.get(name):
            place, around = above, around._replace(is_in_a_tree=True)
        else:
            around = around._replace(classes={**around.classes, name: place})
        self._fields(place, list(islice(fields.items(), MAX_ITEMS)), around)

    def _fields(self, place: str, items: list, around: Around) -> None:
        names = {name_in_path(name) for name, _ in items}
        if place in self.names:                                  # several items of a list: a name that not all have is optional
            self.facts.update((f"{place}.{name}", ABSENT) for name in self.names[place] ^ names)
            names |= self.names[place]
        self.names[place] = names
        for name, held in items:
            self.look_at(held, f"{place}.{name_in_path(name)}", around)


def _simple(value) -> str | None:
    """The word for a value that contains no other one. None for the others."""
    kind = type(value)
    if value is None:
        return "null"
    if issubclass(kind, _PLAIN):
        return _name(kind)
    for basic in _BASIC:
        if issubclass(kind, basic):
            return basic.__name__
    if issubclass(kind, PurePath):
        return "Path"
    return "class" if issubclass(kind, type) else None


def _name(kind: type) -> str:
    return kind.__qualname__.replace("<locals>.", "")


def name_in_path(name) -> str:
    """The name of a field, without the characters that separate the parts of a path: `a.b` is `a%2Eb`. The page writes it back."""
    return re.sub(r"[%.\[\]{}<>]", lambda found: f"%{ord(found[0]):02X}", str(name))


def _names_are_data(keys: list) -> bool:
    """{"user_12ab34": ..., "user_56cd78": ...}: the names change with each request, they are not fields."""
    if any(not issubclass(type(key), str) for key in keys):
        return True
    return sum(bool(_IDENTIFIER.match(key)) for key in keys) * 2 > len(keys)


# ------------------------------------------------------------------ comparing with what was known
def learn(known: set, seen: tuple[set, dict]) -> set:
    """Everything that `seen` shows, given what was `known` about the same thing: a name missing now, or missing before, is optional."""
    facts, names = set(seen[0]), seen[1]
    for place, now in names.items():
        before = {_first_name(path, place) for path, _ in known if path.startswith(place + ".")}
        owner, _, kind = place[:-1].rpartition("<") if place.endswith(">") else (place, "", "object")
        optional = before - now
        if (owner, kind) in known:
            optional |= now - before
        facts |= {(f"{place}.{name}", ABSENT) for name in optional}
        if kind == "object" and len(before | now) > MAX_NAMES:   # names nobody can tell from fields: learn no more of them
            too_many = set(sorted(now - before)[max(0, MAX_NAMES - len(before)):])
            facts = {(path, word) for path, word in facts if not (path.startswith(place + ".") and _first_name(path, place) in too_many)}
    return facts


def _first_name(path: str, place: str) -> str:
    """The field of `place` that a path goes through."""
    return re.split(r"[.\[<{]", path[len(place) + 1:], maxsplit=1)[0]
