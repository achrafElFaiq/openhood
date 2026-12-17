"""Which line of the project sends something over the network, seen while a run is recorded. Nothing is guessed from names.

Python code sends through `socket`; event loops tell which connections they wait for. A library written in C does neither:
its connections are found by asking the system how many bytes each one has sent, before and after the line.
"""

from __future__ import annotations

import os
import socket
import ssl
import stat
import struct
import sys
import threading

import asyncio
from asyncio import selector_events

NAMES: dict[str, str] = {}                                       # address -> the name it was looked up with
_here = threading.local()
SERVING: set[int] = set()                                        # the app's own ports: an answer to its visitor is not a call
_note = None                                                     # (host, port, connection) -> None, set by the recorder
_ready = False


def _peer(sock) -> tuple | None:
    try:
        return socket.socket.getpeername(sock)
    except (OSError, ValueError):
        return None


def _place(addr) -> tuple[str, int | None] | None:
    """What to show for an address. The pairs of sockets a process opens to itself have none."""
    if isinstance(addr, tuple) and len(addr) >= 2:
        host = str(addr[0]).removeprefix("::ffff:")
        return ("localhost" if host in ("127.0.0.1", "::1") else NAMES.get(host, host)), addr[1]
    if isinstance(addr, (str, bytes)) and addr:
        return os.fsdecode(addr), None
    return None


def _ends(sock) -> tuple | None:
    """(local address, remote address): which connection it is."""
    peer = _peer(sock)
    return (socket.socket.getsockname(sock), peer) if peer else None


def _seen(addr, ends=None) -> None:
    if _note and (p := _place(addr)):
        _note(*p, ends)


def _sends(ends) -> None:
    if ends and not (isinstance(ends[0], tuple) and ends[0][1] in SERVING):
        _seen(ends[1], ends)


def _wrap(cls, name, before) -> None:
    real = getattr(cls, name, None)
    if real is None:                                              # not on this system
        return

    def call(self, *a, **k):
        if _note and not getattr(_here, "busy", False):
            _here.busy = True                                      # sendall calls send
            try:
                before(self, a)
            except Exception:
                pass
            finally:
                _here.busy = False
        return real(self, *a, **k)
    call.__name__, call.__doc__, call.__wrapped__ = name, getattr(real, "__doc__", None), real
    try:
        setattr(cls, name, call)
    except TypeError:                                             # a class written in C that cannot be changed
        pass


def _socket(fd: int):
    """A second handle on an open connection, to close after use. None when it is a file or a pipe."""
    if not stat.S_ISSOCK(os.fstat(fd).st_mode):
        return None
    copy = os.dup(fd)
    try:
        return socket.socket(fileno=copy)
    except OSError:
        os.close(copy)                                             # else each look would leave a file open
        return None


def _fd_ends(fd):
    if s := _socket(fd if isinstance(fd, int) else fd.fileno()):
        with s:
            return _ends(s)


def install(note) -> None:
    """Start telling `note(host, port, connection)` about every send made by the code that runs now. Done once, at the first run."""
    global _note, _ready
    _note = note
    if _ready:
        return
    _ready = True
    for name in ("connect", "connect_ex"):
        _wrap(socket.socket, name, lambda s, a: _seen(a[0]) if s.family != getattr(socket, "AF_SYSTEM", -1) else None)
    for name in ("send", "sendall", "sendmsg"):
        _wrap(socket.socket, name, lambda s, a: _sends(_ends(s)))
    _wrap(socket.socket, "sendto", lambda s, a: _seen(a[-1]))
    _wrap(ssl.SSLSocket, "send", lambda s, a: _sends(_ends(s)))
    loops = [selector_events.BaseSelectorEventLoop]
    if uv := sys.modules.get("uvloop"):
        loops.append(uv.Loop)
        _wrap(uv.Loop, "create_connection", lambda s, a: _seen((a[1], a[2])) if len(a) > 2 and a[1] else None)
    for loop in loops:
        for name in ("add_reader", "add_writer"):
            _wrap(loop, name, lambda s, a: _sends(_fd_ends(a[0])))
    real = socket.getaddrinfo

    def getaddrinfo(host, *a, **k):
        out = real(host, *a, **k)
        if host and len(NAMES) < 5000:
            for x in out:
                NAMES.setdefault(str(x[4][0]), os.fsdecode(host))
        return out
    socket.getaddrinfo = getaddrinfo


# ------------------------------------------------------------------ libraries written in C
def _sent(s) -> int | None:
    """Bytes sent on a TCP connection since it was opened, from the system."""
    try:
        if sys.platform == "darwin":                               # TCP_CONNECTION_INFO
            return struct.unpack_from("Q", s.getsockopt(socket.IPPROTO_TCP, 0x106, 112), 64)[0]
        if sys.platform == "linux":                                # TCP_INFO, tcpi_bytes_sent (Linux 4.19)
            b = s.getsockopt(socket.IPPROTO_TCP, socket.TCP_INFO, 232)
            return struct.unpack_from("Q", b, 200)[0] if len(b) >= 208 else None
    except (OSError, struct.error):
        pass
    return None


def connections() -> dict[tuple, int]:
    """(local address, remote address) -> bytes sent, for the connections this process opened."""
    try:
        fds = [int(x) for x in os.listdir("/dev/fd")]
    except (OSError, ValueError):
        return {}
    out, serving = {}, set()
    for fd in fds:
        try:
            s = _socket(fd)
        except OSError:
            continue                                               # closed meanwhile
        if s is None:
            continue
        try:
            if s.family not in (socket.AF_INET, socket.AF_INET6) or not s.type & socket.SOCK_STREAM:
                continue
            local = s.getsockname()
            if peer := _peer(s):
                if (n := _sent(s)) is not None:
                    out[local, peer] = n
            else:
                serving.add(local[1])
        except OSError:
            pass
        finally:
            s.close()
    return {k: n for k, n in out.items() if k[0][1] not in serving}      # not the connections of the app's own visitors


def place(peer) -> tuple[str, int | None] | None:
    return _place(peer)
