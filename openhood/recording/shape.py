"""What a value is made of, without the value: {(path, type)}. Lengths, order and values say nothing new about a function.

Reads plain data only: no property, __repr__ or __iter__ of the project is called.
"""

from __future__ import annotations

import dataclasses
import datetime
import decimal
import enum
import re
import uuid
from itertools import islice
from pathlib import PurePath

# nesting, items read of one container, names learned at one place, values read in all
DEPTH, ITEMS, KEYS, BUDGET = 8, 200, 50, 600
ABSENT = "absent"                                                # the field was missing once: it is optional
_PLAIN = (datetime.datetime, datetime.date, datetime.time, datetime.timedelta, uuid.UUID, decimal.Decimal)
_ID = re.compile(r"^(\d+|[0-9a-f]{12,}|[0-9a-f]{8}-[0-9a-f-]{27}|\d{4}-\d\d-\d\d.*|.*@.*\..*|[a-z]{1,8}[_-](?=\w*\d)\w{6,}|.*[\s/:].*|.{41,})$", re.I)


def _data(v) -> dict | None:
    """The fields of a Pydantic model or a dataclass, None for anything else."""
    t = type(v)
    if not (hasattr(t, "model_fields") or hasattr(t, "__fields__") or dataclasses.is_dataclass(t)):
        return None
    try:
        d = dict(object.__getattribute__(v, "__dict__"))
    except AttributeError:
        return {}
    return {k: x for k, x in d.items() if isinstance(k, str) and not k.startswith("_")}


def shape(value, root: str) -> tuple[set, dict]:
    """(facts, names): facts = {(path, type)}, names = {place of an object: the names of its fields}."""
    facts: set = set()
    names: dict[str, set] = {}
    left = BUDGET

    def fields(place, items, go):
        new = {str(k).replace(".", "_") for k, _ in items}
        if place in names:                                         # several items of a list: a name that not all have is optional
            facts.update((f"{place}.{k}", ABSENT) for k in names[place] ^ new)
            names[place] |= new
        else:
            names[place] = new
        for k, x in items:
            go(x, f"{place}.{str(k).replace('.', '_')}")

    def walk(v, path, depth, above, via):
        nonlocal left
        left -= 1
        if left < 0:
            return
        put = lambda t: facts.add((path, t))                       # noqa: E731
        if v is None:
            return put("null")
        name = type(v).__qualname__.replace("<locals>.", "")
        if isinstance(v, (enum.Enum, *_PLAIN)):
            return put(name)
        for t in (bool, int, float, str, bytes):
            if isinstance(v, t):
                return put(t.__name__)
        if isinstance(v, PurePath):
            return put("Path")
        if isinstance(v, type):
            return put("class")
        if id(v) in above:
            return put("cycle")
        if depth > DEPTH:
            return None if via.get("folded") else put("…")
        above = above | {id(v)}
        if isinstance(v, dict):
            items = list(islice(dict.items(v), ITEMS))
            if not items:
                return put("object{}")                             # says nothing about the names
            # names that are data
            if any(not isinstance(k, str) for k, _ in items) or sum(bool(_ID.match(k)) for k, _ in items) * 2 > len(items):
                put(f"map[{'|'.join(sorted({'str' if isinstance(k, str) else type(k).__name__ for k, _ in items}))}]")
                for _, x in items:
                    walk(x, path + "{}", depth + 1, above, via)
                return
            last, own = re.sub(r"\[\]|\{\}", "", path).rsplit(".", 1)[-1], {k for k, _ in items}
            if (old := via.get(("key", last))) and old[1] & own:   # a tree: every level is the first one
                path, via = old[0], {**via, "folded": True}
            else:
                via = {**via, ("key", last): (path, own)}
            facts.add((path, "object"))
            return fields(path, items, lambda x, p: walk(x, p, depth + 1, above, via))
        if isinstance(v, tuple) and hasattr(type(v), "_fields"):
            put(name)
            return fields(f"{path}<{name}>", list(zip(type(v)._fields, tuple.__iter__(v))),
                          lambda x, p: walk(x, p, depth + 1, above, via))
        if isinstance(v, (list, tuple, set, frozenset)):
            base = next(t for t in (list, tuple, set, frozenset) if isinstance(v, t))
            put(base.__name__)
            for x in islice(base.__iter__(v), ITEMS):
                walk(x, path + "[]", depth + 1, above, via)
            return
        put(name)
        if (d := _data(v)) is None:
            return
        place = f"{path}<{name}>"
        if old := via.get(("class", name)):
            place, via = old, {**via, "folded": True}
        else:
            via = {**via, ("class", name): place}
        fields(place, list(islice(d.items(), ITEMS)), lambda x, p: walk(x, p, depth + 1, above, via))

    walk(value, root, 0, frozenset(), {})
    return facts, names


def learn(known: set, seen: tuple[set, dict]) -> set:
    """Everything `seen` shows, given what was `known` about the same thing: a name missing now, or missing before, is optional."""
    facts, names = set(seen[0]), seen[1]
    for place, now in names.items():
        pre = place + "."
        had = {re.split(r"[.\[<{]", p[len(pre):], maxsplit=1)[0] for p, _ in known if p.startswith(pre)}
        owner, _, cls = place[:-1].rpartition("<") if place.endswith(">") else (place, "", "object")
        before = (owner, cls) in known
        facts |= {(pre + k, ABSENT) for k in had - now}
        if before:
            facts |= {(pre + k, ABSENT) for k in now - had}
        if cls == "object" and len(had | now) > KEYS:               # names nobody can tell from fields: learn no more of them
            extra = set(sorted(now - had)[max(0, KEYS - len(had)):])
            facts = {(p, t) for p, t in facts if not (p.startswith(pre)
                                                      and re.split(r"[.\[<{]", p[len(pre):], maxsplit=1)[0] in extra)}
    return facts
