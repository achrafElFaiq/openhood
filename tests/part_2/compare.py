"""Compare what was sent with what OpenHood lists. Nothing here knows about OpenHood's code."""
from collections import Counter
from typing import NamedTuple

from server import wait_until

FIELDS = ("method", "path", "route", "status")
WAIT_FOR_LIST = 20  # seconds given to OpenHood to list what it received


class Entry(NamedTuple):
    """One line of the list. In an expected line, status None means: the visitor received none."""

    method: str
    path: str
    route: str
    status: int | None


def entries(runs):
    return [Entry(*(run.get(field) for field in FIELDS)) for run in runs]


def differences(expected, listed):
    """Every difference between the two lists, as sentences. Empty when they agree. The order does not matter."""
    missing, extra = unmatched(expected, listed)
    problems = []
    for line in missing:
        close = closest(line, extra)
        if close:
            extra.remove(close)
            wrong = [f for f in FIELDS if getattr(line, f) != getattr(close, f) and getattr(line, f) is not None]
            problems.append(f"WRONG {' and '.join(wrong).upper()}: expected {show(line)} | listed {show(close)}")
        else:
            problems.append(f"MISSING: expected {show(line)} | not listed")
    wanted = {line[:3] for line in expected}
    for line in extra:
        kind = "LISTED TWICE" if line[:3] in wanted else "INVENTED"
        problems.append(f"{kind}: not expected | listed {show(line)}")
    return problems


def unmatched(expected, listed):
    """The expected lines that are not listed, and the listed lines that are not expected."""
    left = Counter(listed)
    missing = []
    for line in sorted(expected, key=lambda e: e.status is None):  # exact ones first
        found = line if left[line] else None
        if line.status is None:
            found = next((other for other in left if left[other] and other[:3] == line[:3]), None)
        if found:
            left[found] -= 1
        else:
            missing.append(line)
    return missing, list(left.elements())


def closest(line, others):
    """The listed line that is most probably the same request: same path, or all the rest equal."""
    same_path = [o for o in others if o.path == line.path]
    same_rest = [o for o in others if (o.method, o.route) == (line.method, line.route) and line.status in (o.status, None)]
    same_path.sort(key=lambda o: o.method != line.method)
    return (same_path or same_rest or [None])[0]


def show(line):
    return f"{line.method} {line.path} route={line.route} status={'(any)' if line.status is None else line.status}"


def all_arrived(server, expected, page):
    """Is every expected request in the list, even badly described?"""
    return not any(p.startswith("MISSING") for p in differences(expected, entries(server.read_list(page))))


def check_list(server, expected, send_marker, page=0):
    """Wait for the expected requests, send a last one (the marker), wait for it, compare the whole list."""
    wait_until(lambda: all_arrived(server, expected, page), WAIT_FOR_LIST)
    before = len(server.read_list(page))
    expected = [*expected, send_marker()]
    wait_until(lambda: len(server.read_list(page)) > before, WAIT_FOR_LIST)
    problems = differences(expected, entries(server.read_list(page)))
    lost = server.read_page(page=page)["lost"]
    return problems + ([f"LOST: OpenHood says it lost {lost} requests of a slow client"] if lost else [])
