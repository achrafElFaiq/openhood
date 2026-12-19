"""Which line of the project sends something over the network, seen while a run is recorded. Nothing is guessed from names.

Python code sends through `socket`; event loops tell which connections they wait for. A library written in C does neither:
its connections are found by asking the system how many bytes each one has sent, before and after the line.
"""

from __future__ import annotations

import gzip
import json
import os
import re
import zlib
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
_data = None                                                     # ("out" or "in", which connection, bytes) -> None: what Python code sends and receives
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


def _tls(b) -> bool:
    """Bytes already encrypted: their words are read where they are encrypted, not here."""
    return len(b) > 2 and 0x14 <= b[0] <= 0x17 and b[1] == 3


def _give(way: str, obj, data) -> None:
    if not _data or not data:
        return
    data = bytes(data)
    if isinstance(obj, ssl.SSLObject):
        key = "o", id(obj)
    else:
        if _tls(data) and not isinstance(obj, ssl.SSLSocket):
            return
        try:
            key = "s", obj.fileno()
        except OSError:
            return
    _data(way, key, data)


def _after(cls, name, then) -> None:
    """Like _wrap, once the call returned: what was received is known only then."""
    real = getattr(cls, name, None)
    if real is None:
        return

    def call(self, *a, **k):
        out = real(self, *a, **k)
        if _data and not getattr(_here, "busy", False):
            _here.busy = True
            try:
                then(self, a, out)
            except Exception:
                pass
            finally:
                _here.busy = False
        return out
    call.__name__, call.__doc__, call.__wrapped__ = name, getattr(real, "__doc__", None), real
    try:
        setattr(cls, name, call)
    except TypeError:
        pass


def _filled(a, n):
    """What a recv_into or a read into a buffer put there."""
    return bytes(memoryview(a[0] if a and not isinstance(a[0], int) else a[1])[:n]) if isinstance(n, int) and n > 0 else b""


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


def install(note, data=None) -> None:
    """Start telling `note(host, port, connection)` about every send made by the code that runs now, and `data` what goes out and comes back. Done once, at the first run."""
    global _note, _data, _ready
    _note, _data = note, data
    if _ready:
        return
    _ready = True
    for name in ("connect", "connect_ex"):
        _wrap(socket.socket, name, lambda s, a: _seen(a[0]) if s.family != getattr(socket, "AF_SYSTEM", -1) else None)
    for name in ("send", "sendall"):
        _wrap(socket.socket, name, lambda s, a: (_sends(_ends(s)), _give("out", s, a[0] if a else b"")))
    _wrap(socket.socket, "sendmsg", lambda s, a: _sends(_ends(s)))
    _wrap(socket.socket, "sendto", lambda s, a: _seen(a[-1]))
    for name in ("send", "sendall", "write"):
        _wrap(ssl.SSLSocket, name, lambda s, a: (_sends(_ends(s)), _give("out", s, a[0] if a else b"")))
    _wrap(ssl.SSLObject, "write", lambda s, a: _give("out", s, a[0] if a else b""))      # asyncio encrypts here: the words before they are encrypted
    for cls in (socket.socket, ssl.SSLSocket):
        _after(cls, "recv", lambda s, a, out: _give("in", s, out))
        _after(cls, "recv_into", lambda s, a, out: _give("in", s, _filled(a, out)))
    _after(ssl.SSLSocket, "read", lambda s, a, out: _give("in", s, out if isinstance(out, bytes) else _filled(a, out)))
    _after(ssl.SSLObject, "read", lambda s, a, out: _give("in", s, out if isinstance(out, bytes) else _filled(a, out)))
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


_NONE: set = set()                                               # kinds of objects that hold no connection


def foreign(func) -> bool:
    """A function of a C library called through ctypes: its first argument may be a connection's number."""
    return any(c.__name__ == "CFuncPtr" for c in type(func).__mro__)


def held(obj, kind=None):
    """The connection an object holds, as a second handle to close after use; None when it holds none.
    Python's own convention: an object that is a connection has `fileno()`. A DB-API cursor (PEP 249) holds its `connection`."""
    if obj is None or (kind and type(obj) is not kind):
        return None
    t = type(obj)
    if t in _NONE:
        return None
    try:
        if t is int:
            if kind is not int:                                    # a number is a connection only for a C function that takes one
                return None
            fd = obj
        elif callable(getattr(t, "fileno", None)):
            fd = obj.fileno()
        elif callable(getattr(t, "execute", None)) and callable(getattr(t, "fetchone", None)) and (c := getattr(obj, "connection", None)) is not None and callable(getattr(type(c), "fileno", None)):
            fd = c.fileno()
        else:
            if len(_NONE) < 5000:
                _NONE.add(t)
            return None
        if type(fd) is not int or fd < 0:
            return None
        s = _socket(fd)
    except (OSError, ValueError, AttributeError, TypeError):
        return None
    if s is None:
        return None
    try:
        if s.family in (socket.AF_INET, socket.AF_INET6, socket.AF_UNIX) and s.type & socket.SOCK_STREAM and _peer(s) and not (s.family != socket.AF_UNIX and s.getsockname()[1] in SERVING):
            return s
    except OSError:
        pass
    s.close()
    return None


def sent(s) -> int | None:
    return _sent(s) if s.family in (socket.AF_INET, socket.AF_INET6) else None


def peer(s):
    return _peer(s)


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


# ------------------------------------------------------------------ what was sent, made readable
_HIDDEN = {"authorization", "proxy-authorization", "cookie", "set-cookie"}


def readable(raw: bytes, limit: int = 20_000) -> str:
    """HTTP: its first line, its headers (secrets hidden) and its body, unzipped and laid out when it is JSON. Other text as it is."""
    from .show import hide, secret
    if not raw:
        return ""
    head, sep, body = raw.partition(b"\r\n\r\n")
    if sep and re.match(rb"(HTTP/\d[\d.]* \d{3}|[A-Z]+ \S+ HTTP/\d)", head):
        lines = head.decode("latin-1").split("\r\n")
        fields = [l.partition(":") for l in lines[1:]]
        h = {k.strip().lower(): v.strip() for k, _, v in fields}
        if "chunked" in h.get("transfer-encoding", ""):
            body = _dechunk(body)
        if any(z in h.get("content-encoding", "") for z in ("gzip", "deflate")):
            try:
                body = zlib.decompress(body, 47)
            except zlib.error:
                pass
        shown = [lines[0]] + [f"{k.strip()}: {'•••' if k.strip().lower() in _HIDDEN or secret(k) else v.strip()}" for k, _, v in fields]
        text = "\n".join(shown) + "\n\n" + _body(body)
    else:
        text = _body(raw)
    text = hide(text)
    return text if len(text) <= limit else text[:limit] + f"\n… {len(text) - limit:,} more characters"


def _dechunk(b: bytes) -> bytes:
    out = bytearray()
    while b:
        size, _, rest = b.partition(b"\r\n")
        try:
            n = int(size.split(b";")[0], 16)
        except ValueError:
            return bytes(out) + b
        if n == 0:
            break
        out += rest[:n]
        b = rest[n + 2:]
    return bytes(out)


def _body(b: bytes) -> str:
    if not b:
        return ""
    try:
        text = b.decode("utf-8")
    except UnicodeDecodeError:
        return f"{len(b):,} bytes, not text"
    if sum(c < " " and c not in "\n\r\t" for c in text[:2000]) > 20:
        return f"{len(b):,} bytes, not text"
    try:
        return json.dumps(json.loads(text), indent=2, ensure_ascii=False)
    except ValueError:
        return text
