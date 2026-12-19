"""One word for what a call received and what it gave back: the project's class when there is one, else what kind of data it is.

Nothing is left without a word: a rare type is called by the name the request or the response announces,
    and data without any type is "Data".
"""

from __future__ import annotations

import dataclasses
import enum
import types
import typing

NOTHING, DATA, MESSAGES, REFUSED = "Nothing", "Data", "Messages", "Validation error"
_MIME = {"application/x-www-form-urlencoded": "Form", "multipart/form-data": "Form", "text/plain": "Text", "text/html": "Page",
         "application/xhtml+xml": "Page", "text/event-stream": "Stream",
         "application/x-ndjson": "Stream", "application/jsonl": "Stream", "application/pdf": "File",
         "application/octet-stream": "File", "application/zip": "File"}


def of_type(t) -> str | None:
    """The name of a class written to describe data, alone or in a list; None for dict, str, Any..."""
    origin, args = typing.get_origin(t), typing.get_args(t)
    if origin is typing.Annotated:
        return of_type(args[0])
    if origin in (typing.Union, types.UnionType):
        names = [of_type(a) for a in args if a is not type(None)]
        return " | ".join(dict.fromkeys(names)) if names and all(names) else None
    if origin in (list, tuple, set, frozenset):
        inner = of_type(args[0]) if args else None
        return f"{origin.__name__}[{inner}]" if inner else None
    if isinstance(t, type) and (hasattr(t, "model_fields") or hasattr(t, "__fields__") or dataclasses.is_dataclass(t)
                                or typing.is_typeddict(t) or issubclass(t, enum.Enum)):
        return t.__name__
    return None


def _mime(kind: str, body: bytes, data: tuple | None) -> str:
    main = kind.split(";")[0].strip().lower()
    if data is not None and (not main or "json" in main) and main not in _MIME:
        v = data[0]
        return ("Boolean" if isinstance(v, bool) else "Number" if isinstance(v, (int, float)) else "Text" if isinstance(v, str)
                else "List" if isinstance(v, list) else "JSON")
    if main == "multipart/form-data" and b'filename="' in body:
        return "File"
    if main.startswith("image/"):
        return "Image"
    return _MIME.get(main) or ("JSON" if "json" in main else main or DATA)


def received(route: dict, request: dict, data: tuple | None, refused: bool) -> str:
    """`route` is what the code says about it, `data` the body when it is JSON."""
    if route["socket"]:
        return MESSAGES
    if request["size"]:
        kind = request["type"].lower()
        return (route["input"] if route["input"] and not refused and data is not None and ("json" in kind or not kind)
                else _mime(kind, request["body"], data))
    if request["query"] or route["in_path"]:
        return "Parameters"
    return "Headers" if route["headers"] & request["names"] else NOTHING


def returned(route: dict, answer: dict, data: tuple | None, refused: bool, given: str | None) -> str:
    """`given` is the class of what the route's function really returned."""
    status = answer["status"]
    if route["socket"]:
        return MESSAGES
    if status in (301, 302, 303, 307, 308):
        return "Redirect"
    if not answer["size"] or data == (None,):
        return NOTHING
    if refused:
        return REFUSED
    head = {k.lower(): v.lower() for k, v in answer["headers"]}
    if "json" in answer["type"].lower() and status and status < 300 and (name := route["output"] or given):
        return name
    if head.get("content-disposition", "").startswith("attachment"):
        return "File"
    if "content-length" not in head and answer["type"].split(";")[0].lower() in ("", "text/plain"):
        return "Stream"
    return _mime(answer["type"], answer["body"], data)
