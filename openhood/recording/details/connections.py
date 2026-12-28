"""Which line of the project called the outside, and what was sent and received.

A library written in Python sends through Python's sockets: `python_sends` and `python_exchanges` are told at that moment.
A library written in C sends without Python seeing it. The connection is then known by the object that the line calls (it has
`fileno()`, or it is a database cursor), and the bytes that it sent during that line are counted. When another library makes that
call for the project, the bytes are counted during the call itself.
"""

from __future__ import annotations

import itertools
import re
import sys
import types
from typing import NamedTuple

from ..graph import place_above, running_call
from ..run import Call, Run
from . import addresses, c_connections
from .readable_exchange import readable
from .variables import variables_of


_monitoring = sys.monitoring
STOP_TELLING = _monitoring.DISABLE                               # what a callback returns to never be told of this place again
MAX_ADDRESSES = 5000                                             # of a run
MAX_EXCHANGE = 256_000                                           # bytes kept of what one line sent, and of what came back
MAX_CONNECTIONS, MAX_EXCHANGES = 50, 100                         # of one line
MAX_OWNERS = 10_000
_NEW_REQUEST = re.compile(rb"[A-Z]{3,10} [^\r\n]* HTTP/1\.[01]\r\n")


class Use(NamedTuple):
    """A connection, used by one line of a call."""
    connection: object
    sent_before: int | None
    call: Call
    line: int
    which_pass: int


class Connections:
    def __init__(self, files):
        self.files = files
        self.counter = itertools.count()
        self.awaited: set = set()                                # code of the library functions whose end matters
        self.connectors: set = set()                             # code of the `connect` functions of database drivers (PEP 249)
        self.last_exchange: dict = {}                            # connection -> what it last sent, to add what comes back

    # -------------------------------------------------------------- libraries written in Python
    def python_sends(self, host: str, port, connection) -> None:
        if call := running_call():
            _note_address(call, call.line, call.passes(call.line), host, port)

    def python_exchanges(self, way: str, connection, data: bytes) -> None:
        """What goes out belongs to the line that sends it; what comes back, to the line that sent last on that connection."""
        if way == "out":
            exchange = self._exchange_of_running_line(connection, data)
        else:
            exchange = self.last_exchange.get(connection)
        if exchange is not None and len(exchange[way]) < MAX_EXCHANGE:
            exchange[way] += data[:MAX_EXCHANGE - len(exchange[way])]

    def _exchange_of_running_line(self, connection, data: bytes) -> dict | None:
        call = running_call()
        if call is None:
            return None
        exchanges = call.exchanges.setdefault((call.line, call.passes(call.line)), [])
        exchange = next((x for x in reversed(exchanges) if x["connection"] == connection), None)
        is_next_request = exchange and exchange["in"] and _NEW_REQUEST.match(data)
        if exchange is None or is_next_request:
            if len(exchanges) < MAX_EXCHANGES:
                exchanges.append({"connection": connection, "out": bytearray(), "in": bytearray()})
            exchange = exchanges[-1]
        if len(self.last_exchange) > MAX_OWNERS:
            self.last_exchange.clear()
        self.last_exchange[connection] = exchange
        return exchange

    # -------------------------------------------------------------- libraries written in C, called by the project
    def project_calls(self, call: Call | None, function, first_argument) -> None:
        """If what the line calls holds a connection, that connection is this line's until the line is over."""
        if call is None or type(function) is types.FunctionType and self._is_project(function.__code__):
            return
        connection = c_connections.connection_of(_receiver(function, first_argument))
        if connection is None and c_connections.is_c_function(function):
            connection = c_connections.connection_numbered(first_argument)
        if connection is None:
            return
        if len(call.connections) < MAX_CONNECTIONS:
            call.connections.append(Use(connection, c_connections.bytes_sent(connection), call, call.line, call.passes(call.line)))
        else:
            connection.close()

    def line_ends(self, call: Call) -> None:
        """Each connection that the line used, and that sent something since, is a call of that line."""
        uses, call.connections = call.connections, []
        for use in uses:
            _count(use)

    # -------------------------------------------------------------- libraries written in C, called by a library
    def library_calls(self, function, first_argument):
        """Only calls on a database's or an event loop's connection matter: every other place is never told again."""
        receiver = _receiver(function, first_argument)
        kind = c_connections.what_it_is(type(receiver)) if receiver is not None else None
        if kind is None:
            return STOP_TELLING
        if call := running_call():
            if kind == "event loop":
                self._event_loop_sends(call, function, receiver)
            else:
                self._library_uses_database(call, function, receiver)
        return None

    def _event_loop_sends(self, call: Call, function, transport) -> None:
        if getattr(function, "__name__", "") in ("write", "writelines") and (address := c_connections.address_of_transport(transport)):
            _note_address(call, call.line, call.passes(call.line), *address)

    def _library_uses_database(self, call: Call, function, receiver) -> None:
        is_connection = callable(getattr(type(receiver), "cursor", None))
        database = receiver if is_connection else getattr(receiver, "connection", None)
        already_followed = any(other is database and use.call is call
                               for _, other, use in list(call.run.library_calls.values()))      # the driver's own calls, inside it
        code = getattr(function, "__code__", None)
        if len(call.run.library_calls) > MAX_CONNECTIONS or already_followed or code is not None and self._is_project(code):
            return
        connection = c_connections.connection_of(receiver)
        if connection is None:
            return
        sent = c_connections.bytes_sent(connection)
        # a local socket does not count its bytes: only what surely sends
        if sent is None and not getattr(function, "__name__", "").startswith("execute"):
            connection.close()
            return
        if code is not None and code not in self.awaited:
            self.awaited.add(code)
            _monitoring.restart_events()                         # its end may have been switched off already
        call.run.library_calls[next(self.counter)] = receiver, database, Use(connection, sent, call, call.line, call.passes(call.line))

    def c_function_ends(self, function, first_argument) -> None:
        if (run := _current_run()) and run.library_calls:
            _library_call_ends(run, _receiver(function, first_argument))

    def library_function_ends(self, frame, code) -> bool:
        """False when nobody waits for the end of this function."""
        if code not in self.awaited:
            return False
        if (run := _current_run()) and run.library_calls and code.co_varnames:
            first = variables_of(frame).get(code.co_varnames[0])
            is_decorated = type(first) is tuple and first        # it is given (self, ...)
            _library_call_ends(run, first[0] if is_decorated else first)
        return True

    # -------------------------------------------------------------- database drivers
    def learn_connector(self, function) -> None:
        """`connect` of a database driver: the connection it returns has just been opened, so something was sent."""
        if getattr(function, "__name__", None) != "connect":
            return
        code = getattr(function, "__code__", None)
        if code is None or code in self.connectors or self._is_project(code):
            return
        package = str(getattr(function, "__module__", "")).split(".")[0]
        if hasattr(sys.modules.get(package), "apilevel"):        # what PEP 249 asks of every driver
            self.connectors.add(code)
            _monitoring.restart_events()

    def database_opened(self, database) -> None:
        call = running_call()
        if call is None or (connection := c_connections.connection_of(database)) is None:
            return
        with connection:
            address = addresses.to_show(addresses.other_end(connection))
        if address:
            _note_address(call, call.line, call.passes(call.line), *address)

    # -------------------------------------------------------------- ends
    def call_ends(self, call: Call) -> None:
        """What each line of the call sent and got back, made readable."""
        run = call.run
        for (line, _), exchanges in call.exchanges.items():
            for exchange in exchanges:
                sent, received = ("…" if run.is_full else readable(bytes(exchange[way])) for way in ("out", "in"))
                run.characters += len(sent) + len(received)
                run.add("wire", id=call.number, line=line, out=sent, back=received, sent=len(exchange["out"]), got=len(exchange["in"]))
        call.exchanges = {}

    def run_ends(self, run: Run) -> None:
        for call in list(run.open_by_number.values()):
            self.line_ends(call)
        for number in list(run.library_calls):
            if library_call := run.library_calls.pop(number, None):
                _count(library_call[2])

    def _is_project(self, code) -> bool:
        return self.files[code.co_filename] is not None


