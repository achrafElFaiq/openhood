"""The notebook of one request (Run), and one function that runs in it (Call)."""

from __future__ import annotations

import itertools
import time

from .details.found_secrets import FoundSecrets

MAX_CHARACTERS = 8_000_000                                       # of all the values kept in one run


class Call:
    """One function of the project that is running."""

    def __init__(self, run: "Run", number: int, parent: int | None, frame):
        self.run, self.number, self.parent, self.frame = run, number, parent, frame
        self.place_before = None                                 # what ran before it: it runs again after
        self.is_paused = False                                   # a generator that gave an item
        self.called_by: Call | None = None                       # its caller, in the same task or thread
        self.is_run_by_framework = False                         # nothing of the project above it: the request itself, as a route
        self.works_for = None                                    # the other request that this worker works for now
        self.has_new_place = False                               # that changed while it waited: its context does not know yet
        self.started = run.ms()
        self.line_counts: dict[int, int] = {}                    # line -> how many times it ran
        self.items_given = 0                                     # by a generator
        self.handled_errors: dict[int, tuple] = {}               # id of an exception -> (exception, line)
        self.inputs: dict[str, str] = {}                         # argument -> its value at the start, as text
        # after each statement, the values of its variables. A value is kept once, in `texts`
        self.statement: int | None = None                        # first line of the one that runs
        self.values_after: dict[int, list[dict[str, int]]] = {}  # statement -> for each pass, variable -> place in `texts`
        self.texts: list[str] = []
        self.place_of_text: dict[str, int] = {}
        self.connections: list = []                              # those its current line uses
        self.exchanges: dict[tuple[int, int], list[dict]] = {}   # (line, which pass) -> the bytes sent and received

    @property
    def line(self) -> int:
        return self.frame.f_lineno

    def passes(self, line: int) -> int:
        return self.line_counts.get(line, 0)


class Run:
    """The notebook of one request. `events` only grows: the page asks for what it has not seen yet."""

    def __init__(self, route: str = "", source: str = "http"):
        self.route, self.source, self.events, self.t0, self.started = route, source, [], time.perf_counter(), time.time_ns() // 1000
        self.request = {"path": "", "query": "", "type": "", "body": b"", "size": 0, "names": set(), "headers": []}
        self.answer = {"status": None, "type": "", "headers": [], "body": b"", "size": 0}
        self.served: tuple[str, str] | None = None               # (method, path template) of the route that answered
        self.about: dict = {}                                    # what the code says about this route
        self.took, self.stopped, self.done, self.traced = 0.0, False, False, False

        # the graph
        self.token = None                                        # what gives back its place to a run around this one
        self.inside: Run | None = None                           # that run
        self.taken: dict[tuple[int, int], bool] = {}             # (queue, item) read from a queue -> this run had put it
        self.numbers = itertools.count()                         # of the calls
        self.names: dict[int, str] = {}                          # number of a call -> qualified name
        self.dropped = 0                                         # calls over the limit
        self.open_by_number: dict[int, Call] = {}

        # the details
        self.shapes: dict[tuple[int, str], list] = {}            # (number of a call, "input" or "output") -> what the values are made of
        self.errors: list[dict] = []                             # each exception once, however many functions it crossed
        self.error_places: dict[int, int] = {}                   # id of an exception -> its place in `errors`
        self.characters = 0                                      # of the values kept so far
        self.secrets = FoundSecrets()
        self.addresses_told: set = set()                         # (call, line, which pass, host, port)
        # what a library is doing on a connection: a number -> (object, connection, use of the connection)
        self.library_calls: dict = {}

    @property
    def is_full(self) -> bool:
        return self.characters >= MAX_CHARACTERS

    def ms(self) -> float:
        return round((time.perf_counter() - self.t0) * 1000, 2)

    def add(self, kind: str, **data) -> None:
        self.events.append({"t": kind, "at": self.ms(), **data})
