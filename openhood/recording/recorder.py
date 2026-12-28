"""Listens to Python while a request runs, and fills its notebook (Run).

Python tells, through `sys.monitoring`, when a function starts, pauses, resumes and ends, and which line runs. Each signal has its
method here: it updates the graph (graph.py), then adds the details (details/). Signals are on only while a request is followed,
and Python is asked to stop telling about the functions of libraries.
"""

from __future__ import annotations

import asyncio
import functools
import inspect
import sys
import threading

from . import graph
from .details import errors, python_sockets, variables
from .details.connections import STOP_TELLING, Connections, answers_with_python
from .details.group_lines import lines_of, statements
from .handed_work import HandedWork
from .run import Call, Run

_monitoring = sys.monitoring
_signals = _monitoring.events
_GENERATOR = inspect.CO_GENERATOR | inspect.CO_ASYNC_GENERATOR
# what carries every request is not a library the code chose to go through
_FRAMEWORK = {"fastapi", "starlette", "uvicorn", "anyio", "openhood"}


def _safely(method):
    """A signal arrives inside the project's function: whatever goes wrong here must stay here."""
    @functools.wraps(method)
    def on_signal(code, *details):
        try:
            return method(sys._getframe(1), code, *details)
        except Exception:
            return None
    return on_signal


