"""What the project's own functions do during one run: who called whom, with what, what came back, which lines ran.

Uses sys.monitoring (Python 3.12). Events are on only while a run is recorded, and code outside the project is switched off
at its first event. A run is followed through tasks and threads by a context variable, so other requests are never recorded.
"""

from __future__ import annotations

import asyncio
import functools
import inspect
import itertools
import linecache
import re
import sys
import threading
import time
from contextvars import ContextVar

from . import network
from .shape import shape
from .show import hide, secret, show, show_args

MAX_STEPS, MAX_TEXT = 5000, 8_000_000                            # functions of one run, characters of all its values
_mon = sys.monitoring
_E = _mon.events
_EVENTS = _E.PY_START | _E.PY_RESUME | _E.PY_RETURN | _E.PY_YIELD | _E.PY_UNWIND | _E.PY_THROW | _E.LINE | _E.EXCEPTION_HANDLED
_GEN = inspect.CO_GENERATOR | inspect.CO_ASYNC_GENERATOR
_FRAMEWORK = {"fastapi", "starlette", "uvicorn", "anyio", "swapi"}      # what carries every request is not a library the code chose to go through
_run: ContextVar["Run | None"] = ContextVar("swapi_run", default=None)
_step: ContextVar[int | None] = ContextVar("swapi_step", default=None)      # the function running now, in this task or thread


_last = threading.local()                                        # the project line this thread is on: (run, since, step, line, which time it runs)
QUICK = 60e-6                                                    # seconds: nothing is sent and answered faster


def _guard(fn):
    """A callback runs inside the project's function: whatever goes wrong here must stay here."""
    @functools.wraps(fn)
    def call(code, *args):
        try:
            return fn(sys._getframe(1), code, *args)
        except Exception:
            return None
    return call


class Run:
    """One recorded request. `events` only grows: the page asks for what it has not seen yet."""

    def __init__(self, route: str = "", source: str = "http"):
        self.route, self.source, self.events, self.t0, self.started = route, source, [], time.perf_counter(), time.time_ns() // 1000
        self.at: dict[int, object] = {}                          # step -> its running frame
        self.shapes: dict[tuple[int, str], list] = {}            # (step, "input" or "output") -> what the values are made of
        self.names: dict[int, str] = {}                          # step -> qualified name
        self.errors: list[dict] = []                             # each exception once, however many functions it crossed
        self.error_of: dict[int, int] = {}                       # id of an exception -> its place in `errors`
        self.text, self.traced, self.tokens = 0, False, None
        self.served: tuple[str, str] | None = None               # (method, path template) of the route that answered
        self.about: dict = {}                                    # what the code says about this route
        self.request = {"path": "", "query": "", "type": "", "body": b"", "size": 0, "names": set()}
        self.answer = {"status": None, "type": "", "headers": [], "body": b"", "size": 0}
        self.took, self.stopped = 0.0, False
        self.frames: dict = {}                                   # running frame -> its step
        self.ids = itertools.count()
        self.done, self.dropped = False, 0
        self.out: set = set()                                    # (step, line, which time it ran, host, port) already told
        self.sent: dict | None = None                            # bytes sent on each connection when last looked at

    def ms(self) -> float:
        return round((time.perf_counter() - self.t0) * 1000, 2)

    def add(self, kind: str, **data) -> None:
        self.events.append({"t": kind, "at": self.ms(), **data})


