"""Sends one request, and says what came back."""
import asyncio
import http.client
import itertools
import re
import socket
import struct
import threading
import time
from dataclasses import dataclass

import websockets.sync.client

HOST, LIMIT = "127.0.0.1", 300


@dataclass
class Answer:
    status: int | None
    headers: list
    body: bytes


def get(port, path, method="GET", body=None, headers=None):
    connection = http.client.HTTPConnection(HOST, port, timeout=LIMIT)
    try:
        connection.connect()
        # nothing of the connection is kept by the system after its end: thousands of them would use all the ports
        connection.sock.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack("ii", 1, 0))
        connection.request(method, path, body, headers or {})
        response = connection.getresponse()
        kept = sorted((k.lower(), v) for k, v in response.getheaders() if k.lower() != "date")
        try:
            return Answer(response.status, kept, response.read())
        except http.client.IncompleteRead as cut:
            return Answer(response.status, kept, cut.partial + b" (cut)")
    except (OSError, http.client.HTTPException) as error:
        return Answer(None, [], repr(error).encode())
    finally:
        connection.close()


def raw_get(port, path):
    """For answers that http.client refuses, such as an unusual status code. Reads until the server closes."""
    try:
        with socket.create_connection((HOST, port), timeout=LIMIT) as client:
            client.sendall(f"GET {path} HTTP/1.1\r\nHost: {HOST}\r\nConnection: close\r\n\r\n".encode())
            received = b"".join(iter(lambda: client.recv(65536), b""))
    except OSError as error:
        return Answer(None, [], repr(error).encode())
    head, _, body = received.partition(b"\r\n\r\n")
    return Answer(int(head.split()[1]) if head else None, [], body)


def talk(port, path, messages):
    """A WebSocket: send each message and wait for its answer, then leave."""
    with websockets.sync.client.connect(f"ws://{HOST}:{port}{path}", proxy=None, open_timeout=LIMIT) as socket_:
        answers = []
        for message in messages:
            socket_.send(message)
            answers.append(socket_.recv(LIMIT))
    return Answer(101, [], repr(answers).encode())


def accepts_connections(port):
    try:
        socket.create_connection((HOST, port), timeout=1).close()
        return True
    except OSError:
        return False


@dataclass
class Reply:
    path: str
    status: int
    body: bytes
    at: float  # time.monotonic() when the last byte came


def flood(port, paths, connections=50, keep=None, pause=0):
    """Send many GET requests at once on a few connections, and give the replies in the order they came.
    A connection that breaks (the app was stopped) sends nothing more. `keep` is a list to fill, to read it meanwhile.
    With a `pause` (seconds) after each reply, the requests come steadily and not as fast as possible."""
    replies, waiting = [] if keep is None else keep, iter(paths)

    async def send_until_the_end():
        try:
            reader, writer = await asyncio.open_connection(HOST, port)
        except OSError:
            return
        try:
            for path in waiting:
                writer.write(f"GET {path} HTTP/1.1\r\nHost: {HOST}\r\n\r\n".encode())
                head = await asyncio.wait_for(reader.readuntil(b"\r\n\r\n"), LIMIT)
                length = int(re.search(rb"content-length: (\d+)", head.lower())[1])
                body = await reader.readexactly(length)
                replies.append(Reply(path, int(head.split()[1]), body, time.monotonic()))
                await asyncio.sleep(pause)
        except (OSError, asyncio.IncompleteReadError):
            pass
        finally:
            writer.transport.abort()

    async def everyone():
        await asyncio.gather(*(send_until_the_end() for _ in range(connections)))

    asyncio.run(everyone())
    if keep is None and len(replies) != len(paths):
        raise AssertionError(f"expected {len(paths)} answers, got {len(replies)}")
    return replies


class Flood(threading.Thread):
    """A flood that goes on beside the test, until the app stops answering or `end` is called."""

    def __init__(self, port, route, connections=10, pause=0.02, first=0):
        super().__init__(daemon=True)
        self.replies, self.sent, self.over = [], [], False
        self.options = (port, self._paths(route, first), connections, self.replies, pause)
        self.start()

    def _paths(self, route, first):
        for n in itertools.count(first):
            if self.over:
                return
            self.sent.append(f"{route}/{n}")
            yield self.sent[-1]

    def run(self):
        flood(*self.options)

    def end(self):
        self.over = True
        self.join(LIMIT)
        return self.replies
