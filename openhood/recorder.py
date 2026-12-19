"""What the project's own functions do during one run: who called whom, with what, what came back, which lines ran.

Uses sys.monitoring (Python 3.12). Events are on only while a run is recorded, and code outside the project is switched off
at its first event. A run is followed through tasks and threads by a context variable, so other requests are never recorded.
A library written in C sends without Python seeing it: the connection is known by the object the project's line calls
(it has `fileno()`, or it is a DB-API cursor), and the bytes that connection sent during that line are counted.
When a library makes that call for the project, the bytes are counted during the call itself.
"""

from __future__ import annotations

import ast
import asyncio
import concurrent.futures
import contextvars
import dis
import functools
import inspect
import itertools
import json
import linecache
import re
import sys
import threading
import time
import types
from contextvars import ContextVar

from . import network
from .shape import shape
from .show import hide, secret, show, show_args

MAX_STEPS, MAX_TEXT = 5000, 8_000_000                            # functions of one run, characters of all its values
WIRE = 256_000                                                   # bytes kept of what one line sent, and of what came back
PASSES = 20                                                      # times the values of a statement are kept, in a loop
_mon = sys.monitoring
_E = _mon.events
_EVENTS = _E.CALL | _E.PY_START | _E.PY_RESUME | _E.PY_RETURN | _E.PY_YIELD | _E.PY_UNWIND | _E.PY_THROW | _E.LINE | _E.EXCEPTION_HANDLED
_ENDS = StopIteration, StopAsyncIteration
_REQUEST = re.compile(rb"[A-Z]{3,10} [^\r\n]* HTTP/1\.[01]\r\n")
_GEN = inspect.CO_GENERATOR | inspect.CO_ASYNC_GENERATOR
_FRAMEWORK = {"fastapi", "starlette", "uvicorn", "anyio", "openhood"}      # what carries every request is not a library the code chose to go through
_run: ContextVar["Run | None"] = ContextVar("openhood_run", default=None)
_step: ContextVar[int | None] = ContextVar("openhood_step", default=None)      # the function running now, in this task or thread




def _carry() -> None:
    """A thread started during a run belongs to it: it gets the run's context, as asyncio.to_thread already does. Done once."""
    if getattr(threading.Thread.start, "_openhood", False):
        return
    start, submit = threading.Thread.start, concurrent.futures.ThreadPoolExecutor.submit

    def started(self):
        if _run.get() is not None:
            ctx, real = contextvars.copy_context(), self.run
            self.run = lambda: ctx.run(real)
        return start(self)

    def submitted(self, fn, /, *args, **kwargs):
        if _run.get() is not None:
            return submit(self, contextvars.copy_context().run, fn, *args, **kwargs)
        return submit(self, fn, *args, **kwargs)
    started._openhood = submitted._openhood = True
    threading.Thread.start, concurrent.futures.ThreadPoolExecutor.submit = started, submitted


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
        self.hidden: set[str] = set()                            # values that a secret name held: hidden wherever they go next
        self.out: set = set()                                    # (step, line, which time it ran, host, port) already told
        self.claims: dict = {}                                   # frame -> the connections its line is using: [(socket, bytes sent before, step, line, which time)]
        self.inside: dict = {}                                   # calls a library is making on a connection: a number -> (object, connection, (socket, bytes sent before, step, line, which time))
        self.wire: dict = {}                                     # (step, line, which time it ran) -> [{"key", "out", "in"}]: each exchange of bytes by Python code

    def keep_hidden(self, name, value) -> None:
        """`api_key` held this value: `return api_key` gives it to a caller under another name. A short or plain word, or a number, is left out: it would hide ordinary text."""
        if secret(name) and isinstance(value, str) and len(self.hidden) < 200:
            v = str.__str__(value)
            if not re.search(r"\s", v) and re.search(r"[^\d.,+-]", v) and (len(v) >= 16 or len(v) >= 8 and re.search(r"\d", v)):
                self.hidden |= {v, json.dumps(v)[1:-1], json.dumps(v, ensure_ascii=False)[1:-1], repr(v)[1:-1]}

    def mask(self, text: str) -> str:
        for v in sorted(self.hidden, key=len, reverse=True):
            text = text.replace(v, "•••")
        return text

    def ms(self) -> float:
        return round((time.perf_counter() - self.t0) * 1000, 2)

    def add(self, kind: str, **data) -> None:
        self.events.append({"t": kind, "at": self.ms(), **data})


