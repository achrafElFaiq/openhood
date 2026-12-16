"""What the project's own functions do during one run: who called whom, with what, what came back, which lines ran.

Uses sys.monitoring (Python 3.12). Events are on only while a run is recorded, and code outside the project is switched off
at its first event. A run is followed through tasks and threads by a context variable, so other requests are never recorded.
"""

from __future__ import annotations

import asyncio
import inspect
import itertools
import sys
import threading
import time
from contextvars import ContextVar

from . import network
from .show import show, show_args

MAX_STEPS = 5000
_mon = sys.monitoring
_E = _mon.events
_EVENTS = _E.PY_START | _E.PY_RESUME | _E.PY_RETURN | _E.PY_YIELD | _E.PY_UNWIND | _E.PY_THROW | _E.LINE
_GEN = inspect.CO_GENERATOR | inspect.CO_ASYNC_GENERATOR
_FRAMEWORK = {"fastapi", "starlette", "uvicorn", "anyio", "swapi"}      # what carries every request is not a library the code chose to go through
_run: ContextVar["Run | None"] = ContextVar("swapi_run", default=None)
_step: ContextVar[int | None] = ContextVar("swapi_step", default=None)      # the function running now, in this task or thread


_last = threading.local()                                        # the project line this thread is on: (run, since, step, line)
QUICK = 60e-6                                                    # seconds: nothing is sent and answered faster


class Run:
    """One recorded request. `events` only grows: the page asks for what it has not seen yet."""

    def __init__(self, route: str):
        self.route, self.events, self.t0 = route, [], time.perf_counter()
        self.frames: dict = {}                                   # running frame -> its step
        self.ids = itertools.count()
        self.done, self.dropped = False, 0
        self.out: set = set()                                    # (step, line, host, port) already told
        self.python: set = set()                                 # connections used by Python code: the others belong to libraries in C
        self.sent = network.connections()

    def ms(self) -> float:
        return round((time.perf_counter() - self.t0) * 1000, 2)

    def add(self, kind: str, **data) -> None:
        self.events.append({"t": kind, "at": self.ms(), **data})


