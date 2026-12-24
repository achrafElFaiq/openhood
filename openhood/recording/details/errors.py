"""The errors of a run: where each one was raised, which functions it crossed, and which one handled it."""

from __future__ import annotations

import asyncio

from ..run import Call, Run
from .group_lines import statement
from .hide_secrets import hide

STOPPED = "Stopped"
END_OF_ITEMS = StopIteration, StopAsyncIteration
MAX_ERRORS, MAX_HANDLED = 1000, 50                               # of a run, of a call


def note_error(call: Call, files, error: BaseException, line: int) -> dict:
    """The entry of this error in the run. It is told once: by the first function of the project it comes out of, or the one that handles it."""
    run = call.run
    known = run.errors[run.error_places[id(error)]] if id(error) in run.error_places else None
    if known and (known["raised"] == call.number or came_from_another_function(files, error, call.frame.f_code)):
        return known
    line = _line_it_came_out_of(call.frame.f_code, error, line)
    status = getattr(error, "status_code", None)
    return _add(run, error, code=status if type(status) is int else None, statement=statement(call.frame.f_code, line),
                line=line, raised=call.number, escaped=False)


def note_error_that_left_the_app(run: Run, error: BaseException) -> None:
    if id(error) in run.error_places:
        run.errors[run.error_places[id(error)]]["escaped"] = True
    elif len(run.errors) < MAX_ERRORS:
        _add(run, error, code=None, statement="", line=0, raised=None, escaped=True)


def note_handled(call: Call, files, error: BaseException, line: int) -> None:
    """The function handles this error. Python says so for `finally` and `with` too: `raised_again` takes it back."""
    if isinstance(error, (GeneratorExit, asyncio.CancelledError)) or len(call.handled_errors) >= MAX_HANDLED:
        return
    if not isinstance(error, END_OF_ITEMS) or came_from_another_function(files, error, call.frame.f_code):
        call.handled_errors[id(error)] = error, line


def raised_again(call: Call, error: BaseException) -> None:
    call.handled_errors.pop(id(error), None)


def errors_handled_by(call: Call, files) -> list[dict]:
    """Known once the function is over: those it did not raise again."""
    handled = []
    for error, line in call.handled_errors.values():
        noted = note_error(call, files, error, line)
        noted["caught"] = call.number
        handled.append({"error": noted["message"], "line": line})
    return handled


def came_from_another_function(files, error: BaseException, code) -> bool:
    """It crossed another function of the project before it came to this one. The end of an iterator is not one of them."""
    trace = error.__traceback__
    while trace:
        crossed = trace.tb_frame.f_code
        if crossed is not code and files.has_function(crossed) and not is_end_of_items(error, crossed):
            return True
        trace = trace.tb_next
    return False


def is_end_of_items(error: BaseException, code) -> bool:
    """An iterator says that it has nothing more to give."""
    return isinstance(error, END_OF_ITEMS) and code.co_name in ("__next__", "__anext__")


def error_text(error: BaseException) -> str:
    if isinstance(error, asyncio.CancelledError):
        return STOPPED
    try:
        text = str(error)
    except Exception:
        text = ""
    if not text and hasattr(error, "status_code"):
        text = f"{error.status_code}: {getattr(error, 'detail', '')}"
    return f"{type(error).__name__}: {text[:1000]}" if text else type(error).__name__


def _line_it_came_out_of(code, error: BaseException, line: int) -> int:
    trace = error.__traceback__
    while trace:
        if trace.tb_frame.f_code is code:
            line = trace.tb_lineno
        trace = trace.tb_next
    return line


def _add(run: Run, error: BaseException, **where) -> dict:
    kind = type(error)
    name = kind.__qualname__ if kind.__module__ == "builtins" else f"{kind.__module__}.{kind.__qualname__}"
    if where["raised"] is not None:
        run.error_places[id(error)] = len(run.errors)
    run.errors.append({"exception": name, "message": hide(error_text(error))[:2000], "caught": None, "crossed": [], **where})
    return run.errors[-1]
