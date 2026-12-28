"""The fair copy of a run: what will be saved of it, as plain data (texts, numbers, lists), without its secrets.

Nothing here needs the file: a copy that could not be written is kept, and written later.
"""

from __future__ import annotations

import json
import re
from urllib.parse import parse_qsl

from ..recording.details.describe_value import shape
from ..recording.details.hide_secrets import hide, hide_data
from .kind_of_data import received, returned

_DETAILS = ("lines", "seen", "texts", "spans", "own", "head", "vars", "caught")
DEEPEST = 200                                                    # levels of JSON
_MAX_NUMBER = 2**63                                              # SQLite holds no larger one


def fair_copy(run, function_at) -> dict:
    """`function_at(file, line)`: (its name, which one of that name, the mark of its code), or None when the file was edited since."""
    copy = _FairCopy(run, function_at)
    copy.write_request()
    copy.write_calls()
    copy.write_errors()
    copy.write_external()
    return _in_utf8(copy.data)


def _in_utf8(data: dict) -> dict:
    """Python holds characters that no file can (half of an emoji): they become `?`."""
    text = json.dumps(data, ensure_ascii=False)
    try:
        text.encode()
        return data
    except UnicodeEncodeError:
        return json.loads(text.encode("utf-8", "replace"))


class _FairCopy:
    def __init__(self, run, function_at):
        self.run, self.secrets, self.function_at = run, run.secrets, function_at
        self.functions: dict[tuple, int] = {}                    # (file, name, which one, mark) -> its place in the copy
        self.function_of: dict[int, int] = {}                    # number of a call -> its function
        self.first_line: dict[int, int] = {}
        self.taught: set[tuple] = set()
        self.data = {"route": run.served, "run": {}, "functions": [], "calls": [], "errors": [], "external": [], "learned": []}

    # -------------------------------------------------------------- texts
    def _text(self, text: str | None) -> str | None:
        return None if text is None else self.run.secrets.mask(text)

    # -------------------------------------------------------------- what the run teaches
    def _fact(self, kind: str, function: int | None, place: str = "", type: str = "", number=0, callee: int | None = None) -> None:
        """About a function, or about the route."""
        key = kind, function, place, type, number, callee
        if key not in self.taught:
            self._teach(key, {"kind": kind, "function": function, "place": self._text(place), "type": type, "number": _number(number) or 0,
                              "callee": callee})

    def _teach(self, key: tuple, fact: dict) -> None:
        """Once: the same thing seen again in this run teaches nothing."""
        self.taught.add(key)
        self.data["learned"].append(fact)

    def _shapes(self, kind: str, function: int | None, seen: list, number: int = 0) -> None:
        """What values are made of."""
        for facts, names in seen:
            key = kind, function, number, frozenset(facts), frozenset((place, *sorted(all_names)) for place, all_names in names.items())
            if key not in self.taught:
                self._teach(key, {
                    "kind": kind, "function": function, "number": number,
                    "facts": sorted({(self._text(place), type) for place, type in facts}),
                    "names": sorted((self._text(place), sorted({self._text(name) for name in all_names})) for place, all_names in names.items())})

    # -------------------------------------------------------------- the request
    def write_request(self) -> None:
        run, request, answer = self.run, self.run.request, self.run.answer
        run.secrets.add_exchange(request, answer)
        given, seen, sent = self._given()
        data = _parsed(answer["body"]) if "json" in answer["type"] and answer["size"] == len(answer["body"]) else None
        status = answer["status"]
        # FastAPI's answer to a wrong input
        is_refused = status == 422 and data is not None and isinstance(data[0], dict) and isinstance(data[0].get("detail"), list)
        self.data["run"] = {
            "source": run.source, "path": self._text(hide(request["path"])), "started_at": run.started, "duration_us": int(run.took * 1000),
            "status": _number(status), "stopped": int(run.stopped), "traced": int(run.traced), "dropped": run.dropped,
            "input": self.secrets.as_json(given) if given else None, "output": self._text(self._sent_back(data)),
            "output_type": answer["type"] or None, "output_size": answer["size"],
            "input_label": received(run.about, request, sent, is_refused),
            "output_label": returned(run.about, answer, data, is_refused, self._class_returned())}
        if is_refused:
            self._refusals(data[0]["detail"])
            return
        self._shapes("input", None, seen)
        if status and not run.about["socket"]:
            kind = answer["type"].split(";")[0] or "empty"
            self._shapes("output", None, [shape(data[0], "response") if data is not None else ({("response", kind)}, {})], _number(status) or 0)

    def _given(self) -> tuple[dict, list, tuple | None]:
        """(what the request holds, what it is made of, its body when it is JSON)."""
        request, given, seen, sent = self.run.request, {}, [], None
        if request.get("params"):                                # the values in the address
            given["path"] = hide_data(request["params"])
        if query := parse_qsl(request["query"], keep_blank_values=True):
            given["query"] = hide_data(_fields(query))
            seen.append(shape(dict(query), "query"))
        body, kind = request["body"], request["type"]
        if body:
            sent = _parsed(body) if "json" in kind or not kind else None
            if sent is not None:
                given["body"] = hide_data(sent[0])
                seen.append(shape(sent[0], "body"))
            elif "x-www-form-urlencoded" in kind and request["size"] == len(body):
                form = parse_qsl(body.decode("utf-8", "replace"), keep_blank_values=True)
                given["body"] = hide_data(_fields(form))
                seen.append(shape(dict(form), "body"))
            else:
                given["body"] = _as_text(request) or f"<{request['size']:,} bytes, {kind or 'no content type'}>"
                seen.append(({("body", kind.split(";")[0] or "bytes")}, {}))
        return given, seen, sent

    def _sent_back(self, data: tuple | None) -> str | None:
        answer = self.run.answer
        if data is not None:
            return self.secrets.as_json(hide_data(data[0]))
        return _as_text(answer) or (f"<{answer['size']:,} bytes, {answer['type'] or 'no content type'}>" if answer["size"] else None)

    def _class_returned(self) -> str | None:
        """The class of what the route's function gave back, when it describes data."""
        file, line, name = self.run.about.get("function") or (None, None, None)
        for event in self.run.events:
            if event["t"] == "start" and event["line"] == line and event["name"] == name:
                for facts, names in self.run.shapes.get((event["id"], "output"), []):
                    return next((type for place, type in facts if place == "return" and f"return<{type}>" in names), None)
        return None

    def _refusals(self, details: list) -> None:
        for detail in details:
            if isinstance(detail, dict) and isinstance(detail.get("loc"), list) and isinstance(detail.get("type"), str):
                is_name_from_caller = detail["type"] == "extra_forbidden"
                loc = detail["loc"][:-1] if is_name_from_caller else detail["loc"]
                place = ".".join("[]" if isinstance(part, int) else str(part) for part in loc)[:200]
                self._fact("refused", None, place or "request", detail["type"])

    # -------------------------------------------------------------- the calls
    def write_calls(self) -> None:
        calls = _gather(self.run.events)
        order = _order_numbers(self.run.events)
        ended_by = {call: no for no, error in enumerate(self.run.errors, 1) for call in error["crossed"]}
        for number, call in calls.items():
            function = self.function_of[number] = self._function(call, number)
            self.first_line[number] = call["line"]
            via, error, detail = call["via"] or {}, ended_by.get(number), call["detail"]
            if call.get("from_line") is not None:
                detail["from_line"] = call["from_line"]
            self.data["calls"].append([
                number, call["parent"], function, order[number], via.get("package"), via.get("name"), int(call["at"] * 1000),
                int(call["ms"] * 1000) if "ms" in call else None, call.get("items") or None, self.secrets.as_json(call["args"]),
                self._text(call.get("value")) if error is None else None, error, self.secrets.as_json(detail) if detail else None])
            self._shapes("input", function, self.run.shapes.get((number, "input"), []))
            self._shapes("output", function, self.run.shapes.get((number, "output"), []))
            has_caller = call["parent"] is not None
            self._fact("call", self.function_of[call["parent"]] if has_caller else None,
                       type=via.get("package") or "" if has_caller else "", callee=function)

    def _function(self, call: dict, number: int) -> int:
        """Its place among the functions of this copy."""
        found = self.function_at(call["file"], call["line"]) or (self.run.names.get(number, call["name"]), 1, None)
        key = call["file"], *found
        if key not in self.functions:
            self.functions[key] = len(self.functions)
            self.data["functions"].append(key)
        return self.functions[key]

    # -------------------------------------------------------------- the errors, the outside calls
    def write_errors(self) -> None:
        for no, error in enumerate(self.run.errors, 1):
            exception, code, raised, caught = error["exception"], _number(error["code"]), error["raised"], error["caught"]
            self.data["errors"].append([no, exception, code, self._text(error["message"]), error["statement"], raised, caught,
                                        int(error["escaped"] and caught is None), error.get("line") or None])
            place = error["statement"] or exception
            if raised is None:                                   # outside the project's functions
                self._fact("raised", None, place, exception, code)
            elif raised != caught:                               # an error handled where it happens is not given to the caller
                self._fact("raised", self.function_of[raised], place, exception, code)
            if caught is not None:
                self._fact("caught", self.function_of[caught], place, exception, code)

    def write_external(self) -> None:
        times: dict[tuple, int] = {}
        for event in self.run.events:
            if event["t"] == "net":
                call, address = event["id"], _address(event["host"], event["port"])
                key = call, max(0, event["line"] - self.first_line[call]), *address
                times[key] = times.get(key, 0) + 1
                self._fact("external", self.function_of[call], address[0], number=address[1])
        self.data["external"] = [[*key, count] for key, count in times.items()]