class Recorder:
    """Records the functions written in `files` (absolute path -> path shown)."""

    def __init__(self, files: dict[str, str]):
        self.files, self.active, self.lock, self.tool = files, 0, threading.Lock(), None

    def _open(self) -> None:
        if self.tool is None:
            self.tool = next((i for i in (4, 3, 2, 1, 0) if _mon.get_tool(i) is None), None)
            if self.tool is None:
                raise RuntimeError("no free sys.monitoring slot (a debugger, a profiler and coverage already use them)")
            _mon.use_tool_id(self.tool, "swapi")
            for event, fn in ((_E.PY_START, self._start), (_E.PY_RESUME, self._resume), (_E.PY_THROW, self._throw), (_E.PY_RETURN, self._return),
                              (_E.PY_YIELD, self._yield), (_E.PY_UNWIND, self._unwind), (_E.LINE, self._line)):
                _mon.register_callback(self.tool, event, fn)

    def begin(self, run: Run) -> None:
        """Record what the current task does from here on, and everything it starts."""
        network.install(self._sends)
        with self.lock:
            self._open()
            self.active += 1
            _mon.set_events(self.tool, _EVENTS)
        _run.set(run)
        _step.set(None)

    def end(self, run: Run) -> None:
        run.done = True
        run.frames.clear()
        with self.lock:
            self.active -= 1
            if not self.active:
                _mon.set_events(self.tool, 0)

    # -------------------------------------------------------------- events; sys._getframe(1) is the project's frame
    def _mine(self, code) -> bool:
        return code.co_filename in self.files and code.co_name[0] != "<" and bool(code.co_flags & inspect.CO_OPTIMIZED)      # not a module, a class body, a lambda

    def _start(self, code, offset):
        if not self._mine(code):
            return _mon.DISABLE
        run = _run.get()
        if run is None or run.done:
            return None
        n = next(run.ids)
        if n >= MAX_STEPS:
            run.dropped += 1
            return None
        frame, parent = sys._getframe(1), _step.get()
        run.frames[frame] = [n, parent, run.ms(), {}, 0]          # id, caller, start, lines, items given
        _step.set(n)
        self._check(run)
        names, values = code.co_varnames[:code.co_argcount + code.co_kwonlyargcount + bool(code.co_flags & 4) + bool(code.co_flags & 8)], frame.f_locals
        args = show_args((k, values[k]) for i, k in enumerate(names) if k in values and not (i == 0 and k in ("self", "cls")))
        run.add("start", id=n, parent=parent, via=self._via(frame.f_back), file=self.files[code.co_filename], line=code.co_firstlineno, name=code.co_name, args=args)
        return None

    def _via(self, frame) -> dict | None:
        """The library between this call and the project function that led to it, None for a direct call.
        In a new task the stack stops at the event loop: the library that made the task is then the last one seen."""
        lib = None
        for _ in range(200):
            if frame is None or frame.f_code.co_filename in self.files:
                return lib and {"package": lib[0], "name": lib[1]}
            pkg = str(frame.f_globals.get("__name__") or "").split(".")[0]
            if pkg == "asyncio":                                  # the name of an inner function of the library would say little
                return lib and {"package": lib[0], "name": lib[0]}
            if pkg and pkg not in sys.stdlib_module_names and pkg not in _FRAMEWORK:
                lib = pkg, f"{frame.f_code.co_qualname.replace('.<locals>', '')}()"
            frame = frame.f_back
        return None

    # -------------------------------------------------------------- what goes over the network
    def _place(self, run, step: int, line: int, host: str, port) -> None:
        if (step, line, host, port) not in run.out:
            run.out.add((step, line, host, port))
            run.add("net", id=step, line=line, host=host, port=port)

    def _sends(self, host: str, port, ends) -> None:
        """Called at the moment Python code sends: the project line being run is the one to mark."""
        run, n = _run.get(), _step.get()
        if run is None or run.done:
            return
        run.python.add(ends)
        if n is not None and (frame := next((f for f, s in list(run.frames.items()) if s[0] == n), None)):
            self._place(run, n, frame.f_lineno, host, port)

    def _check(self, run) -> None:
        """A library in C says nothing: when the line before took some time without giving way, see which connection sent bytes."""
        now, last = time.perf_counter(), getattr(_last, "at", None)
        _last.at = None
        if last is None or last[0] is not run or now - last[1] < QUICK:
            return
        new = network.connections()
        for k, n in new.items():
            if n > run.sent.get(k, 0) and k not in run.python and (p := network.place(k[1])):
                self._place(run, last[2], last[3], *p)
        run.sent = new
        _last.at = None

    def _known(self, code):
        """(run, frame, step) of the project function this event belongs to."""
        run = _run.get()
        if run is None or run.done:
            return None
        frame = sys._getframe(2)
        step = run.frames.get(frame)
        return (run, frame, step) if step else None

    def _resume(self, code, offset):
        if not self._mine(code):
            return _mon.DISABLE
        if k := self._known(code):
            _step.set(k[2][0])
        return None

    def _throw(self, code, offset, exc):                          # cannot be switched off per function
        if self._mine(code) and (k := self._known(code)):
            _step.set(k[2][0])

    def _yield(self, code, offset, value):
        if not self._mine(code):
            return _mon.DISABLE
        _last.at = None                                           # others run while it waits
        # a generator hands an item to its reader; a coroutine, or an async generator that awaits, only waits
        if code.co_flags & inspect.CO_GENERATOR or type(value).__name__ == "async_generator_wrapped_value":
            if k := self._known(code):
                _step.set(k[2][1])
                k[2][4] += 1
                if k[2][4] == 1:                                  # from now on it waits for its reader: what follows is not parallel to it
                    k[0].add("yield", id=k[2][0])
        return None

    def _line(self, code, line):
        if not self._mine(code):
            return _mon.DISABLE
        if k := self._known(code):
            k[2][3].setdefault(line)
            self._check(k[0])
            _last.at = k[0], time.perf_counter(), k[2][0], line
        return None

    def _finish(self, known, **data) -> None:
        if known:
            run, frame, step = known
            self._check(run)
            del run.frames[frame]
            _step.set(step[1])
            up = next((f for f, s in list(run.frames.items()) if s[0] == step[1]), None)
            _last.at = (run, time.perf_counter(), step[1], up.f_lineno) if up and frame.f_back is up else None      # back on the caller's line
            run.add("end", id=step[0], ms=round(run.ms() - step[2], 2), lines=list(step[3]), items=step[4], **data)

    def _return(self, code, offset, value):
        if not self._mine(code):
            return _mon.DISABLE
        self._finish(self._known(code), **({} if code.co_flags & _GEN else {"value": show(value)}))
        return None

    def _unwind(self, code, offset, exc):
        if self._mine(code):
            if isinstance(exc, GeneratorExit):                    # the reader stopped reading
                return self._finish(self._known(code))
            self._finish(self._known(code), error=error_text(exc))
        return None


def error_text(exc: BaseException) -> str:
    if isinstance(exc, asyncio.CancelledError):
        return "Stopped"
    try:
        text = str(exc)
    except Exception:
        text = ""
    if not text and hasattr(exc, "status_code"):
        text = f"{exc.status_code}: {getattr(exc, 'detail', '')}"
    return f"{type(exc).__name__}: {text[:1000]}" if text else type(exc).__name__
