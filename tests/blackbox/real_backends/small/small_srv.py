import gzip, json, sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
class H(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    def log_message(self, *a): pass
    def do_GET(self):
        if self.path == "/redirect": self.send_response(302); self.send_header("location", "/json"); self.send_header("content-length", "0"); self.end_headers(); return
        b = gzip.compress(json.dumps({"hello": "world", "object": "list", "data": []}).encode()); self.send_response(200); self.send_header("content-type", "application/json"); self.send_header("content-encoding", "gzip"); self.send_header("content-length", str(len(b))); self.end_headers(); self.wfile.write(b)
ThreadingHTTPServer(("127.0.0.1", int(sys.argv[1])), H).serve_forever()
