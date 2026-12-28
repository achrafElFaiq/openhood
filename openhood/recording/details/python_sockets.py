"""What Python code sends and receives.

Every library written in Python ends up in the sockets, the encryption or the event loop of Python. Their methods are wrapped, once,
to tell two things: "this line sends to this address", and "these bytes went out, or came back".
"""

from __future__ import annotations

import functools
import selectors
import socket
import ssl
import sys
import threading
from asyncio import selector_events

from . import addresses
from .c_connections import second_handle

_thread = threading.local()                                      # .is_telling: `sendall` calls `send`, that must not tell it again
_tell_sending = None                                             # (host, port, both ends)
_tell_bytes = None                                               # ("out" or "in", which connection, bytes)
_is_listening = False


def listen(tell_sending, tell_bytes) -> None:
    global _tell_sending, _tell_bytes, _is_listening
    _tell_sending, _tell_bytes = tell_sending, tell_bytes
    if not _is_listening:
        _is_listening = True
        _listen_to_sockets()
        _listen_to_encryption()
        _listen_to_event_loops()
        _listen_to_names()


# ------------------------------------------------------------------ what is wrapped
def _listen_to_sockets() -> None:
    for method in ("connect", "connect_ex"):
        _before(socket.socket, method, _connects)
    for method in ("send", "sendall"):
        _before(socket.socket, method, _sends)
    _before(socket.socket, "sendmsg", lambda connection, arguments: _uses(addresses.both_ends(connection)))
    _before(socket.socket, "sendto", lambda connection, arguments: _sending_to(arguments[-1]))
    for method in ("send", "sendall", "write"):
        _before(ssl.SSLSocket, method, _sends)
    for kind in (socket.socket, ssl.SSLSocket):
        _after(kind, "recv", _receives)
        _after(kind, "recv_into", _receives)
    _after(ssl.SSLSocket, "read", _receives)


def _listen_to_encryption() -> None:
    """asyncio encrypts with these: the words are read before."""
    _before(ssl.SSLObject, "write", lambda encryption, arguments: _bytes("out", encryption, arguments[0] if arguments else b""))
    _after(ssl.SSLObject, "read", _receives)


def _listen_to_event_loops() -> None:
    loops = [selector_events.BaseSelectorEventLoop]
    if uvloop := sys.modules.get("uvloop"):
        loops.append(uvloop.Loop)
        _before(uvloop.Loop, "create_connection", _uvloop_connects)
        _after_awaiting(uvloop.Loop, "create_connection", _uvloop_is_connected)
        _after_awaiting(uvloop.Loop, "getaddrinfo", _names_are_found)
    for loop in loops:
        for method in ("add_reader", "add_writer"):
            _before(loop, method, lambda loop, arguments: _uses(_ends_of(arguments[0])))
    _before(selectors._BaseSelectorImpl, "register", _waits_by_itself)


def _listen_to_names() -> None:
    real = socket.getaddrinfo

    @functools.wraps(real)
    def getaddrinfo(host, *arguments, **options):
        found = real(host, *arguments, **options)
        _names_are_found((host,), found)
        return found
    socket.getaddrinfo = getaddrinfo


# ------------------------------------------------------------------ what each one tells
def _connects(connection, arguments) -> None:
    if connection.family != getattr(socket, "AF_SYSTEM", -1):    # macOS: a socket to the system itself
        _sending_to(arguments[0])


def _sends(connection, arguments) -> None:
    _uses(addresses.both_ends(connection))
    _bytes("out", connection, arguments[0] if arguments else b"")


def _receives(connection, arguments, result) -> None:
    if isinstance(result, bytes):
        _bytes("in", connection, result)
    elif isinstance(result, int) and result > 0:                 # so many bytes were put in the buffer it was given
        buffer = arguments[0] if arguments and not isinstance(arguments[0], int) else arguments[1]
        _bytes("in", connection, memoryview(buffer)[:result])


