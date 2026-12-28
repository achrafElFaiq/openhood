"""Run the small projects of projects/: with OpenHood the list must be right, and the visitor must see no difference.

Each expected.json is written by hand. "steps" are done in order:

    {"send": "GET /books/1", "route": "/books/{n}"}      one request, and the route it must be listed with
    {"send": "GET /nothing"}                             no route: it must not be listed

Next to "steps": root_path (given to the server), marker (the last request, when it is not GET /last/request),
dashboard (its address may be printed later than the start).

Options of a step:
    headers, body, chunks, repeat_body      what is sent (repeat_body: the body is this text, that many times)
    method, path                            what must be listed, when it is not simply what is sent
    status                                  the status to list, when the visitor cannot know it; "any": not checked
    also                                    other lines to list: [method, path, route, status]
    repeat: [first, last], steps: [steps]   the same steps several times, $n is the number of the turn
    crash_page: [texts]                     the page of a crash with debug=True: only more layers may be added
    leave: true                             read the first bytes of the answer, then go away
    open: "a"  /  close: "a"                send and do not wait  /  go away without reading
    start: "a"  /  finish: "a"              send and read the first byte  /  read the rest
    same_connection: [steps]                these requests on one connection
    raw: [texts], listed: [steps]           bytes sent as they are; one "listed" for each answer
    root_path_in_address: true              only for servers that add their root path to the address
    WS as method                            a WebSocket: messages, leave ("close", "cut", "wait"), subprotocols
"""
import json
from pathlib import Path

import client
import server as servers
from compare import WAIT_FOR_LIST, Entry, check_list
from requests_for_routes import decoded

FOLDER = Path(__file__).resolve().parent / "projects"
MARKER = {"send": "GET /last/request", "route": "/last/request"}  # every project has this route


def names():
    return sorted(p.parent.name for p in FOLDER.glob("*/expected.json"))


def run(name, kind="uvicorn"):
    settings = json.loads((FOLDER / name / "expected.json").read_text())
    steps, marker = settings["steps"], settings.get("marker", MARKER)
    if kind in servers.KEEPS_THE_ADDRESS:
        steps = [step for step in steps if not step.get("root_path_in_address")]
    with start(name, kind, with_openhood=False) as plain_server:
        plain = Visitor(plain_server.port, marker)
        plain.do(steps)
        plain.send_marker()
    with start(name, kind) as server:
        visitor = Visitor(server.port, marker)
        visitor.do(steps)
        if not servers.wait_until(server.find_pages, WAIT_FOR_LIST):
            return visitor.sent, ["NO DASHBOARD: OpenHood printed no address, so nothing can be read"], None
        problems = check_list(server, visitor.expected, visitor.send_marker)
    problems += seen_differences(plain, visitor) + servers.log_differences(plain_server, server)
    return visitor.sent + plain.sent, problems, None


def start(name, kind, with_openhood=True):
    settings = json.loads((FOLDER / name / "expected.json").read_text())
    make = lambda port: servers.server_command(kind, "app:app", port, root_path=settings.get("root_path", ""))  # noqa: E731
    return servers.Server(make, FOLDER / name, with_openhood=with_openhood, dashboards=0 if "dashboard" in settings else 1)


def seen_differences(plain, watched):
    """What the visitor received, without and with OpenHood, answer by answer."""
    problems = []
    for (sent, without), (_, with_it) in zip(plain.answers, watched.answers):
        if without.crash_page and with_it.crash_page:
            problems += crash_page_differences(sent, without, with_it)
        elif without.visible() != with_it.visible():
            problems.append(f"THE VISITOR SEES A DIFFERENCE: {sent}\n         without {short(without)}\n         with    {short(with_it)}")
    return problems


def crash_page_differences(sent, without, with_it):
    """debug=True: the page may list more layers. The status, the headers and the app's own error must stay."""

    def rest(answer):
        status, headers, _, end = answer.visible()
        return status, [h for h in headers if h[0] != "content-length"], end

    page, plain_page = with_it.body.decode(), without.body.decode()
    problems = [f"{text!r} is not in the page" for text in without.crash_page if text not in page or text not in plain_page]
    if rest(without) != rest(with_it):
        problems.append(f"without {rest(without)}, with {rest(with_it)}")
    if ("content-type", "text/plain; charset=utf-8") in rest(without)[1]:
        remaining = iter(page.splitlines())  # every line of the page without OpenHood, in the same order
        problems += [f"this line is gone: {line}" for line in plain_page.splitlines() if line not in remaining][:3]
    return [f"THE CRASH PAGE LOST SOMETHING: {sent}: {p}" for p in problems]


