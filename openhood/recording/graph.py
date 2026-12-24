"""The execution graph: which functions of the project ran in a request, and who called them.

Who called a function that starts? The first of these that has an answer:
1. the closest function of the project above it on the stack;
2. what Python carries into a new task (a context variable): the function that made the task;
3. what was noted about its thread (handed_work.py): the function that gave it its work.
"""

from __future__ import annotations

import sys
import threading
from contextvars import ContextVar
from typing import NamedTuple

from .run import Call, Run

MAX_CALLS = 5000                                                 # of one run
_FRAMEWORK = {"starlette", "fastapi", "anyio"}


class Loan:
    """A worker of one request works for another one. What it does meanwhile is left out: it is not of its own request."""

    def __init__(self, calls: list[Call]):
        self.calls = calls                                       # the worker, and the functions that called it
        self.functions_started = 0
        self.functions_that_took = 0                             # those that only went to take a job


class Place(NamedTuple):
    """Where work belongs: a request, and the function of it that asked for the work (None: nobody, it is the request itself)."""
    run: Run
    number: int | None
    loan: Loan | None = None


_place: ContextVar[Place | None] = ContextVar("openhood_place", default=None)
open_calls: dict[object, Call] = {}                              # frame -> the call it runs, of every request
place_of_task: dict[object, Place] = {}                          # frame of a coroutine -> who made its task, when its context does not say it
place_of_thread: dict[int, Place | None] = {}                    # thread -> who gave it its work


# ------------------------------------------------------------------ the request
def enter(run: Run):
    """What this task does from here on belongs to `run`. Gives what `leave` needs."""
    around = _place.get()                                        # an app can call itself: a request inside a function of another one
    run.inside = around.run if around else None
    return _place.set(Place(run, None))


def leave(run: Run) -> None:
    """A run started inside another one gives it back its place."""
    for call in list(run.open_by_number.values()):
        open_calls.pop(call.frame, None)
    run.open_by_number.clear()
    for frame, place in list(place_of_task.items()):
        if place.run is run:
            place_of_task.pop(frame, None)
    if run.token:
        _place.reset(run.token)
        run.token = None                                         # it holds the context of the request, with the objects of the app


# ------------------------------------------------------------------ its functions
def function_starts(frame, code) -> Call | None:
    """A new call. None outside a request, or over the limit."""
    place = place_of_task.pop(frame, None) or place_above(frame.f_back)
    if place and place.loan:
        place.loan.functions_started += 1
    if place is None or place.loan or place.run.done:
        return None
    run, number = place.run, next(place.run.numbers)
    if number >= MAX_CALLS:
        run.dropped += 1
        return None
    call = Call(run, number, place.number, frame)
    caller = call_above(frame.f_back)
    if caller and caller.run is run:
        call.called_by = caller
    else:
        call.is_run_by_framework = _is_run_by_framework(frame.f_back)
    open_calls[frame] = run.open_by_number[number] = call
    run.names[number] = code.co_qualname
    _runs_now(call)
    return call


def function_pauses(call: Call) -> None:
    """A generator gave an item: its reader runs now."""
    _place.set(call.place_before)
    call.is_paused = True


def function_resumes(call: Call) -> None:
    if call.is_paused:
        call.is_paused = False
        _runs_now(call)
    if call.has_new_place:
        call.has_new_place = False
        _place.set(_place_of(call))


def function_ends(call: Call) -> None:
    open_calls.pop(call.frame, None)                             # the run may have ended while a thread still works
    call.run.open_by_number.pop(call.number, None)
    if not call.works_for:
        _place.set(call.place_before)


def _runs_now(call: Call) -> None:
    call.place_before = _place.get()
    _place.set(Place(call.run, call.number))


# ------------------------------------------------------------------ questions
def place_above(frame) -> Place | None:
    """Where the code of this frame belongs."""
    carried = place_carried()
    while frame is not None:
        if frame in place_of_task:
            return place_of_task[frame]
        if call := open_calls.get(frame):
            if carried and _is_inside(carried.run, call.run):
                break
            return _place_of(call)
        frame = frame.f_back
    return carried or place_of_thread.get(threading.get_ident())


def _place_of(call: Call) -> Place:
    return call.works_for or Place(call.run, call.number)


def call_above(frame) -> Call | None:
    """The closest function of the project, from this frame up."""
    while frame is not None:
        if call := open_calls.get(frame):
            return call
        frame = frame.f_back
    return None


def _is_run_by_framework(frame) -> bool:
    while frame is not None:
        if str(frame.f_globals.get("__name__")).split(".")[0] in _FRAMEWORK:
            return True
        frame = frame.f_back
    return False


def place_carried(context=None) -> Place | None:
    return context.get(_place) if context is not None else _place.get()


def _is_inside(run: Run, other: Run) -> bool:
    """`run` is a request that a function of `other` sent to its own app."""
    while run := run.inside:
        if run is other:
            return True
    return False


def call_of(frame) -> Call | None:
    """The call that this frame runs."""
    return open_calls.get(frame)


def running_call() -> Call | None:
    """The function of the project that runs now, even if a library works for it."""
    place = place_above(sys._getframe(1))
    return place.run.open_by_number.get(place.number) if place and not place.loan and not place.run.done else None


def line_of_caller(call: Call) -> int | None:
    caller = call.run.open_by_number.get(call.parent)
    return caller.line if caller else None


# ------------------------------------------------------------------ a worker of one request works for another one
def worker_that_waits(place: Place | None) -> list[Call]:
    """The worker for whom a task or a thread only goes to take a job: `create_task(jobs.get())`."""
    if place and place.loan:
        return place.loan.calls
    call = place.run.open_by_number.get(place.number) if place else None
    return worker_of(call) if call else []


def worker_of(call: Call) -> list[Call]:
    """This function and those that called it, in the same task or thread. Nothing for the request itself, that is not a worker."""
    calls = [call]
    while call := call.called_by:
        calls.append(call)
    return [] if calls[-1].is_run_by_framework else calls


def lend(calls: list[Call], run: Run) -> None:
    """These calls work for `run` until `take_back`."""
    _move(calls, Place(run, None, Loan(calls)))


def take_back(calls: list[Call]) -> None:
    _move(calls, None)


def _move(calls: list[Call], works_for: Place | None) -> None:
    for call in calls:
        call.works_for, call.has_new_place = works_for, True


def tell_context(call: Call) -> None:
    """The code that runs now is this call: what it starts next goes with its new place."""
    _place.set(_place_of(call))


def is_in_no_graph(place: Place | None) -> bool:
    """A worker started with the app, or by a request that is over."""
    return place is None or place.run.done or place.loan is not None and not place.loan.calls


def work_here_for(run: Run | None) -> None:
    """The same as `lend`, for a worker that is in no graph."""
    _place.set(Place(run, None, Loan([])) if run else None)
