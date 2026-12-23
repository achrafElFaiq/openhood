"""A free port for a server that will start a moment later.

Asking the system for a free port and releasing it is not enough: until the server opens it, another test can get it.
So a test holds the UDP port with the same number, which no server here uses: only one process can have it.
The ports are below the ones the systems give to outgoing connections."""
import itertools
import os
import socket
from collections import deque

FIRST, COUNT = 10_000, 20_000
_numbers = itertools.count(os.getpid() * 101)  # processes start far from each other, and a port is not used twice in a row
_held = deque(maxlen=60)  # the last ones are enough, and a process can only have so many open files


def free_port():
    for number in itertools.islice(_numbers, COUNT):
        port = FIRST + number % COUNT
        holder = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            holder.bind(("127.0.0.1", port))
            with socket.socket() as server:
                server.bind(("127.0.0.1", port))
        except OSError:
            holder.close()
            continue
        _held.append(holder)
        return port
    raise RuntimeError("no free port")
