"""Serves the graph JSON and the interface on localhost."""

from __future__ import annotations

import json
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from .ast_tree import file_tree
from .model import build as build_model

STATIC = Path(__file__).parent / "static"


def serve(graph: dict, host: str = "127.0.0.1", port: int = 8770, open_browser: bool = False) -> None:
    payload = json.dumps(graph, default=str).encode()
    root = Path(graph["root"])
    files = {n["file"] for n in graph["nodes"] if n.get("kind") == "module"}  # only the analysed files are readable
    model: dict = {}
    facts: dict = {}
    external: dict = {}

    def model_of(f: str) -> dict:           # built once, on first use
        if not model:
            model.update(build_model(root))
        mods = {x["module"]: x["file"] for x in model["files"]}
        info = next((x for x in model["files"] if x["file"] == f), None)
        if info is None:
            err = next((e for e in model["errors"] if e["file"] == f), {})
            return {"file": f, "error": err.get("error", "not analysed"), "line": err.get("line")}
        return {"file": f, "module": info["module"], "scopes": [model["scopes"][s] for s in info["scopes"]], "modules": mods,
                "check": {k: info[k] for k in ("code_lines", "covered_lines", "uses", "uses_resolved")}}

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
            if u.path == "/api/ast":
                f = (parse_qs(u.query).get("file") or [""])[0]
                if f not in files:
                    return self._send(b"not found", "text/plain", 404)
                tree = file_tree((root / f).read_text(encoding="utf-8", errors="replace"))
                return self._send(json.dumps(tree).encode(), "application/json")
            if u.path == "/api/facts":                        # facts per function, class and variable
                model_of("")
                if not facts:
                    from .facts import build as build_facts
                    facts.update(build_facts(root, model, graph))
                return self._send(json.dumps(facts).encode(), "application/json")
            if u.path == "/api/external":                     # library call sites each network rule marks as external
                model_of("")
                if not facts:
                    from .facts import build as build_facts
                    facts.update(build_facts(root, model, graph))
                if not external:
                    from .netcheck import RULES, features, ladder, packages
                    rows = features(facts, packages(graph.get("python") or "python3"))
                    out = []
                    for r in rows:
                        lv, steps = ladder(r)
                        out.append({**{k: r[k] for k in ("fn", "file", "line", "callee", "target", "package")}, "level": lv, "steps": steps})
                    external.update(rows=out,
                                    rules={name: [i for i, r in enumerate(rows) if rule(r)] for name, rule in RULES.items()})
                return self._send(json.dumps(external).encode(), "application/json")
            if u.path == "/api/routes":                       # FastAPI routes
                model_of("")
                from .frameworks.fastapi import routes
                return self._send(json.dumps(routes(root, model)).encode(), "application/json")
            if u.path == "/api/model" and not u.query:      # the whole project: files and their scopes
                model_of("")
                slim = {sid: {k: v for k, v in sc.items() if k != "statements"} for sid, sc in model["scopes"].items()}
                body = {"files": [{k: x[k] for k in ("file", "module", "scopes")} for x in model["files"]], "scopes": slim,
                        "errors": model["errors"]}
                return self._send(json.dumps(body).encode(), "application/json")
            if u.path == "/api/model":
                f = (parse_qs(u.query).get("file") or [""])[0]
                if f not in files:
                    return self._send(b"not found", "text/plain", 404)
                return self._send(json.dumps(model_of(f)).encode(), "application/json")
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