class Recorder:
    """One for the whole app. The current request says in which notebook to write."""

    def __init__(self, files):
        self.files = files                                       # which files are the project's
        self.connections = Connections(files)
        self.handed_work = HandedWork(files)
        self.requests_followed, self.lock = 0, threading.Lock()
        self.slot: int | None = None                             # our place among the tools that listen to Python

    # -------------------------------------------------------------- one request
    def begin(self, run: Run) -> None:
        """Follow what the current task does from here on, and everything it starts."""
        python_sockets.listen(self.connections.python_sends, self.connections.python_exchanges)
        with self.lock:
            self._take_a_slot()
            self.requests_followed += 1
            _monitoring.set_events(self.slot, self.signals)
        run.traced = True
        run.token = graph.enter(run)

    def end(self, run: Run) -> None:
        run.done = True
        self.connections.run_ends(run)
        graph.leave(run)
        with self.lock:
            self.requests_followed -= 1
            if not self.requests_followed:
                _monitoring.set_events(self.slot, _signals.NO_EVENTS)
                self.handed_work.forget()

    def _take_a_slot(self) -> None:
        if self.slot is not None:
            return
        self.slot = next((slot for slot in (4, 3, 2, 1, 0) if _monitoring.get_tool(slot) is None), None)
        if self.slot is None:
            raise RuntimeError("no free sys.monitoring slot (a debugger, a profiler and coverage already use them)")
        _monitoring.use_tool_id(self.slot, "openhood")
        methods = {
            _signals.PY_START: self.function_starts,
            _signals.PY_YIELD: self.function_pauses,
            _signals.PY_RESUME: self.function_resumes,
            _signals.PY_THROW: self.function_resumes_with_error,
            _signals.PY_RETURN: self.function_returns,
            _signals.PY_UNWIND: self.function_fails,
            _signals.LINE: self.line_runs,
            _signals.EXCEPTION_HANDLED: self.error_is_handled,
            _signals.CALL: self.something_is_called,
            _signals.C_RETURN: self.c_function_ends,
            _signals.C_RAISE: self.c_function_ends,
        }
        for signal, method in methods.items():
            _monitoring.register_callback(self.slot, signal, _safely(method))
        # the two signals of C functions come with CALL, and cannot be asked for
        self.signals = functools.reduce(int.__or__, methods.keys() - {_signals.C_RETURN, _signals.C_RAISE})

    # -------------------------------------------------------------- a function of the project, from its start to its end
    def function_starts(self, frame, code, offset):
        if work_changes_hands := self.handed_work.starts.get(code):
            return work_changes_hands(frame)
        if not self.files.has_function(code):
            return STOP_TELLING
        call = graph.function_starts(frame, code)
        if call is None:
            return None
        library, inputs = None, []
        try:
            library = self._library_before(frame)
            inputs = variables.note_inputs(call, code)
        except Exception:                                        # a value that cannot be read: the function ran all the same
            pass
        try:
            self._write_start(call, code, library, inputs)
        except Exception:                                        # the program is out of stack: nothing may point to this call
            graph.function_ends(call)
        return None

    def _write_start(self, call: Call, code, library: dict | None, inputs: list[dict]) -> None:
        file = self.files[code.co_filename]
        self.files.source(file)                                  # kept now, before anyone can edit it
        call.run.add("start", id=call.number, parent=call.parent, from_line=graph.line_of_caller(call), via=library, file=file,
                     line=code.co_firstlineno, name=code.co_name, qualname=code.co_qualname, args=inputs)

    def function_pauses(self, frame, code, offset, value):
        if not self.files.has_function(code):
            return STOP_TELLING
        # a generator hands an item to its reader; a coroutine, or an async generator that awaits, only waits
        gives_item = code.co_flags & inspect.CO_GENERATOR or type(value).__name__ == "async_generator_wrapped_value"
        if gives_item and (call := graph.call_of(frame)):
            graph.function_pauses(call)
            call.items_given += 1
            if call.items_given == 1:                            # from now on it waits for its reader: what follows is not parallel to it
                call.run.add("yield", id=call.number)
        return None

    def function_resumes(self, frame, code, offset):
        if not self.files.has_function(code):
            return STOP_TELLING
        if call := graph.call_of(frame):
            graph.function_resumes(call)
        return None

    def function_resumes_with_error(self, frame, code, offset, error):      # Python does not allow STOP_TELLING here
        if self.files.has_function(code) and (call := graph.call_of(frame)):
            graph.function_resumes(call)

    def function_returns(self, frame, code, offset, value):
        if not self.files.has_function(code):
            return self._library_function_returns(frame, code, value)
        if call := graph.call_of(frame):
            graph.function_ends(call)
            if call.works_for:                                   # its values are those of the other request
                return None
            is_generator = code.co_flags & _GENERATOR
            self._write_end(call, **({} if is_generator else {"value": variables.note_output(call, value)}))
        return None

    def function_fails(self, frame, code, offset, error):        # Python does not allow STOP_TELLING here
        if work_is_refused := self.handed_work.fails.get(code):
            work_is_refused(frame)
        if not self.files.has_function(code):
            self.connections.library_function_ends(frame, code)
            return
        call = graph.call_of(frame)
        if call is None:
            return
        graph.function_ends(call)
        if call.works_for:
            return
        # the reader stopped reading, or there is nothing more to read
        if isinstance(error, GeneratorExit) or errors.is_end_of_items(error, code):
            self._write_end(call)
            return
        errors.raised_again(call, error)
        if isinstance(error, asyncio.CancelledError):
            self._write_end(call, error=errors.STOPPED)
            return
        noted = errors.note_error(call, self.files, error, call.line)      # its text is asked once: the app may have written `__str__`
        noted["crossed"].append(call.number)
        self._write_end(call, error=noted["message"])

    def _write_end(self, call: Call, **result) -> None:
        """`result` is its value or its error; nothing for a generator."""
        self.connections.line_ends(call)
        handled = errors.errors_handled_by(call, self.files)
        self.connections.call_ends(call)
        if "error" not in result:
            variables.statement_ends(call)                       # the last one, that returned
        code = call.frame.f_code
        last_lines = statements(code.co_filename)
        call.run.add("end", id=call.number, ms=round(call.run.ms() - call.started, 2), lines=list(call.line_counts),
                     items=call.items_given, vars=variables.values_at_the_end(call), seen=call.values_after, texts=call.texts,
                     spans={first: last_lines.get(first, (first, first))[1] for first in call.values_after}, caught=handled,
                     **lines_of(code), **result)

    # -------------------------------------------------------------- inside a function of the project
    def line_runs(self, frame, code, line):
        if not self.files.has_function(code):
            return STOP_TELLING
        if (call := graph.call_of(frame)) and not call.works_for:
            if call.connections:
                self.connections.line_ends(call)
            variables.line_runs(call, code, line)
        return None

    def error_is_handled(self, frame, code, offset, error):      # Python does not allow STOP_TELLING here
        if self.files.has_function(code) and (call := graph.call_of(frame)) and not call.works_for:
            errors.note_handled(call, self.files, error, call.line)

    # -------------------------------------------------------------- calls to libraries
    def something_is_called(self, frame, code, offset, function, first_argument):
        if answers_with_python(function):
            return None
        self.connections.learn_connector(function)
        if not self.files.has_function(code):
            return self.connections.library_calls(function, first_argument)
        self.connections.project_calls(graph.call_of(frame), function, first_argument)
        return None

    def c_function_ends(self, frame, code, offset, function, first_argument):
        self.connections.c_function_ends(function, first_argument)

    def _library_function_returns(self, frame, code, value):
        if work_changes_hands := self.handed_work.returns.get(code):
            return work_changes_hands(frame, value)
        if code in self.connections.connectors:
            return self.connections.database_opened(value)
        return None if self.connections.library_function_ends(frame, code) else STOP_TELLING

    def _library_before(self, frame) -> dict | None:
        """The library between this function and the one of the project that led to it, None for a direct call.
        In a new task the stack stops at the event loop: the library that made the task is then the last one seen."""
        library = None
        for _ in range(200):
            frame = frame.f_back
            if frame is None or self.files[frame.f_code.co_filename] is not None:
                return library
            package = str(frame.f_globals.get("__name__") or "").split(".")[0]
            if package == "asyncio":                             # the name of an inner function of the library would say little
                return library and {"package": library["package"], "name": library["package"]}
            if package and package not in sys.stdlib_module_names and package not in _FRAMEWORK:
                library = {"package": package, "name": f"{frame.f_code.co_qualname.replace('.<locals>', '')}()"}
        return None
