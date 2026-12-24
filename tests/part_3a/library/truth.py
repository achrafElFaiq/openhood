"""What really happened, told by the apps themselves. It knows nothing about OpenHood and never looks at the stack.

Every function of a test app begins with:  me = ran("its_qualname", caller)
`caller` is a text given by the author of the app: the name of the request (called by nobody),
or the `me` of the function that calls it. `me` is "request#number", with a "?" at the end when the spec accepts
that this call is absent; then the calls it makes may be absent too.
"""
import itertools
import json
import os
import threading
import weakref
from collections import defaultdict
from pathlib import Path

_file = os.open(os.environ["TRUTH_FILE"], os.O_WRONLY | os.O_APPEND | os.O_CREAT)
_numbers = defaultdict(itertools.count)
_lock = threading.RLock()


def ran(name, caller, fails=False, may_miss=False, file="app.py"):
    """This function starts. fails: an exception will come out of it (None: the spec does not say).
    may_miss: the spec accepts that it is absent."""
    may_miss = may_miss or caller.endswith("?")
    request, _, parent = caller.rstrip("?").partition("#")
    with _lock:
        number = next(_numbers[request])
        _write({"request": request, "n": number, "name": name, "parent": int(parent) if parent else None,
                "fails": fails, "may_miss": may_miss, "file": file})
    return f"{request}#{number}" + ("?" if may_miss else "")


def caller_of_a_job(worker, job):
    """Who calls the functions that do a job: the worker when both are of the same request.
    For another request, the job is caused by the one who gave it, and the spec accepts that it is absent."""
    same = worker.partition("#")[0] == job.partition("#")[0]
    return worker if same else job.rstrip("?") + "?"


def did(caller, what):
    """Something else happened. Only used to compare the order of things without and with OpenHood."""
    with _lock:
        _write({"request": caller.partition("#")[0], "did": what})


def tell_when_freed(value, caller, what):
    """Python calls it when the object is destroyed."""
    weakref.finalize(value, _freed, caller.partition("#")[0], what).atexit = False


def _freed(request, what):
    with _lock:
        _write({"request": request, "freed": what})


def _write(line):
    os.write(_file, (json.dumps(line) + "\n").encode())


def options(app_file):
    """How every test app calls openhood: its own folder is the project, the port is a free one."""
    return {"root": Path(app_file).parent, "port": int(os.environ["DASHBOARD_PORT"])}