class Recorder:
    """Records the functions written in `files` (absolute path -> path shown)."""

    def __init__(self, files: dict[str, str]):
        self.files, self.active, self.lock, self.tool = files, 0, threading.Lock(), None
        self.count = itertools.count()
        self.watched: set = set()                                # code of the library functions whose end is waited for
        self.opens: set = set()                                  # code of the `connect` functions of database drivers (PEP 249)
        self.owner: dict = {}                                    # connection -> what it last sent, to add what comes back

    def _open(self) -> None:
        if self.tool is None:
            self.tool = next((i for i in (4, 3, 2, 1, 0) if _mon.get_tool(i) is None), None)
            if self.tool is None:
                raise RuntimeError("no free sys.monitoring slot (a debugger, a profiler and coverage already use them)")
            _mon.use_tool_id(self.tool, "openhood")
            for event, fn in ((_E.CALL, self._call), (_E.C_RETURN, self._called), (_E.C_RAISE, self._called), (_E.PY_START, self._start), (_E.PY_RESUME, self._resume), (_E.PY_THROW, self._throw), (_E.PY_RETURN, self._return),
                              (_E.PY_YIELD, self._yield), (_E.PY_UNWIND, self._unwind), (_E.LINE, self._line), (_E.EXCEPTION_HANDLED, self._handled)):
                _mon.register_callback(self.tool, event, _guard(fn))

    def begin(self, run: Run) -> None:
        """Record what the current task does from here on, and everything it starts."""
        network.install(self._sends, self._wire)
        _carry()
        with self.lock:
            self._open()
            self.active += 1
            _mon.set_events(self.tool, _EVENTS)
        run.traced = True
        run.tokens = _run.set(run), _step.set(None)

    def end(self, run: Run) -> None:
        run.done = True
        for frame in list(run.claims):
            self._settle(run, frame)
        for i in list(run.inside):
            if x := run.inside.pop(i, None):
                self._count(run, x[2])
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
        run.frames[frame] = [n, parent, run.ms(), {}, 0, {}, {}, {"at": None, "seen": {}, "texts": [], "ix": {}}]      # id, caller, start, lines, items given, exceptions handled, values before it ran, values after each statement
        run.at[n], run.names[n] = frame, code.co_qualname
        _step.set(n)
        names, values = code.co_varnames[:code.co_argcount + code.co_kwonlyargcount + bool(code.co_flags & 4) + bool(code.co_flags & 8)], frame.f_locals
        everything = [(k, values[k]) for k in names if k in values]
        given = [(k, v) for i, (k, v) in enumerate(everything) if not (i == 0 and k in ("self", "cls"))]
        for k, v in everything:
            run.keep_hidden(k, v)
        before = show_args(everything) if run.text < MAX_TEXT else []
        run.frames[frame][6] = {a["name"]: a["value"] for a in before}
        args = [a for a in before if any(a["name"] == k for k, _ in given)]
        run.text += sum(len(a["value"]) for a in before)
        if run.text < MAX_TEXT:
            run.shapes[n, "input"] = [shape(None if secret(k) and v is None else "" if secret(k) else v, k) for k, v in given]
        up = run.at.get(parent) if parent is not None else None      # the caller, on the line that led here
        run.add("start", id=n, parent=parent, from_line=up.f_lineno if up is not None else None, via=self._via(frame.f_back), file=self.files[code.co_filename], line=code.co_firstlineno, name=code.co_name, args=args)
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
        run, n = _run.get(), _step.get()
        if run is None or run.done:
            return
        if n is not None and (frame := run.at.get(n)):
            self._place(run, n, frame.f_lineno, run.frames[frame][3].get(frame.f_lineno, 0), host, port)

    def _wire(self, way: str, key, data: bytes) -> None:
        """What goes out belongs to the line that sends it; what comes back, to the line that sent last on that connection."""
        if way == "out":
            run, n = _run.get(), _step.get()
            frame = run.at.get(n) if run is not None and not run.done and n is not None else None
            if frame is None:
                return
            line = frame.f_lineno
            recs = run.wire.setdefault((n, line, run.frames[frame][3].get(line, 0)), [])
            rec = next((x for x in reversed(recs) if x["key"] == key), None)
            if rec is None or rec["in"] and _REQUEST.match(data):      # another connection, or the next HTTP request on this one
                if len(recs) < 100:
                    recs.append(rec := {"key": key, "out": bytearray(), "in": bytearray()})
                else:
                    rec = recs[-1]
            if len(self.owner) > 10_000:
                self.owner.clear()
            self.owner[key] = rec
        else:
            rec = self.owner.get(key)
            if rec is None:
                return
        if len(rec[way]) < WIRE:
            rec[way] += data[:WIRE - len(rec[way])]

    def _call(self, frame, code, offset, func, arg0):
        """A project line calls into a library: if what it calls holds a connection, that connection is this line's until the line is over."""
        self._driver(func)
        if not self._mine(code):
            return self._library(func, arg0)
        if type(func) is types.FunctionType and func.__code__.co_filename in self.files:      # the project's own function: followed by its own events
            return None
        if not (k := self._known(frame)):
            return None
        s = network.held(self._receiver(func, arg0)) or (network.held(arg0, int) if network.foreign(func) else None)
        if s is not None:
            line = frame.f_lineno
            run, step = k[0], k[2]
            claims = run.claims.setdefault(frame, [])
            if len(claims) < 50:
                claims.append((s, network.sent(s), step[0], line, step[3].get(line, 0)))
            else:
                s.close()
        return None

    def _driver(self, func) -> None:
        """`connect` of a database driver: the connection it returns has just been opened, so something was sent."""
        if getattr(func, "__name__", None) != "connect" or (own := getattr(func, "__code__", None)) is None or own in self.opens or own.co_filename in self.files:
            return
        if hasattr(sys.modules.get(str(getattr(func, "__module__", "")).split(".")[0]), "apilevel"):      # what PEP 249 asks of every driver
            self.opens.add(own)
            _mon.restart_events()

    def _opened(self, value) -> None:
        run, n = _run.get(), _step.get()
        frame = run.at.get(n) if run is not None and not run.done and n is not None else None
        if frame is not None and (s := network.held(value)) is not None:
            with s:
                p = network.place(network.peer(s))
            if p:
                self._place(run, n, frame.f_lineno, run.frames[frame][3].get(frame.f_lineno, 0), *p)

    def _library(self, func, arg0):
        """A library calls something. Only calls on a database's or an event loop's connection are kept; every other place is switched off for good."""
        obj = self._receiver(func, arg0)
        what = network.kind(type(obj)) if obj is not None else None
        if what is None:
            return _mon.DISABLE
        run, n = _run.get(), _step.get()
        frame = run.at.get(n) if run is not None and not run.done and n is not None else None
        if frame is None:
            return None
        name, line = getattr(func, "__name__", ""), frame.f_lineno
        time_ = run.frames[frame][3].get(line, 0)
        if what == "loop":
            if name in ("write", "writelines") and (p := network.transport(obj)):
                self._place(run, n, line, time_, *p)
            return None
        conn = obj if callable(getattr(type(obj), "cursor", None)) else getattr(obj, "connection", None)
        if len(run.inside) > 50 or any(c is conn and x[2] == n for _, c, x in list(run.inside.values())):      # the driver's own calls, inside the one already followed
            return None
        own = getattr(func, "__code__", None)
        if own is not None and own.co_filename in self.files:
            return None
        s = network.held(obj)
        if s is None:
            return None
        before = network.sent(s)
        if before is None and not name.startswith("execute"):      # a local socket does not count its bytes: only what surely sends
            s.close()
            return None
        if own is not None and own not in self.watched:
            self.watched.add(own)
            _mon.restart_events()                                  # its end may have been switched off already
        run.inside[next(self.count)] = obj, conn, (s, before, n, line, time_)
        return None

    def _called(self, frame, code, offset, func, arg0):
        """The end of a call to a function written in C."""
        if (run := _run.get()) is not None and run.inside:
            self._over(run, self._receiver(func, arg0))

    def _left(self, frame, code) -> bool:
        """The end of a library's Python function; False when it is not one that is waited for."""
        if code not in self.watched:
            return False
        if (run := _run.get()) is not None and run.inside and code.co_varnames:
            first = frame.f_locals.get(code.co_varnames[0])
            self._over(run, first[0] if type(first) is tuple and first else first)      # a decorated method is given (self, ...)
        return True

    def _over(self, run, obj) -> None:
        for i, (o, _, claim) in list(run.inside.items()):
            if o is obj and run.inside.pop(i, None):               # another thread of the run may have just taken it
                return self._count(run, claim)

    @staticmethod
    def _receiver(func, arg0):
        """The object a method is called on. `conn.query(x)` arrives as the function `query` with `conn` first; a bound method carries it.
        A plain function given an object is not that object's method: `pool.put(conn)` does not use the connection."""
        if (own := getattr(func, "__self__", None)) is not None and not isinstance(own, type(sys)):
            return own
        name = getattr(func, "__name__", None)
        if name and arg0 is not None and arg0 is not _mon.MISSING:
            try:
                if getattr(type(arg0), name, None) is func:
                    return arg0
            except Exception:
                pass
        return None

    def _settle(self, run, frame) -> None:
        """The line is over: each connection it used and that sent something since is a call of that line."""
        for claim in run.claims.pop(frame, ()):
            self._count(run, claim)

    def _count(self, run, claim) -> None:
        s, before, step, line, time_ = claim
        with s:
            after, peer = network.sent(s), network.peer(s)
        if (before is None or after is None or after > before) and peer and (p := network.place(peer)):
            self._place(run, step, line, time_, *p)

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
            if frame in k[0].claims:
                self._settle(k[0], frame)
            k[2][3][line] = k[2][3].get(line, 0) + 1
            w, at = k[2][7], _statements(code.co_filename).get(line, (line, line))[0]
            if w["at"] != at:                                     # the statement before is over: what its variables hold now
                if w["at"] is not None:
                    self._note(k[0], frame, w)
                w["at"] = at
        return None

    def _note(self, run, frame, w) -> None:
        """After a statement: the value of each variable written in it. A loop keeps its first passes."""
        passes = w["seen"].setdefault(w["at"], [])
        if len(passes) >= PASSES or run.text >= MAX_TEXT:
            return
        now, entry = frame.f_locals, {}
        for name in _names(frame.f_code).get(w["at"], ()):
            if name in now:
                run.keep_hidden(name, now[name])
                text = "•••" if secret(name) and now[name] else show(now[name])
                if text not in w["ix"]:
                    w["ix"][text] = len(w["texts"])
                    w["texts"].append(text)
                    run.text += len(text)
                entry[name] = w["ix"][text]
        if not passes or passes[-1] != entry:                      # a `with` comes back to its line when it closes: nothing new
            passes.append(entry)

    def _finish(self, known, **data) -> None:
        if known:
            run, frame, step = known
            if frame in run.claims:
                self._settle(run, frame)
            run.frames.pop(frame, None)                            # the run may have ended while a thread still works
            run.at.pop(step[0], None)
            for exc, line in step[5].values():                     # handled here, and not raised again
                self._error(run, frame.f_code, exc, line, step[0])["caught"] = step[0]
            _step.set(step[1])
            for key in [k for k in run.wire if k[0] == step[0]]:  # what its lines sent and got back
                for rec in run.wire.pop(key):
                    out, back = (network.readable(bytes(rec[way])) if run.text < MAX_TEXT else "…" for way in ("out", "in"))
                    run.text += len(out) + len(back)
                    run.add("wire", id=step[0], line=key[1], out=out, back=back, sent=len(rec["out"]), got=len(rec["in"]))
            caught = [{"error": hide(error_text(exc))[:2000], "line": line} for exc, line in step[5].values()]
            w = step[7]
            if w["at"] is not None and "error" not in data:     # the last statement, the one that returned
                self._note(run, frame, w)
            spans = _statements(frame.f_code.co_filename)
            run.add("end", id=step[0], ms=round(run.ms() - step[2], 2), lines=list(step[3]), items=step[4], vars=self._values(run, frame, step[6]),
                    seen=w["seen"], texts=w["texts"], spans={a: spans.get(a, (a, a))[1] for a in w["seen"]}, caught=caught, **_lines_of(frame.f_code), **data)

    def _values(self, run, frame, before: dict) -> list[dict]:
        """Each variable of the function: its value when it started (None: not set yet) and when it ended."""
        if run.text >= MAX_TEXT:
            return []
        code, now = frame.f_code, frame.f_locals
        names = [k for k in dict.fromkeys(code.co_varnames + code.co_cellvars) if k in now and k != "__class__"]
        after = show_args([(k, now[k]) for k in names])
        run.text += sum(len(a["value"]) for a in after)
        return [{"name": a["name"], "before": before.get(a["name"]), "after": a["value"]} for a in after]

    def _return(self, frame, code, offset, value):
        if not self._mine(code):
            if code in self.opens:
                return self._opened(value)
            return None if self._left(frame, code) else _mon.DISABLE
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
        if self._mine(code) and not isinstance(exc, (GeneratorExit, asyncio.CancelledError)) and (not isinstance(exc, _ENDS) or self._deeper(exc, code)) and (k := self._known(frame)) and len(k[2][5]) < 50:
            k[2][5][id(exc)] = exc, frame.f_lineno

    def _deeper(self, exc, code) -> bool:
        """It crossed another function of the project before it came to this one. The end of an iterator is not one of them."""
        tb = exc.__traceback__
        while tb:
            c = tb.tb_frame.f_code
            if c is not code and self._mine(c) and not (isinstance(exc, _ENDS) and c.co_name in ("__next__", "__anext__")):
                return True
            tb = tb.tb_next
        return False

    def _error(self, run, code, exc, line: int, step: int) -> dict:
        """The exception, told once: by the first project function it comes out of, or the one that handles it."""
        if self._deeper(exc, code) and id(exc) in run.error_of:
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
            if not k or isinstance(exc, GeneratorExit) or isinstance(exc, _ENDS) and code.co_name in ("__next__", "__anext__"):      # the reader stopped reading, or there is nothing more to read
                return self._finish(k)
            run, step = k[0], k[2]
            step[5].pop(id(exc), None)
            if not isinstance(exc, asyncio.CancelledError):
                e = self._error(run, code, exc, frame.f_lineno, step[0])
                e["crossed"].append(step[0])
            self._finish(k, error=hide(error_text(exc)))
        else:
            self._left(frame, code)
        return None


