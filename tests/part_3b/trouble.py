"""What the tests of the second pass share: a trouble in the middle of requests, and the count that a stop must say."""
import re

import rush
from client import get
from compare import different, id_problems, list_problems, order_problems
from server import wait_for


def exactly_problems(server, sent):
    """All of them are listed, once, none is lost, and `failed` is null again: the trouble left nothing behind."""
    listed = server.dashboard.wait_for(len(sent))
    wait_for(lambda: not server.dashboard.state()["failed"])
    state = server.dashboard.state()
    return list_problems(sent, listed) + different("lost", 0, state["lost"]) + different("failed, once the problem is gone", None, state["failed"])


def in_order_problems(server, sent):
    """For requests that were sent one after the other."""
    return exactly_problems(server, sent) + order_problems(sent, server.dashboard.requests())


def said_at_the_stop(server):
    """How many requests the terminal says are missing. A line without a number, or with an exception, only tells the reason."""
    # split at the name and not at the ends of lines: workers that write together can put two messages on one line
    lines = [line for text in server.output().split("[openhood]")[1:] if "http://" not in (line := text.splitlines()[0])]
    return sum(int(number.replace(",", "")) for line in lines if "Error" not in line for number in re.findall(r"\b\d[\d,]*", line)[:1]), lines


def stop(server, **options):
    """What the terminal said."""
    server.stop(**options)
    return said_at_the_stop(server)


def next_start_problems(server, sent, last, stopped):
    """The trouble is over. What the next start does not list was counted at the stop, exactly.
    `last` is a path of the app that was not sent yet: once it is listed, what the start had to write is written."""
    said, lines = stopped
    server.start()
    get(server.port, last)
    wait_for(lambda: any(request["path"] == last for request in server.dashboard.state()["runs"]))
    listed = [request for request in server.dashboard.requests() if request["path"] != last]
    missing = len(sent) - len(listed)
    return ([] if said == missing else [f"expected the terminal to say that {missing} requests are missing, got {lines}"]) \
        + list_problems({request["path"] for request in listed}, listed) + id_problems(listed) \
        + different("requests that nobody sent", set(), {request["path"] for request in listed} - set(sent))


def whole(server, sample=40):
    return rush.whole_problems(server.dashboard, server.dashboard.requests(), sample)
