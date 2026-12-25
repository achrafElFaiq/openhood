"""Serves the dashboard on its own port: the page, what the app says about itself, and its runs."""

from __future__ import annotations

import errno
import json
import socket
import socketserver
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from ..say import say

STATIC = Path(__file__).parent / "static"
PAGE = {"/": ("index.html", "text/html"), "/index.html": ("index.html", "text/html"), "/style.css": ("style.css", "text/css"),
        **{f"/css/{file.name}": (f"css/{file.name}", "text/css") for file in (STATIC / "css").glob("*.css")},
        **{f"/js/{file.name}": (f"js/{file.name}", "text/javascript") for file in (STATIC / "js").glob("*.js")}}
NETWORK = ("0.0.0.0", "::", "")                                  # hosts that open the dashboard to other machines
LOCAL = {"127.0.0.1", "localhost", "[::1]"}


def _number(q: dict, name: str) -> int | None:
    """A number of the address; None when it is missing or is not one."""
    text = q.get(name, "")
    return int(text) if text.isascii() and text.isdigit() and len(text) < 16 else None


def _handler(live, host: str):
    fonts = {p.name: p.read_bytes() for p in (STATIC / "fonts").glob("*.woff2")}

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def _send(self, body: bytes, ctype: str = "application/json", code: int = 200) -> None:
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            try:
                self.wfile.write(body)
            except (BrokenPipeError, ConnectionResetError):
                pass

        def _json(self, data, code: int = 200) -> None:
            self._send(json.dumps(data).encode(), code=code)

        def _allowed(self) -> bool:
            """Another website open in the browser must not read the code or start a run."""
            name = (self.headers.get("Host") or "").rsplit(":", 1)[0]
            origin = self.headers.get("Origin")
            return (name in LOCAL or name in (host, f"[{host}]")) and (not origin or origin.split("://")[-1] == self.headers.get("Host"))

        def do_GET(self):
            self._answer(self._get)

        def do_POST(self):
            self._answer(self._post)

        def _answer(self, reply) -> None:
            """A question that fails gets the reason, not a closed connection."""
            try:
                reply()
            except ConnectionError:                      # the page was closed
                pass
            except Exception as e:
                reason = f"{type(e).__name__}: {e}"
                say(f"the dashboard could not answer {self.path.split('?')[0]}: {reason}")
                self._json({"error": reason}, 500)

        def _get(self):
            if not self._allowed():
                return self._send(b"forbidden", "text/plain", 403)
            u = urlparse(self.path)
            q = {k: v[0] for k, v in parse_qs(u.query).items()}
            if u.path.startswith("/fonts/") and u.path[7:] in fonts:
                return self._send(fonts[u.path[7:]], "font/woff2")
            if u.path == "/api/app":                 # known as soon as the app has started
                return self._json(live.about())
            if u.path in PAGE:
                name, kind = PAGE[u.path]
                return self._send((STATIC / name).read_bytes(), f"{kind}; charset=utf-8")
            if u.path == "/api/code":
                line = _number(q, "line")
                found = None if line is None else live.code(q.get("file", ""), q.get("name", ""), line)
                return self._json(found) if found else self._send(b"not found", "text/plain", 404)
            if u.path == "/api/live":
                return self._json({"live": True, "openapi": live.openapi()})
            if u.path == "/api/run" and (found := live.events(q.get("id", ""), _number(q, "since") or 0)):
                return self._json(found)
            if u.path == "/api/runs":
                n = {k: v for k in ("before", "after", "route") if (v := _number(q, k)) is not None}
                return self._json(live.store.list(only=q.get("only", ""), **n))
            if (u.path == "/api/saved" and _number(q, "id") is not None
                and (found := live.store.one(_number(q, "id")))):
                return self._json(found)
            if u.path == "/api/overview":
                return self._json(live.store.overview())
            if u.path == "/api/known":
                return self._json(live.store.known(_number(q, "route") or 0))
            if (u.path == "/api/function" and _number(q, "id") is not None
                and (found := live.store.function(_number(q, "id"), _number(q, "route") or 0))):
                return self._json(found)
            self._send(b"not found", "text/plain", 404)

        def _post(self):
            if not self._allowed() or self.headers.get("Content-Type") != "application/json":
                return self._send(b"forbidden", "text/plain", 403)
            try:
                data = json.loads(self.rfile.read(_number(self.headers, "Content-Length") or 0) or "{}")
            except ValueError:
                data = None
            if not isinstance(data, dict):
                return self._send(b"not a JSON object", "text/plain", 400)
            if self.path == "/api/run":
                return self._json({"id": live.run(data)})
            if self.path == "/api/cancel":
                live.cancel(data.get("id", ""))
                return self._json({})
            self._send(b"not found", "text/plain", 404)

    return Handler


class _Server(ThreadingHTTPServer):
    request_queue_size = 128                                     # connections that can wait: 5 by default, the next ones are refused

    def server_bind(self) -> None:
        """Without Python's own version, that asks the network for the name of this machine: it can take seconds, and the app waits."""
        socketserver.TCPServer.server_bind(self)
        self.server_name, self.server_port = self.server_address[:2]

    daemon_threads = True


class _Server6(_Server):
    address_family = socket.AF_INET6


def _answers(host: str, port: int) -> bool:
    """Another program already answers at the address that will be printed. Some systems let two programs share a port, one per address."""
    if port == 0:
        return False
    try:
        socket.create_connection(("localhost" if host in NETWORK else host, port), timeout=0.2).close()
        return True
    except OSError:
        return False


def listen(live, host: str, port: int) -> ThreadingHTTPServer:
    """Serve in the background, on `port`; when it is taken, on a port the system gives, never one the app may be about to use.
    Opened to the network, only `port` will do: a container does not publish another one."""
    server = _Server6 if ":" in host else _Server
    try:
        if _answers(host, port):
            raise OSError(errno.EADDRINUSE, "taken")
        httpd = server((host, port), _handler(live, host))
    except OSError as e:
        if host in NETWORK:
            raise OSError(f"port {port} is taken. Free it, or choose another one: openhood(app, port=...)") if e.errno == errno.EADDRINUSE else e
        httpd = server((host, 0), _handler(live, host))
    threading.Thread(target=httpd.serve_forever, daemon=True, name="openhood-dashboard").start()
    return httpd

