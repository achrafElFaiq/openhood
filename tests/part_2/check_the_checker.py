"""Proof that the comparison turns red: a correct list is damaged in every way, and each damage must be seen."""
from types import SimpleNamespace

from compare import Entry, differences
from server import log_differences

SENT = [
    Entry("GET", "/books/1", "/books/{id}", 200),
    Entry("GET", "/books/2", "/books/{id}", 404),
    Entry("POST", "/books", "/books", 422),
    Entry("WEBSOCKET", "/live/3", "/live/{room}", 101),
    Entry("GET", "/books/1", "/books/{id}", 200),  # the same request twice on purpose
    Entry("GET", "/left/4", "/left/{n}", None),  # the visitor left before the status
]
LISTED = [line if line.status else line._replace(status=200) for line in SENT]
WRONG = {"method": "PATCH", "path": "/other", "route": "/other/{id}", "status": 599}


def names():
    return ["check_the_checker"]


def damaged_lists():
    """(the word that must be in the message, the damaged list)"""
    for i, line in enumerate(LISTED):
        without = LISTED[:i] + LISTED[i + 1:]
        yield "MISSING", without
        yield "LISTED TWICE", [*LISTED, line]
        for field, value in WRONG.items():
            if SENT[i].status is None and field == "status":
                continue  # any status is right there
            yield f"WRONG {field.upper()}", [*without, line._replace(**{field: value})]
    yield "INVENTED", [*LISTED, Entry("GET", "/never/sent", "/never/{what}", 200)]
    yield "MISSING", []


LOG = """INFO:     127.0.0.1:50000 - "GET /crash/1 HTTP/1.1" 500 Internal Server Error
ERROR:    Exception in ASGI application
Traceback (most recent call last):
  File "/library/layer.py", line 3, in __call__
    await self.app()
  File "/project/app.py", line 9, in crash
    raise RuntimeError("crash")
RuntimeError: crash
"""


def damaged_logs():
    """(must it be seen?, the damaged log)"""
    yield False, LOG.replace("50000", "50001")  # another port
    yield False, LOG.replace("  File \"/library", "  File \"/openhood/x.py\", line 1, in y\n  File \"/library")  # one more layer
    yield False, "[openhood] http://127.0.0.1:1234\n" + LOG
    for line in LOG.splitlines(keepends=True):
        if "library" not in line and not line.startswith("    "):
            yield True, LOG.replace(line, "")
    yield True, LOG + "ERROR:    Exception in ASGI application\n"
    yield True, LOG.replace("RuntimeError: crash", "ValueError: crash")


def log_problems():
    def server(text, stuck=""):
        return SimpleNamespace(final_log=text, cwd="/project", stuck=stuck)

    hangs = [] if log_differences(server(LOG), server(LOG, "in x")) else ["a server that does not stop with OpenHood was not seen"]
    return hangs + [
        f"a damaged log was not judged right (must be seen: {seen}):\n{log}"
        for seen, log in damaged_logs()
        if bool(log_differences(server(LOG), server(log))) != seen
    ]


def run(name, kind="uvicorn"):
    problems = [f"a correct list was refused: {p}" for p in differences(SENT, LISTED) + differences(SENT, LISTED[::-1])]
    checks = 2
    for word, damaged in damaged_lists():
        checks += 1
        found = differences(SENT, damaged)
        if not any(p.startswith(word) for p in found):
            problems.append(f"not seen: {word} in {damaged}; said {found}")
    return checks + len(list(damaged_logs())), problems + log_problems(), None
