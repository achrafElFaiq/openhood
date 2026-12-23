"""Every combination of: middlewares x place of openhood(app) x kind of route x method and body x way of ending.

For each arrangement of middlewares the same requests are sent to four servers: without OpenHood, then with
openhood(app) written first, in the middle, last. The lists must be right, and the answers the same as without.
"""
import itertools
import re
from pathlib import Path

import client
import server as servers
from compare import WAIT_FOR_LIST, Entry, check_list
from own_projects import seen_differences

FOLDER = Path(__file__).resolve().parent / "combinations"
MIDDLEWARES = ["none", "asgi", "asgi-copy", "asgi-crash", "http", "http-twice", "rewrite", "all"]
REQUEST = re.compile(r"([A-Z]+) (/\S*/\S*)")
PAUSE = 100  # requests sent before looking at the list
PLACES = ["first", "middle", "last"]

# kind of route: (address, declared path); {e} is the way of ending, {n} the number of the request
KINDS = {
    "app": ("/app/{e}/{n}", "/app/{ending}/{n}"),
    "router": ("/router/{e}/{n}", "/router/{ending}/{n}"),
    "nested routers": ("/nested/deep/{e}/{n}", "/nested/{level}/{ending}/{n}"),
    "converter": ("/converter/{e}/{n}", "/converter/{ending}/{n:int}"),
    "starlette": ("/starlette/{e}/{n}", "/starlette/{ending}/{n}"),
    "mounted fastapi": ("/mounted/north/{e}/{n}", "/mounted/{area}/{ending}/{n}"),
    "mounted starlette": ("/old/{e}/{n}", "/old/{ending}/{n}"),
    "host": ("/{e}/{n}", "/{ending}/{n}"),
    "added while running": ("/late/{e}/{n}", "/late/{ending}/{n}"),
}
ENDINGS = ["ok", "error", "own-error", "crash", "redirect", "empty", "stream", "stream-crash", "background", "refused", "stopped", "changed", "invalid"]
SOCKET_ENDINGS = ["echo", "close", "refuse", "crash-before", "crash-after", "stopped"]
# When the server closes with a part of this body unread, TCP throws away what the visitor has not read yet, or not:
# after a crash in the middle of an answer, the request must be listed but what the visitor saw is not compared.
BIG = b"0123456789" * 20_000
BODIES = {
    "none": ({}, None),
    "json": ({"Content-Type": "application/json"}, b'{"a": 1}'),
    "form": ({"Content-Type": "application/x-www-form-urlencoded"}, b"a=1&b=2"),
    "files": ({"Content-Type": "multipart/form-data; boundary=b"}, b'--b\r\nContent-Disposition: form-data; name="f"; filename="f"\r\n\r\nx\r\n--b--\r\n'),
    "pieces": ({}, [b"one", b"two"]),
    "big": ({}, BIG),
}
SENDS = [("POST", body) for body in BODIES] + [
    ("GET", "none"), ("HEAD", "none"), ("OPTIONS", "none"), ("DELETE", "none"), ("DELETE", "json"), ("PUT", "json"), ("PUT", "pieces"), ("PATCH", "form"),
]


def names():
    return [f"middlewares_{m}" for m in MIDDLEWARES]


def combinations():
    """(method, address, headers, body, declared path), always in the same order, each with its own number."""
    numbers = itertools.count(1)
    for (kind, (address, route)), ending, (method, body) in itertools.product(KINDS.items(), ENDINGS, SENDS):
        headers, content = BODIES[body]
        target = address.format(e=ending, n=next(numbers)) + ("?size=wrong" if ending == "invalid" else "")
        yield method, target, {**headers, **host(kind)}, content, route
    for (kind, (address, route)), ending in itertools.product(KINDS.items(), SOCKET_ENDINGS):
        live, declared = "live/" + ending, route.replace("{ending}", "live/{ending}")
        yield "WEBSOCKET", address.format(e=live, n=next(numbers)), host(kind), None, declared


