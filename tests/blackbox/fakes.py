"""Fake external services. HTTP echo on 9150 (+gzip on /gzip), raw TCP echo 'ACK:'+data on ports 9160-9189."""
import socketserver, threading, sys, json, gzip, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
class H(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    def log_message(self, *a): pass
    def _do(self):
        n = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(n) if n else b""
        out = json.dumps({"echo_path": self.path, "echo_body": body.decode("utf-8", "replace"), "auth_seen": self.headers.get("Authorization")}).encode()
        if self.path.startswith("/slow"): time.sleep(0.05)
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        if self.path.startswith("/gzip"):
            out = gzip.compress(out); self.send_header("Content-Encoding", "gzip")
        self.send_header("Content-Length", str(len(out)))
        self.send_header("X-Fake", "yes")
        self.end_headers(); self.wfile.write(out)
    do_GET = do_POST = _do
class T(socketserver.BaseRequestHandler):
    def handle(self):
        while True:
            try: d = self.request.recv(65536)
            except OSError: return
            if not d: return
            self.request.sendall(b"ACK:" + d)
class TS(socketserver.ThreadingTCPServer):
    allow_reuse_address = True; daemon_threads = True
if __name__ == "__main__":
    ThreadingHTTPServer.daemon_threads = True
    hs = ThreadingHTTPServer(("127.0.0.1", 9150), H)
    threading.Thread(target=hs.serve_forever, daemon=True).start()
    for p in list(range(9120, 9150)) + list(range(9160, 9190)):
        s = TS(("127.0.0.1", p), T); threading.Thread(target=s.serve_forever, daemon=True).start()
    print("ready", flush=True)
    threading.Event().wait()
