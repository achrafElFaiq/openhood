"""Fake outside service. Logs every request it gets (ground truth for external calls)."""
import json, os, sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
LOG = os.environ["UPSTREAM_LOG"]
class H(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    def _do(self):
        n = int(self.headers.get("content-length") or 0)
        body = self.rfile.read(n).decode()
        with open(LOG, "a") as f: f.write(f"{self.command} {self.path} {body}\n")
        out = json.dumps({"stock": 7, "path": self.path}).encode()
        self.send_response(200); self.send_header("content-type", "application/json")
        self.send_header("content-length", str(len(out))); self.end_headers(); self.wfile.write(out)
    do_GET = do_POST = _do
    def log_message(self, *a): pass
ThreadingHTTPServer(("127.0.0.1", int(sys.argv[1])), H).serve_forever()