@functools.lru_cache(500)
def _statements(filename: str) -> dict[int, tuple[int, int]]:
    """Each line of a file -> (first, last) line of the statement it belongs to. A block (if, for, with, def...) counts by its header only."""
    try:
        tree = ast.parse("".join(linecache.getlines(filename)))
    except (SyntaxError, ValueError):
        return {}
    out = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.stmt):
            body = [x for f in ("body", "orelse", "finalbody", "handlers", "cases") for x in (getattr(node, f, None) or []) if hasattr(x, "lineno")]
            a = node.lineno
            b = min(x.lineno for x in body) - 1 if body else (node.end_lineno or a)
            for line in range(a, max(a, b) + 1):
                if line not in out or out[line][0] < a:       # the innermost statement owns the line
                    out[line] = (a, max(a, b))
    return out


@functools.lru_cache(2000)
def _lines_of(code) -> dict:
    """own: the lines whose code is this function's, not a function written inside it; head: last line of its `def`, parameters included."""
    spans, first = _statements(code.co_filename), code.co_firstlineno
    head = next((spans[n][1] for n in range(first, first + 60) if n in spans and spans[n][0] >= first), first)
    return {"own": sorted({n for _, _, n in code.co_lines() if n}), "head": head}


@functools.lru_cache(2000)
def _names(code) -> dict[int, tuple[str, ...]]:
    """First line of each statement -> the variables of the function it reads or writes."""
    spans, out = _statements(code.co_filename), {}
    for ins in dis.get_instructions(code):
        if ("FAST" in ins.opname or "DEREF" in ins.opname) and ins.positions and ins.positions.lineno:
            at = spans.get(ins.positions.lineno, (ins.positions.lineno,))[0]
            for name in ins.argval if isinstance(ins.argval, tuple) else (ins.argval,):
                if isinstance(name, str) and name != "__class__":
                    out.setdefault(at, {})[name] = None
    return {k: tuple(v) for k, v in out.items()}


@functools.lru_cache(2000)
def _statement(code, line: int) -> str:
    """The statement on a line, without layout: it tells two `raise` of a function apart and stays the same when the code moves."""
    a, b = _statements(code.co_filename).get(line, (line, line))      # the innermost statement: in a `try`, the line that raised, not the whole block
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
