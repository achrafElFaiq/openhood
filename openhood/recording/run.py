"""One recorded request: its events, and what is kept while it runs."""

from __future__ import annotations

import itertools
import json
import re
import time

from .values import secret


class Run:
    """One recorded request. `events` only grows: the page asks for what it has not seen yet."""

    def __init__(self, route: str = "", source: str = "http"):
        self.route, self.source, self.events, self.t0, self.started = route, source, [], time.perf_counter(), time.time_ns() // 1000
        self.at: dict[int, object] = {}                          # step -> its running frame
        self.shapes: dict[tuple[int, str], list] = {}            # (step, "input" or "output") -> what the values are made of
        self.names: dict[int, str] = {}                          # step -> qualified name
        self.errors: list[dict] = []                             # each exception once, however many functions it crossed
        self.error_of: dict[int, int] = {}                       # id of an exception -> its place in `errors`
        self.text, self.traced, self.tokens = 0, False, None
        self.served: tuple[str, str] | None = None               # (method, path template) of the route that answered
        self.about: dict = {}                                    # what the code says about this route
        self.request = {"path": "", "query": "", "type": "", "body": b"", "size": 0, "names": set()}
        self.answer = {"status": None, "type": "", "headers": [], "body": b"", "size": 0}
        self.took, self.stopped = 0.0, False
        self.frames: dict = {}                                   # running frame -> its step
        self.ids = itertools.count()
        self.done, self.dropped = False, 0
        self.hidden: set[str] = set()                            # values that a secret name held: hidden wherever they go next
        self.out: set = set()                                    # (step, line, which time it ran, host, port) already told
        # frame -> the connections its line is using: [(socket, bytes sent before, step, line, which time)]
        self.claims: dict = {}
        # calls a library is making on a connection: a number -> (object, connection, (socket, bytes sent before, step, line,
        # which time))
        self.inside: dict = {}
        # (step, line, which time it ran) -> [{"key", "out", "in"}]: each exchange of bytes by Python code
        self.wire: dict = {}

    def keep_hidden(self, name, value) -> None:
        """`api_key` held this value: `return api_key` gives it to a caller under another name. A short or plain word, or a number, is left out: it would hide ordinary text."""
        if secret(name) and isinstance(value, str) and len(self.hidden) < 200:
            v = str.__str__(value)
            if not re.search(r"\s", v) and re.search(r"[^\d.,+-]", v) and (len(v) >= 16 or len(v) >= 8 and re.search(r"\d", v)):
                self.hidden |= {v, json.dumps(v)[1:-1], json.dumps(v, ensure_ascii=False)[1:-1], repr(v)[1:-1]}

    def mask(self, text: str) -> str:
        for v in sorted(self.hidden, key=len, reverse=True):
            text = text.replace(v, "•••")
        return text

    def ms(self) -> float:
        return round((time.perf_counter() - self.t0) * 1000, 2)

    def add(self, kind: str, **data) -> None:
        self.events.append({"t": kind, "at": self.ms(), **data})