def host(kind):
    return {"Host": "tenant.test"} if kind == "host" else {}


class Visitor:
    """Sends every combination to one server."""

    def __init__(self, server, kind, prefix=""):
        self.kind = kind
        self.prefix = prefix  # what a middleware removes from the address
        self.server, self.port, self.answers, self.expected = server, server.port, [], []
        self.markers, self.late = 0, False

    def call(self, method, target, headers, body, route):
        target = self.prefix + target
        if method == "WEBSOCKET":
            messages = ["hello"] if "/echo/" in target else []
            answer = client.websocket(self.port, target, messages, "wait", headers)
        else:
            answer = client.send(self.port, method, target, headers, body)
        seen = client.Answer(None, end="depends on the moment") if "/stream-crash/" in target and body == BIG else answer
        self.answers.append((f"{method} {target}", seen))
        self.expected.append(Entry(method, target.partition("?")[0], route, servers.status_to_list(self.kind, method, answer.status)))

    def call_everything(self):
        self.call("POST", "/add-late", {}, None, "/add-late")
        for i, combination in enumerate(combinations()):
            self.call(*combination)
            if i % PAUSE == 0:
                self.pause()

    def pause(self):
        """Wait until OpenHood has listed what was sent: a queue that is too full loses requests, which volume tests."""
        marker = self.send_marker()
        self.expected.append(marker)
        if self.server.pages and not self.late:
            seen = lambda: marker.path in [run["path"] for run in self.server.read_page()["runs"]]  # noqa: E731
            self.late = not servers.wait_until(seen, WAIT_FOR_LIST)

    def send_marker(self):
        self.markers += 1
        self.call("GET", f"/last/{self.markers}", {}, None, "/last/{n}")
        return self.expected.pop()


def run(name, kind="uvicorn"):
    middlewares = name.removeprefix("middlewares_")
    plain, _, plain_server = visit(kind, middlewares, "none", with_openhood=False)
    sent, problems = len(plain.answers), []
    for place in PLACES:
        visitor, found, server = visit(kind, middlewares, place)
        found += servers.log_differences(plain_server, server)
        sent += len(visitor.answers)
        problems += [(place, p) for p in found + seen_differences(plain, visitor)]
    return sent, summary(problems), None


def summary(problems):
    """Hundreds of combinations can fail for one reason: one line for each kind of problem and method, with an example."""
    groups = {}
    for place, problem in problems:
        method, address = REQUEST.search(problem).groups() if REQUEST.search(problem) else ("", "/-/")
        group = groups.setdefault((problem.partition(":")[0], method), {"places": set(), "endings": set(), "examples": []})
        group["places"].add(place)
        group["endings"].add(address.split("/")[-2])
        group["examples"].append(problem)
    merged = {}  # the methods that fail in the same way
    for (what, method), g in groups.items():
        same = merged.setdefault((what, tuple(sorted(g["places"])), tuple(sorted(g["endings"]))), {"methods": [], "examples": []})
        same["methods"].append(method)
        same["examples"] += g["examples"]
    return [
        f"{len(m['examples'])} x {what}, {' '.join(m['methods'])}; openhood(app) {', '.join(places)}; endings: {', '.join(endings)}\n         for example {m['examples'][0]}"
        for (what, places, endings), m in merged.items()
    ]


def visit(kind, middlewares, place, with_openhood=True):
    make = lambda port: servers.server_command(kind, "app:app", port)  # noqa: E731
    with servers.Server(make, FOLDER, env={"MIDDLEWARES": middlewares, "PLACE": place}, with_openhood=with_openhood) as server:
        visitor = Visitor(server, kind, "/fr" if middlewares == "rewrite" else "")
        visitor.call_everything()
        if with_openhood:
            return visitor, check_list(server, visitor.expected, visitor.send_marker), server
        visitor.send_marker()
        return visitor, [], server