# ------------------------------------------------------------------ reading the notebook
def _gather(events: list) -> dict[int, dict]:
    """number of a call -> all that was noted about it."""
    calls: dict[int, dict] = {}
    for event in list(events):
        if event["t"] == "start":
            calls[event["id"]] = {**event, "detail": {}}
        elif event["t"] == "end":
            calls[event["id"]].update(ms=event["ms"], value=event.get("value"), items=event["items"])
            calls[event["id"]]["detail"].update({name: event[name] for name in _DETAILS if event.get(name)})
        elif event["t"] == "wire":
            sent = {name: event[name] for name in ("line", "out", "back", "sent", "got")}
            calls[event["id"]]["detail"].setdefault("wire", []).append(sent)
    return calls


def _order_numbers(events: list) -> dict[int, int]:
    """number of a call -> the number shown: one more than everything that had to finish before."""
    order, highest, finished, caller, is_over = {None: 0}, {None: 0}, {None: 0}, {}, set()

    def tell_callers(call) -> None:
        while call is not None:
            above = caller[call]
            highest[above] = max(highest[above], highest[call])
            if call in is_over:
                finished[above] = max(finished[above], highest[call])
            call = above
    for event in list(events):
        call = event.get("id")
        if event["t"] == "start":
            caller[call] = above = event["parent"]
            order[call] = highest[call] = max(order[above], finished[above]) + 1
            finished[call] = 0
            tell_callers(call)
        elif event["t"] in ("yield", "end"):                     # a generator that gave an item: what it did before is over
            is_over.add(call)
            tell_callers(call)
    return order


