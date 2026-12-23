"""The visitor: sends one request exactly as written, and says what came back."""
import http.client
import re
import socket
import struct
import time
from dataclasses import dataclass, field

from server import LIMIT, OneMessage, ShortConnection, close_at_once

HOST = "127.0.0.1"
GOODBYE = 5  # seconds given to a server to close a WebSocket; it does it at once, or never
CHANGES_BY_ITSELF = {"date"}
# granian says "Connection: close" or not when a body was not read: any work after the answer, even a background task, changes it
CHANGES_ON_GRANIAN = CHANGES_BY_ITSELF | {"connection"}


@dataclass
class Answer:
    """What the visitor received. `end` says how it ended: complete, cut, left, or a WebSocket close code."""

    status: int | None
    headers: list = field(default_factory=list)
    body: bytes = b""
    end: str = "complete"
    crash_page: list = field(default_factory=list)  # texts of a debug=True page, which is compared differently

    def visible(self):
        """What must be the same with and without OpenHood."""
        headers = sorted((k.lower(), v) for k, v in self.headers)
        ignored = CHANGES_ON_GRANIAN if ("server", "granian") in headers else CHANGES_BY_ITSELF
        headers = [(name, value) for name, value in headers if name not in ignored]
        return self.status, headers, self.body, self.end


def send(port, method, target, headers=None, body=None, connection=None, leave=False):
    """One HTTP request. `body` is bytes, or a list of bytes sent in chunks. `leave`: go away at the first bytes."""
    kind = OneMessage if leave else ShortConnection
    own = connection or kind(HOST, port, timeout=LIMIT)
    headers = {"Host": HOST, **(headers or {})}
    try:
        own.putrequest(method, target, skip_host=True, skip_accept_encoding=True)
        chunked = isinstance(body, list)
        if chunked:
            headers["Transfer-Encoding"] = "chunked"
        elif body is not None:
            headers["Content-Length"] = str(len(body))
        for name, value in headers.items():
            own.putheader(name, value)
        own.endheaders(iter(body) if chunked else body, encode_chunked=chunked)
        return read_answer(own.getresponse(), leave)
    except (ConnectionError, http.client.BadStatusLine):
        return Answer(None, end="cut")
    finally:
        if connection is None:
            own.close()


def read_answer(response, leave=False):
    answer = Answer(response.status, response.getheaders())
    try:
        answer.body = response.read(1) if leave else response.read()
        answer.end = "left" if leave else "complete"
    except http.client.IncompleteRead as error:
        answer.body, answer.end = error.partial, "cut"
    except TimeoutError:  # an answer that never ends: it was read long enough
        answer.end = "left"
    if leave:
        response.close()
    return answer


def open_and_send(port, data):
    """Open a connection and send these bytes, without reading the answer."""
    sock = socket.create_connection((HOST, port), timeout=LIMIT)
    sock.sendall(data)
    return sock


def send_raw(port, data):
    """Send these bytes, read until the server closes. The answers are cut at each status line."""
    with open_and_send(port, data) as sock:
        received = b""
        while piece := sock.recv(65536):
            received += piece
    starts = [m.start() for m in re.finditer(rb"HTTP/1\.[01] \d{3} ", received)]
    parts = [received[a:b] for a, b in zip(starts, [*starts[1:], None])]
    return [raw_answer(part) for part in parts]


def raw_answer(part):
    head, _, body = part.partition(b"\r\n\r\n")
    first, *lines = head.decode("latin-1").split("\r\n")
    return Answer(int(first.split()[1]), [tuple(line.split(": ", 1)) for line in lines], body)


def websocket(port, target, messages=(), leave="close", headers=None, subprotocols=None):
    """One WebSocket. leave: 'close' politely, 'cut' the connection, or 'wait' for the server to close.

    Written with a plain socket: a WebSocket library may wait or retry by itself.
    """
    headers = {"Host": HOST, "Connection": "Upgrade", "Upgrade": "websocket", "Sec-WebSocket-Version": "13", "Sec-WebSocket-Key": "MDEyMzQ1Njc4OWFiY2RlZg==", **(headers or {})}
    if subprotocols:
        headers["Sec-WebSocket-Protocol"] = ", ".join(subprotocols)
    request = f"GET {target} HTTP/1.1\r\n" + "".join(f"{k}: {v}\r\n" for k, v in headers.items()) + "\r\n"
    with open_and_send(port, request.encode()) as sock, sock.makefile("rb") as stream:
        close_at_once(sock)
        answer = raw_answer(read_head(stream))
        if answer.status != 101:
            size = next((int(v) for k, v in answer.headers if k.lower() == "content-length"), 0)
            answer.body, answer.end = stream.read(size), "refused"
            return answer
        received = []
        for message in messages:
            sock.sendall(frame(TEXT, message.encode()))
            received.append(read_frame(stream)[1])
        if leave == "cut":
            answer.end = "cut by the visitor"
        else:
            try:
                answer.end = finish_websocket(sock, stream, received, leave)
            except ConnectionError:  # the server closed first, while we were closing
                answer.end = "closed by both"
        answer.body = b"\n".join(received)
        return answer


def read_head(stream):
    """The status line and the headers of an answer, up to the empty line."""
    head = b""
    while not head.endswith(b"\r\n\r\n"):
        line = stream.readline()
        if not line:
            raise ConnectionError("the server closed before answering")
        head += line
    return head


TEXT, CLOSE = 1, 8


def finish_websocket(sock, stream, received, leave):
    """Close politely, or keep what the server sends until it closes. Returns the server's close code."""
    if leave == "close":
        sock.sendall(frame(CLOSE, struct.pack(">H", 1000)))
    end = time.monotonic() + GOODBYE
    while time.monotonic() < end:
        kind, content = read_frame(stream)
        if kind == CLOSE:
            if leave == "wait":
                sock.sendall(frame(CLOSE, content))
            return f"close code {struct.unpack('>H', content[:2])[0] if content else None}"
        if kind == TEXT:
            received.append(content)
    return "the server goes on"


def frame(kind, content):
    """A short WebSocket frame. The mask is 0000: the content is not changed."""
    assert len(content) < 126
    return bytes([0x80 | kind, 0x80 | len(content)]) + bytes(4) + content


def read_frame(stream):
    """(kind, content); an end without a close frame is told as a close without code."""
    head = stream.read(2)
    if len(head) < 2:
        return CLOSE, b""
    size = head[1] & 0x7F
    if size == 126:
        size = struct.unpack(">H", stream.read(2))[0]
    elif size == 127:
        size = struct.unpack(">Q", stream.read(8))[0]
    return head[0] & 0x0F, stream.read(size)
