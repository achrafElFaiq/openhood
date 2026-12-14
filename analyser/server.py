"""Serves the graph JSON and the interface on localhost."""

from __future__ import annotations

import json
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

STATIC = Path(__file__).parent / "static"


def serve(graph: dict, host: str = "127.0.0.1", port: int = 8770, open_browser: bool = False) -> None:
    payload = json.dumps(graph, default=str).encode()
    root = Path(graph["root"])
    files = {n["file"] for n in graph["nodes"] if n.get("kind") == "module"}  # only the analysed files are readable
    fonts = {p.name: p.read_bytes() for p in (STATIC / "fonts").glob("*.woff2")}

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def _send(self, body: bytes, ctype: str, code: int = 200) -> None:
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            u = urlparse(self.path)
            if u.path in ("/", "/index.html"):
                return self._send((STATIC / "index.html").read_bytes(), "text/html; charset=utf-8")
            if u.path == "/api/graph":
                return self._send(payload, "application/json")
            if u.path == "/api/source":
                f = (parse_qs(u.query).get("file") or [""])[0]
                if f not in files:
                    return self._send(b"not found", "text/plain", 404)
                return self._send((root / f).read_bytes(), "text/plain; charset=utf-8")
            if u.path.startswith("/fonts/") and u.path[7:] in fonts:
                return self._send(fonts[u.path[7:]], "font/woff2")
            self._send(b"not found", "text/plain", 404)

    httpd = ThreadingHTTPServer((host, port), Handler)
    url = f"http://{host}:{port}/"
    print(f"[codebase-analyser] {url}")
    if open_browser:
        webbrowser.open(url)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