def _current_run() -> Run | None:
    place = place_above(sys._getframe(1))
    return place.run if place and not place.loan else None


def answers_with_python(function) -> bool:
    """Asking this object for one of its attributes would run a function written for it."""
    kind = type(function)
    return hasattr(kind, "__getattr__") or type(kind.__getattribute__) is types.FunctionType


def _receiver(function, first_argument):
    """The object a method is called on. `conn.query(x)` arrives as the function `query` with `conn` first; a bound method carries it.
    A plain function given an object is not that object's method: `pool.put(conn)` does not use the connection."""
    owner = getattr(function, "__self__", None)
    if owner is not None and not isinstance(owner, types.ModuleType):
        return owner
    name = getattr(function, "__name__", None)
    if name and first_argument is not None and first_argument is not _monitoring.MISSING:
        try:
            if getattr(type(first_argument), name, None) is function:
                return first_argument
        except Exception:
            pass
    return None


def _library_call_ends(run: Run, receiver) -> None:
    for number, (other, _, use) in list(run.library_calls.items()):
        if other is receiver and run.library_calls.pop(number, None):      # another thread of the run may have just taken it
            return _count(use)


def _count(use: Use) -> None:
    """Note the address, if something was sent since the use began."""
    with use.connection:
        sent, peer = c_connections.bytes_sent(use.connection), addresses.other_end(use.connection)
    has_sent = use.sent_before is None or sent is None or sent > use.sent_before
    if has_sent and peer and (address := addresses.to_show(peer)):
        _note_address(use.call, use.line, use.which_pass, *address)


def _note_address(call: Call, line: int, which_pass: int, host: str, port) -> None:
    """Once each time the line runs: one request is sent in several pieces."""
    run, key = call.run, (call.number, line, which_pass, host, port)
    if key not in run.addresses_told and len(run.addresses_told) < MAX_ADDRESSES:
        run.addresses_told.add(key)
        run.add("net", id=call.number, line=line, host=host, port=port)
