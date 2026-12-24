"""The connections of libraries written in C, that send without Python seeing it.

Python still holds an object for the connection: it has `fileno()`, or it is a database cursor. From its number, the system tells
the address at the other end and how many bytes were sent.
"""

from __future__ import annotations

import os
import socket
import stat
import struct
import sys

from . import addresses

_INTERNET = socket.AF_INET, socket.AF_INET6
_LOCAL = getattr(socket, "AF_UNIX", None)
MAX_KINDS = 5000
_what_it_is: dict[type, str | None] = {}                         # class -> "database", "event loop" or None
_without_connection: set[type] = set()


# ------------------------------------------------------------------ what an object is
def what_it_is(kind: type) -> str | None:
    """Known by what it can do: a cursor or a connection of a database (PEP 249), or a connection of an event loop written in C."""
    if kind not in _what_it_is:
        if len(_what_it_is) > MAX_KINDS:
            _what_it_is.clear()
        _what_it_is[kind] = _look_at(kind)
    return _what_it_is[kind]


def _look_at(kind: type) -> str | None:
    if _can(kind, "execute", "fetchone") or _can(kind, "cursor", "commit"):
        return "database"
    if (kind.__module__ or "").startswith("uvloop.") and _can(kind, "write", "get_extra_info"):
        return "event loop"
    return None


def _can(kind: type, *methods: str) -> bool:
    return all(callable(getattr(kind, method, None)) for method in methods)


def is_c_function(function) -> bool:
    """Called through ctypes: its first argument may be the number of a connection."""
    return any(kind.__name__ == "CFuncPtr" for kind in type(function).__mro__)


# ------------------------------------------------------------------ the connection of an object
def connection_of(thing) -> socket.socket | None:
    """A second handle on the connection that this object holds, to close after use. None when it holds none."""
    if thing is None or type(thing) in _without_connection or type(thing) is int:
        return None
    try:
        holder = _holder(thing)
        return _to_the_outside(holder.fileno()) if holder is not None else None
    except (OSError, ValueError, AttributeError, TypeError):
        return None


def connection_numbered(number) -> socket.socket | None:
    if type(number) is not int:
        return None
    try:
        return _to_the_outside(number)
    except (OSError, ValueError):
        return None


def _holder(thing):
    """The object that has `fileno()`: this one, or the connection of a database cursor."""
    kind = type(thing)
    if _can(kind, "fileno"):
        return thing
    if _can(kind, "execute", "fetchone"):                        # a cursor that is still being made has no connection yet
        connection = getattr(thing, "connection", None)
        return connection if _can(type(connection), "fileno") else None
    if len(_without_connection) < MAX_KINDS:
        _without_connection.add(kind)
    return None


def _to_the_outside(number) -> socket.socket | None:
    if type(number) is not int or number < 0:
        return None
    connection = second_handle(number)
    if connection is None:
        return None
    try:
        if _is_open_to_the_outside(connection):
            return connection
    except OSError:
        pass
    connection.close()
    return None


def _is_open_to_the_outside(connection) -> bool:
    if connection.family not in (*_INTERNET, _LOCAL) or not connection.type & socket.SOCK_STREAM or not addresses.other_end(connection):
        return False
    return connection.family == _LOCAL or not addresses.is_visitor(connection.getsockname())


def second_handle(number: int) -> socket.socket | None:
    """A second handle on an open connection, to close after use. None when the number is a file or a pipe."""
    if not stat.S_ISSOCK(os.fstat(number).st_mode):
        return None
    copy = os.dup(number)
    try:
        return socket.socket(fileno=copy)
    except OSError:
        os.close(copy)                                           # else each look would leave a file open
        return None


# ------------------------------------------------------------------ what the system knows of a connection
def bytes_sent(connection) -> int | None:
    """Since it was opened. None when the system does not count them."""
    if connection.family not in _INTERNET:
        return None
    try:
        if sys.platform == "darwin":                             # TCP_CONNECTION_INFO
            return struct.unpack_from("Q", connection.getsockopt(socket.IPPROTO_TCP, 0x106, 112), 64)[0]
        if sys.platform == "linux":                              # TCP_INFO, tcpi_bytes_sent (Linux 4.19)
            info = connection.getsockopt(socket.IPPROTO_TCP, socket.TCP_INFO, 232)
            return struct.unpack_from("Q", info, 200)[0] if len(info) >= 208 else None
    except (OSError, struct.error):
        pass
    return None


def address_of_transport(transport) -> tuple | None:
    """Where a connection of the event loop sends to. None for a visitor."""
    if addresses.is_visitor(transport.get_extra_info("sockname")):
        return None
    return addresses.to_show(transport.get_extra_info("peername"))