def _uvloop_connects(loop, arguments) -> None:
    if len(arguments) > 2 and arguments[1]:
        _sending_to((arguments[1], arguments[2]))


def _uvloop_is_connected(arguments, result) -> None:
    if len(arguments) > 1:
        addresses.remember_name(arguments[1], result[0].get_extra_info("peername")[0])


def _names_are_found(arguments, found) -> None:
    for *_, address in found:
        addresses.remember_name(arguments[0], address[0])


def _waits_by_itself(selector, arguments) -> None:
    """Code that waits on a connection without an event loop, as a driver does while it connects. The loops have their own methods."""
    frame = sys._getframe(2)
    while frame and frame.f_globals.get("__name__") in (__name__, "selectors"):
        frame = frame.f_back
    if frame and not frame.f_globals.get("__name__", "").startswith("asyncio."):
        _uses(_ends_of(arguments[0]))


def _ends_of(file) -> tuple | None:
    """`file`: the number of a connection, or an object that has one."""
    if connection := second_handle(file if isinstance(file, int) else file.fileno()):
        with connection:
            return addresses.both_ends(connection)
    return None


# ------------------------------------------------------------------ telling
def _sending_to(address, ends=None) -> None:
    if shown := addresses.to_show(address):
        _tell_sending(*shown, ends)


def _uses(ends) -> None:
    if ends and not addresses.is_visitor(ends[0]):
        _sending_to(ends[1], ends)


def _bytes(way: str, connection, data) -> None:
    if not data:
        return
    data = bytes(data)
    if isinstance(connection, ssl.SSLObject):
        if not connection.server_side:                           # else it is a visitor
            _tell_bytes(way, ("encryption", id(connection)), data)
        return
    if _is_encrypted(data) and not isinstance(connection, ssl.SSLSocket):
        return
    ends = addresses.both_ends(connection)
    if ends and addresses.to_show(ends[1]) and not addresses.is_visitor(ends[0]):
        _tell_bytes(way, ("socket", connection.fileno(), ends), data)


def _is_encrypted(data: bytes) -> bool:
    """The first bytes of a TLS message. Its words are read where they are encrypted, not here."""
    return len(data) > 2 and 0x14 <= data[0] <= 0x17 and data[1] == 3


# ------------------------------------------------------------------ wrapping a method
def _before(kind, name: str, tell) -> None:
    """`tell(self, arguments)`, then the real method."""
    real = getattr(kind, name, None)

    def method(self, *arguments, **options):
        _quietly(tell, self, arguments)
        return real(self, *arguments, **options)
    _replace(kind, name, real, method)


def _after(kind, name: str, tell) -> None:
    """The real method, then `tell(self, arguments, result)`: what was received is known only then."""
    real = getattr(kind, name, None)

    def method(self, *arguments, **options):
        result = real(self, *arguments, **options)
        _quietly(tell, self, arguments, result)
        return result
    _replace(kind, name, real, method)


def _after_awaiting(kind, name: str, tell) -> None:
    """The same for a coroutine: `tell(arguments, result)`."""
    real = getattr(kind, name, None)

    async def method(self, *arguments, **options):
        result = await real(self, *arguments, **options)
        try:
            tell(arguments, result)
        except Exception:
            pass
        return result
    _replace(kind, name, real, method)


def _quietly(tell, *details) -> None:
    """Whatever goes wrong here must not reach the app."""
    if getattr(_thread, "is_telling", False):
        return
    _thread.is_telling = True
    try:
        tell(*details)
    except Exception:
        pass
    finally:
        _thread.is_telling = False


def _replace(kind, name: str, real, method) -> None:
    if real is None:                                             # not on this system
        return
    method.__name__, method.__doc__, method.__wrapped__ = name, getattr(real, "__doc__", None), real
    try:
        setattr(kind, name, method)
    except TypeError:                                            # a class written in C that cannot be changed
        pass