class Recorder:
    """Records the functions written in `files` (absolute path -> path shown)."""

    def __init__(self, files: dict[str, str]):
        self.files, self.active, self.lock, self.tool = files, 0, threading.Lock(), None
        self.python: set = set()                                 # connections used by Python code: the others belong to libraries in C

    def _open(self) -> None:
        if self.tool is None:
            self.tool = next((i for i in (4, 3, 2, 1, 0) if _mon.get_tool(i) is None), None)
            if self.tool is None:
                raise RuntimeError("no free sys.monitoring slot (a debugger, a profiler and coverage already use them)")
            _mon.use_tool_id(self.tool, "swapi")
            for event, fn in ((_E.PY_START, self._start), (_E.PY_RESUME, self._resume), (_E.PY_THROW, self._throw), (_E.PY_RETURN, self._return),
                              (_E.PY_YIELD, self._yield), (_E.PY_UNWIND, self._unwind), (_E.LINE, self._line), (_E.EXCEPTION_HANDLED, self._handled)):
                _mon.register_callback(self.tool, event, _guard(fn))

    def begin(self, run: Run) -> None:
        """Record what the current task does from here on, and everything it starts."""
        network.install(self._sends)
        with self.lock:
            self._open()
            self.active += 1
            _mon.set_events(self.tool, _EVENTS)
        run.sent, run.traced = network.connections(), True
        run.tokens = _run.set(run), _step.set(None)

    def end(self, run: Run) -> None:
        run.done = True
        run.frames.clear()
        run.at.clear()
        if run.tokens:                                             # a run started inside another one gives it back its place
            _run.reset(run.tokens[0])
            _step.reset(run.tokens[1])
        with self.lock:
            self.active -= 1
            if not self.active:
                _mon.set_events(self.tool, 0)

    def escaped(self, run: Run, exc: BaseException) -> None:
        """This exception left the app."""
        if id(exc) in run.error_of:
            run.errors[run.error_of[id(exc)]]["escaped"] = True
        elif len(run.errors) < 1000:
            t = type(exc)
            run.errors.append({"exception": ("" if t.__module__ == "builtins" else t.__module__ + ".") + t.__qualname__, "message": hide(error_text(exc))[:2000], "code": None,
                               "statement": "", "line": 0, "raised": None, "caught": None, "escaped": True, "crossed": []})

    # -------------------------------------------------------------- events; `frame` is the project's
    def _mine(self, code) -> bool:
        return code.co_filename in self.files and code.co_name[0] != "<" and bool(code.co_flags & inspect.CO_OPTIMIZED)      # not a module, a class body, a lambda

    def _start(self, frame, code, offset):
        if not self._mine(code):
            return _mon.DISABLE
        run = _run.get()
        if run is None or run.done:
            return None
        n = next(run.ids)
        if n >= MAX_STEPS:
            run.dropped += 1
            return None
        parent = _step.get()
        run.frames[frame] = [n, parent, run.ms(), {}, 0, {}]      # id, caller, start, lines, items given, exceptions handled
        run.at[n], run.names[n] = frame, code.co_qualname
        _step.set(n)
        self._check(run)
        names, values = code.co_varnames[:code.co_argcount + code.co_kwonlyargcount + bool(code.co_flags & 4) + bool(code.co_flags & 8)], frame.f_locals
        given = [(k, values[k]) for i, k in enumerate(names) if k in values and not (i == 0 and k in ("self", "cls"))]
        args = show_args(given) if run.text < MAX_TEXT else []
        run.text += sum(len(a["value"]) for a in args)
        if run.text < MAX_TEXT:
            run.shapes[n, "input"] = [shape(None if secret(k) and v is None else "" if secret(k) else v, k) for k, v in given]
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
    def _place(self, run, step: int, line: int, time_: int, host: str, port) -> None:
        """Once each time the line runs: one request is sent in several pieces."""
        if (step, line, time_, host, port) not in run.out and len(run.out) < MAX_STEPS:
            run.out.add((step, line, time_, host, port))
            run.add("net", id=step, line=line, host=host, port=port)

    def _sends(self, host: str, port, ends) -> None:
        """Called at the moment Python code sends: the project line being run is the one to mark."""
        if ends:
            if len(self.python) > 10_000:
                self.python.clear()
            self.python.add(ends)
        run, n = _run.get(), _step.get()
        if run is None or run.done:
            return
        if n is not None and (frame := run.at.get(n)):
            self._place(run, n, frame.f_lineno, run.frames[frame][3].get(frame.f_lineno, 0), host, port)

    def _check(self, run) -> None:
        """A library in C says nothing: when the line before took some time without giving way, see which connection sent bytes."""
        now, last = time.perf_counter(), getattr(_last, "at", None)
        _last.at = None
        if last is None or last[0] is not run or now - last[1] < QUICK:
            return
        if self.active > 1:                                        # the bytes may be another run's: nobody can tell
            run.sent = None
            return
        new = network.connections()
        for k, n in new.items() if run.sent is not None else ():
            if n > run.sent.get(k, 0) and k not in self.python and (p := network.place(k[1])):
                self._place(run, last[2], last[3], last[4], *p)
        run.sent = new

    def _known(self, frame):
        """(run, frame, step) of the project function this event belongs to."""
        run = _run.get()
        if run is None or run.done:
            return None
        step = run.frames.get(frame)
        return (run, frame, step) if step else None

    def _resume(self, frame, code, offset):
        if not self._mine(code):
            return _mon.DISABLE
        if k := self._known(frame):
            _step.set(k[2][0])
        return None

    def _throw(self, frame, code, offset, exc):                          # cannot be switched off per function
        if self._mine(code) and (k := self._known(frame)):
            _step.set(k[2][0])

    def _yield(self, frame, code, offset, value):
        if not self._mine(code):
            return _mon.DISABLE
        _last.at = None                                           # others run while it waits
        # a generator hands an item to its reader; a coroutine, or an async generator that awaits, only waits
        if code.co_flags & inspect.CO_GENERATOR or type(value).__name__ == "async_generator_wrapped_value":
            if k := self._known(frame):
                _step.set(k[2][1])
                k[2][4] += 1
                if k[2][4] == 1:                                  # from now on it waits for its reader: what follows is not parallel to it
                    k[0].add("yield", id=k[2][0])
        return None

    def _line(self, frame, code, line):
        if not self._mine(code):
            return _mon.DISABLE
        if k := self._known(frame):
            k[2][3][line] = k[2][3].get(line, 0) + 1
            self._check(k[0])
            _last.at = k[0], time.perf_counter(), k[2][0], line, k[2][3][line]
        return None

    def _finish(self, known, **data) -> None:
        if known:
            run, frame, step = known
            self._check(run)
            run.frames.pop(frame, None)                            # the run may have ended while a thread still works
            run.at.pop(step[0], None)
            for exc, line in step[5].values():                     # handled here, and not raised again
                self._error(run, frame.f_code, exc, line, step[0])["caught"] = step[0]
            _step.set(step[1])
            up = run.at.get(step[1])
            _last.at = (run, time.perf_counter(), step[1], up.f_lineno, run.frames[up][3].get(up.f_lineno, 0)) if up and frame.f_back is up else None      # back on the caller's line
            run.add("end", id=step[0], ms=round(run.ms() - step[2], 2), lines=list(step[3]), items=step[4], **data)

    def _return(self, frame, code, offset, value):
        if not self._mine(code):
            return _mon.DISABLE
        k = self._known(frame)
        if k and not code.co_flags & _GEN:
            run, n = k[0], k[2][0]
            if run.text < MAX_TEXT:
                text = show(value)
                run.text += len(text)
                run.shapes[n, "output"] = [shape(value, "return")]
            else:
                text = "…"
            self._finish(k, value=text)
        else:
            self._finish(k)
        return None

    def _handled(self, frame, code, offset, exc):
        """Also told for `finally` and `with`: what is raised again afterwards is taken back by _unwind."""
        if self._mine(code) and not isinstance(exc, (StopIteration, StopAsyncIteration, GeneratorExit, asyncio.CancelledError)) and (k := self._known(frame)) and len(k[2][5]) < 50:
            k[2][5][id(exc)] = exc, frame.f_lineno

    def _error(self, run, code, exc, line: int, step: int) -> dict:
        """The exception, told once: by the first project function it comes out of, or the one that handles it."""
        deeper, tb = False, exc.__traceback__
        while tb:                                                  # a function of the project further down: it was told there
            deeper, tb = deeper or (tb.tb_frame.f_code is not code and self._mine(tb.tb_frame.f_code)), tb.tb_next
        if deeper and id(exc) in run.error_of:
            return run.errors[run.error_of[id(exc)]]
        if id(exc) in run.error_of and run.errors[run.error_of[id(exc)]]["raised"] == step:
            return run.errors[run.error_of[id(exc)]]
        t = type(exc)
        mod = "" if t.__module__ == "builtins" else t.__module__ + "."
        status = getattr(exc, "status_code", None)
        tb = exc.__traceback__
        while tb:                                                  # the line of this function it came out of
            line, tb = tb.tb_lineno if tb.tb_frame.f_code is code else line, tb.tb_next
        run.error_of[id(exc)] = len(run.errors)
        run.errors.append({"exception": mod + t.__qualname__, "message": hide(error_text(exc))[:2000], "code": status if type(status) is int else None, "statement": _statement(code, line),
                           "line": line, "raised": step, "caught": None, "escaped": False, "crossed": []})
        return run.errors[-1]

    def _unwind(self, frame, code, offset, exc):
        if self._mine(code):
            k = self._known(frame)
            if not k or isinstance(exc, GeneratorExit):            # the reader stopped reading
                return self._finish(k)
            run, step = k[0], k[2]
            step[5].pop(id(exc), None)
            if not isinstance(exc, asyncio.CancelledError):
                e = self._error(run, code, exc, frame.f_lineno, step[0])
                e["crossed"].append(step[0])
            self._finish(k, error=hide(error_text(exc)))
        return None


@functools.lru_cache(2000)
def _statement(code, line: int) -> str:
    """The statement on a line, without layout: it tells two `raise` of a function apart and stays the same when the code moves."""
    spans = [(p[0], p[1]) for p in code.co_positions() if p[0] and p[1] and p[0] <= line <= p[1]]
    a, b = max(spans, key=lambda p: p[1] - p[0], default=(line, line))
    if b - a > 12:
        a = b = line
    return hide(re.sub(r"\s+", " ", "".join(linecache.getlines(code.co_filename)[a - 1:b])).strip()[:300])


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