def short(answer):
    return str(answer.visible())[:400]


class Visitor:
    """Does the steps of a project; keeps the answers and what must be listed."""

    def __init__(self, port, marker):
        self.port, self.marker = port, marker
        self.sent = 0
        self.answers = []
        self.expected = []
        self.opened = {}

    def do(self, steps):
        for step in steps:
            if "same_connection" in step:
                self.keep_connection(step["same_connection"])
            elif "repeat" in step:
                self.repeat(*step["repeat"], step["steps"])
            elif "raw" in step:
                self.send_raw(step)
            elif "open" in step:
                self.opened[step["open"]] = client.open_and_send(self.port, plain_request(step))
                self.sent += 1
                self.expect(step, None)
            elif "start" in step:
                self.start_reading(step)
            elif "finish" in step:
                self.finish_reading(self.opened.pop(step["finish"]))
            elif "close" in step:
                hang_up(self.opened.pop(step["close"]))
            else:
                self.one(step)

    def repeat(self, first, last, steps):
        """The same steps several times; $n is the number of the turn."""
        for n in range(first, last + 1):
            self.do(json.loads(json.dumps(steps).replace("$n", str(n))))

    def start_reading(self, step):
        """Send a request and read the first byte of its answer; the rest is read by the step "finish"."""
        connection = servers.OneMessage(client.HOST, self.port, timeout=servers.LIMIT)
        connection.request(*step["send"].split(" ", 1), headers={"Host": client.HOST})
        response = connection.getresponse()
        self.opened[step["start"]] = step, connection, response, response.read(1)

    def finish_reading(self, started):
        step, connection, response, first = started
        self.received(step, client.Answer(response.status, response.getheaders(), first + response.read()))
        connection.close()

    def one(self, step, connection=None):
        method, target = step["send"].split(" ", 1)
        if method == "WS":
            answer = client.websocket(self.port, target, step.get("messages", ()), step.get("leave", "close"), step.get("headers"), step.get("subprotocols"))
        else:
            answer = client.send(self.port, method, target, step.get("headers"), body_of(step), connection, step.get("leave", False))
        self.received(step, answer)
        return answer

    def keep_connection(self, steps):
        connection = servers.OneMessage(client.HOST, self.port, timeout=servers.LIMIT)
        connection.connect()
        first = connection.sock
        for step in steps:
            assert connection.sock is first, "the server closed the connection between two requests"
            self.one(step, connection)
        connection.close()

    def send_raw(self, step):
        answers = client.send_raw(self.port, "".join(step["raw"]).encode("latin-1"))
        answers = [a for a in answers if a.status >= 200]  # 100 is not an answer yet
        assert len(answers) == len(step["listed"]), f"{len(answers)} answers for {step}: {answers}"
        for line, answer in zip(step["listed"], answers):
            self.received(line, answer)

    def received(self, step, answer):
        self.sent += 1
        if step.get("leave"):
            answer.body = b""  # where the visitor stopped reading is not the app's doing
        answer.crash_page = step.get("crash_page", [])
        self.answers.append((step["send"], answer))
        self.expect(step, answer.status)

    def expect(self, step, status):
        method, target = step["send"].split(" ", 1)
        if step.get("route"):
            status = step.get("status", status)
            method = step.get("method", "WEBSOCKET" if method == "WS" else method)
            self.expected.append(Entry(method, step.get("path", decoded(target)), step["route"], None if status == "any" else status))
        self.expected += [Entry(*line) for line in step.get("also", [])]

    def send_marker(self):
        self.one(self.marker)
        return self.expected.pop()


def body_of(step):
    if "chunks" in step:
        return [chunk.encode() for chunk in step["chunks"]]
    if "repeat_body" in step:
        text, times = step["repeat_body"]
        return text.encode() * times
    return step["body"].encode() if "body" in step else None


def plain_request(step):
    """The bytes of a request; Content-Length may announce more than what is sent (`announce`)."""
    body = step.get("body", "").encode()
    headers = {"Host": client.HOST, "Content-Length": step.get("announce", len(body)), **step.get("headers", {})}
    head = step["send"] + " HTTP/1.1\r\n" + "".join(f"{k}: {v}\r\n" for k, v in headers.items()) + "\r\n"
    return head.encode() + body


def hang_up(sock):
    """Close at once, as when the network is lost."""
    servers.close_at_once(sock)
    sock.close()
