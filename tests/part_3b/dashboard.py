"""Reads the dashboard's HTTP answers."""
import base64
import json
import time

from client import get

LIMIT = 300
WITHOUT_NEWS = 60  # seconds without any new request in the list: the missing ones will not come
JSON = {"Content-Type": "application/json"}


class Dashboard:
    def __init__(self, port):
        self.port = port

    def ask(self, path):
        end = time.monotonic() + LIMIT
        while (answer := get(self.port, path)).status == 503 and time.monotonic() < end:  # it is starting
            time.sleep(0.02)
        assert answer.status == 200, f"expected the dashboard to answer {path}, got {answer.status} {answer.body[:200]}"
        return json.loads(answer.body)

    def state(self):
        """total, lost and failed, without reading every request."""
        return self.ask("/api/runs")

    def requests(self):
        """Every request of the list, newest first, page after page."""
        found, page = [], self.ask("/api/runs")["runs"]
        while page:
            found += page
            page = self.ask(f"/api/runs?before={page[-1]['id']}")["runs"]
        return found

    def saved(self, id):
        return self.ask(f"/api/saved?id={id}")

    def everything(self):
        """What is saved of each request of the list."""
        return [self.saved(request["id"]) for request in self.requests()]

    def wait_for(self, count):
        """The list, once it holds `count` requests, counting the lost ones (or as it is when nothing comes any more)."""
        seen, end = -1, 0
        while True:
            state = self.state()
            ended = state["total"] + state["lost"]
            if ended != seen:
                seen, end = ended, time.monotonic() + WITHOUT_NEWS
            if ended >= count or time.monotonic() > end:
                return self.requests()
            time.sleep(0.03)

    def send(self, route, path, method="GET", query="", headers=(), body=b""):
        """Send a request from the dashboard, and give what was followed live."""
        question = {"route": route, "method": method, "path": path, "query": query, "headers": [list(h) for h in headers],
                    "body": base64.b64encode(body).decode()}
        answer = get(self.port, "/api/run", "POST", json.dumps(question), JSON)
        assert answer.status == 200, f"expected the dashboard to send {path}, got {answer.status} {answer.body[:200]}"
        id, end = json.loads(answer.body)["id"], time.monotonic() + LIMIT
        while not (live := self.ask(f"/api/run?id={id}&since=0"))["done"] and time.monotonic() < end:
            time.sleep(0.02)
        assert live["done"], f"expected {path} to end, got {len(live['events'])} events and no end"
        return live["events"]
