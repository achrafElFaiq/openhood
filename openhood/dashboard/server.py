"""Serves the dashboard on its own port: the page, what the app says about itself, and its runs."""

from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

STATIC = Path(__file__).parent / "static"
PAGE = {"/": ("index.html", "text/html"), "/index.html": ("index.html", "text/html"), "/style.css": ("style.css", "text/css"),
        "/page.js": ("page.js", "text/javascript")}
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
            return (name in LOCAL or name == host) and (not origin or origin.split("://")[-1] == self.headers.get("Host"))

        def do_GET(self):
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

        def do_POST(self):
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
    daemon_threads = True


def listen(live, host: str, port: int) -> ThreadingHTTPServer:
    """Serve in the background, on `port`; when it is taken, on a port the system gives, never one the app may be about to use."""
    try:
        httpd = _Server((host, port), _handler(live, host))
    except OSError:
        httpd = _Server((host, 0), _handler(live, host))
    threading.Thread(target=httpd.serve_forever, daemon=True, name="openhood-dashboard").start()
    return httpd

