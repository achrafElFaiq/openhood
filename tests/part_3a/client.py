"""Sends one request, and says what came back."""
import http.client
import socket
import struct
from dataclasses import dataclass

import websockets.sync.client

HOST, LIMIT = "127.0.0.1", 40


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
