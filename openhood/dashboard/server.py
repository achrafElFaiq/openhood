"""Serves the map and the interface on localhost, and the runs when the app is live."""

from __future__ import annotations

import json
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from ..analysis.commands import _is_test_file

STATIC = Path(__file__).parent / "static"
PAGE = {"/": ("index.html", "text/html"), "/index.html": ("index.html", "text/html"), "/style.css": ("style.css", "text/css"),
        "/page.js": ("page.js", "text/javascript")}
LOCAL = {"127.0.0.1", "localhost", "[::1]"}
WAIT = """<!DOCTYPE html><meta charset="utf-8"><title>openhood</title>{refresh}<body style="margin:0;height:100vh;display:grid;place-items:center;background:#0c0c0e;color:#e8e8ea;font:15px/1.6 -apple-system,sans-serif">
<div style="max-width:720px;padding:24px">{text}</div>"""


class Site:
    """What the interface reads. A live site is filled once the code has been analysed."""

    def __init__(self, live=None):
        self.live, self.ready, self.failed = live, False, None

    def load(self, graph: dict, model: dict, api: dict, facts: dict | None = None) -> None:
        self.root = Path(graph["root"])
        self.files = {n["file"] for n in graph["nodes"] if n.get("kind") == "module"}      # only the analysed files are readable
        self._sources = graph, model
        self.facts = json.dumps(facts).encode() if facts else None
        slim = {sid: {k: v for k, v in sc.items() if k != "statements"} for sid, sc in model["scopes"].items()}
        self.graph, self.api = json.dumps(graph, default=str).encode(), json.dumps(api).encode()
        self.model = json.dumps({"files": [{**{k: x[k] for k in ("file", "module", "scopes")}, "test": _is_test_file(x["file"])} for x in model["files"]],
                                 "scopes": slim, "errors": model["errors"]}).encode()
        self.ready = True

    def get_facts(self) -> bytes:                                 # facts per function, class and variable
        if self.facts is None:
            from ..analysis.facts import build
            self.facts = json.dumps(build(self.root, self._sources[1], self._sources[0])).encode()
        return self.facts


def _number(q: dict, name: str) -> int | None:
    """A number of the address; None when it is missing or is not one."""
    text = q.get(name, "")
    return int(text) if text.isascii() and text.isdigit() and len(text) < 16 else None


def _handler(site: Site, host: str):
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
            return (name in LOCAL or name == host) and (not origin or urlparse(origin).netloc == self.headers.get("Host"))

        def do_GET(self):
            if not self._allowed():
                return self._send(b"forbidden", "text/plain", 403)
            u = urlparse(self.path)
            q = {k: v[0] for k, v in parse_qs(u.query).items()}
            if u.path.startswith("/fonts/") and u.path[7:] in fonts:
                return self._send(fonts[u.path[7:]], "font/woff2")
            if u.path == "/api/app" and site.live:                 # known as soon as the app has started
                return self._json(site.live.about())
            if not site.ready:
                from html import escape
                text = f"The code could not be analysed.<pre style='white-space:pre-wrap;color:#f87171'>{escape(site.failed)}</pre>" if site.failed else "Reading the code…"
                return self._send(WAIT.format(text=text,
                                              refresh="" if site.failed else '<meta http-equiv="refresh" content="1">').encode(),
                                              "text/html; charset=utf-8", 503 if u.path != "/" else 200)
            if u.path in PAGE:
                name, kind = PAGE[u.path]
                return self._send((STATIC / name).read_bytes(), f"{kind}; charset=utf-8")
            if u.path == "/api/source":
                return (self._send((site.root / q["file"]).read_bytes(), "text/plain; charset=utf-8")
                        if q.get("file") in site.files else self._send(b"not found", "text/plain", 404))
            if u.path == "/api/code" and site.live:
                line = _number(q, "line")
                found = None if line is None else site.live.code(q.get("file", ""), q.get("name", ""), line)
                return self._json(found) if found else self._send(b"not found", "text/plain", 404)
            if u.path in ("/api/graph", "/api/routes", "/api/model"):
                return self._send({"/api/graph": site.graph, "/api/routes": site.api, "/api/model": site.model}[u.path])
            if u.path == "/api/facts":
                return self._send(site.get_facts())
            if u.path == "/api/live":
                return self._json({"live": bool(site.live), "openapi": site.live.openapi() if site.live else None})
            if u.path == "/api/run" and site.live and (found := site.live.events(q.get("id", ""), _number(q, "since") or 0)):
                return self._json(found)
            if u.path == "/api/runs" and site.live:
                n = {k: v for k in ("before", "after", "route") if (v := _number(q, k)) is not None}
                return self._json(site.live.store.list(only=q.get("only", ""), **n))
            if (u.path == "/api/saved" and site.live and _number(q, "id") is not None
                and (found := site.live.store.one(_number(q, "id")))):
                return self._json(found)
            if u.path == "/api/overview" and site.live:
                return self._json(site.live.store.overview())
            if u.path == "/api/known" and site.live:
                return self._json(site.live.store.known(_number(q, "route") or 0))
            if (u.path == "/api/function" and site.live and _number(q, "id") is not None
                and (found := site.live.store.function(_number(q, "id"), _number(q, "route") or 0))):
                return self._json(found)
            self._send(b"not found", "text/plain", 404)

        def do_POST(self):
            if not self._allowed() or self.headers.get("Content-Type") != "application/json":
                return self._send(b"forbidden", "text/plain", 403)
            data = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or "{}")
            if not site.live or not site.ready:
                return self._send(b"not found", "text/plain", 404)
            if self.path == "/api/run":
                return self._json({"id": site.live.run(data)})
            if self.path == "/api/cancel":
                site.live.cancel(data.get("id", ""))
                return self._json({})
            self._send(b"not found", "text/plain", 404)

    return Handler


class _Server(ThreadingHTTPServer):
    daemon_threads = True


def listen(site: Site, host: str, port: int) -> ThreadingHTTPServer:
    """Serve in the background, on `port`; when it is taken, on a port the system gives, never one the app may be about to use."""
    try:
        httpd = _Server((host, port), _handler(site, host))
    except OSError:
        httpd = _Server((host, 0), _handler(site, host))
    threading.Thread(target=httpd.serve_forever, daemon=True, name="openhood-dashboard").start()
    return httpd


def serve(graph: dict, model: dict, api: dict, host: str = "127.0.0.1", port: int = 8770, open_browser: bool = False) -> None:
    site = Site()
    site.load(graph, model, api)
    httpd = _Server((host, port), _handler(site, host))
    url = f"http://{host}:{port}/"
    print(f"[openhood] {url}")
    if open_browser:
        webbrowser.open(url)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