def _address(host: str, port) -> tuple[str, int]:
    """Without what changes at each call: the random part of a name, a port given by the system."""
    host = host.lower().rstrip(".")
    if not re.fullmatch(r"[\d.]+|[0-9a-f:]+|/.*", host):
        host = ".".join("*" if len(part) >= 8 and sum(c.isdigit() for c in part) >= 3 else part for part in host.split("."))
    return host, port or 0


def _fields(pairs: list[tuple[str, str]]) -> dict:
    """[("a", "1"), ("b", "2"), ("b", "3")] -> {"a": "1", "b": ["2", "3"]}"""
    fields: dict[str, list[str]] = {}
    for name, value in pairs:
        fields.setdefault(name, []).append(value)
    return {name: values[0] if len(values) == 1 else values for name, values in fields.items()}


def _as_text(side: dict) -> str | None:
    """A body that is not JSON, or is a wrong one, or was too long to be kept whole. None when it is not text."""
    body, missing = side["body"], side["size"] - len(side["body"])
    if not body or not any(word in side["type"] for word in ("json", "text", "xml", "yaml", "urlencoded")):
        return None
    return hide(body.decode("utf-8", "replace")) + (f"\n… +{missing:,} bytes" if missing else "")


def _parsed(body: bytes) -> tuple | None:
    """In a tuple: `null` is JSON too. None when it is not JSON, or too deep to be looked through."""
    try:
        data = json.loads(body)
    except (ValueError, RecursionError):
        return None
    return (data,) if _depth(data) <= DEEPEST else None


def _depth(data) -> int:
    depth, level = 0, [data]
    while level := [part for item in level if isinstance(item, (dict, list)) for part in (item.values() if isinstance(item, dict) else item)]:
        depth += 1
    return depth


def _number(value) -> int | None:
    return int(value) if isinstance(value, int) and abs(value) < _MAX_NUMBER else None
