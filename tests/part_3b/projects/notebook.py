"""The app's own notes: what each function received and gave. It lives outside the projects, so OpenHood does not record it."""
import json
import os
import sys


def noted(result, **inputs):
    """Write down the call of the function that calls this, and give the result back (or the exception to raise)."""
    frame = sys._getframe(1)
    parent = frame.f_back
    while parent and parent.f_code.co_filename != frame.f_code.co_filename:
        parent = parent.f_back
    failed = isinstance(result, BaseException)
    _write({
        "line": frame.f_code.co_firstlineno,
        "qualname": frame.f_code.co_qualname,
        "parent": parent.f_code.co_qualname if parent else None,
        "input": {name: repr(value) for name, value in inputs.items()},
        "output": None if failed or " object at 0x" in repr(result) else repr(result),
        "error": type(result).__name__ if failed else None,
        "message": str(result) if failed else None,
    })
    return result


def _write(note):
    if path := os.environ.get("NOTEBOOK"):
        with open(path, "a") as notebook:
            notebook.write(json.dumps(note) + "\n")
