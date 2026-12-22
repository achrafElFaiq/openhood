"""A stand-in for a payment provider, so the example runs without accounts or keys: python payments.py"""
import json
import random
from http.server import BaseHTTPRequestHandler, HTTPServer


class Charges(BaseHTTPRequestHandler):
    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if body.get("card") == "4000 0000 0000 0002":
            status, answer = 402, {"error": "card declined"}
        else:
            status, answer = 200, {"id": f"ch_{random.randint(10_000, 99_999)}", "amount": body["amount"], "status": "paid"}
        data = json.dumps(answer).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    HTTPServer(("127.0.0.1", 8001), Charges).serve_forever()
