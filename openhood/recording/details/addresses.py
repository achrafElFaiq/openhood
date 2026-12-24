"""The two ends of a connection, and the address to show for it."""

from __future__ import annotations

import os
import socket

MAX_NAMES = 5000
name_of_address: dict[str, str] = {}                             # "93.184.215.14" -> "example.com", as the app looked it up
ports_of_the_app: set[int] = set()                               # an answer to a visitor is not a call to the outside


def remember_name(host, address) -> None:
    if host and len(name_of_address) < MAX_NAMES:
        name_of_address.setdefault(str(address), os.fsdecode(host))


def to_show(address) -> tuple[str, int | None] | None:
    """(host, port). None for the pairs of sockets that a process opens to itself: they have no address."""
    if isinstance(address, tuple) and len(address) >= 2:
        host = str(address[0]).removeprefix("::ffff:")
        return ("localhost" if host in ("127.0.0.1", "::1") else name_of_address.get(host, host)), address[1]
    if isinstance(address, (str, bytes)) and address:            # a local socket: its file
        return os.fsdecode(address), None
    return None


def other_end(connection) -> tuple | str | None:
    try:
        return socket.socket.getpeername(connection)
    except (OSError, ValueError):
        return None


def both_ends(connection) -> tuple | None:
    """(ours, the other one). A connection is known by both: its number alone is given again to the next one."""
    other = other_end(connection)
    return (socket.socket.getsockname(connection), other) if other else None


def is_visitor(our_end) -> bool:
    """Our end is a port of the app: someone who sends it a request is at the other end."""
    return isinstance(our_end, tuple) and our_end[1] in ports_of_the_app
