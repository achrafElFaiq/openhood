"""The values of a function's variables: when it starts, after each of its statements, and when it ends."""

from __future__ import annotations

import functools
import inspect
import sys

from ..run import Call
from .describe_value import shape
from .group_lines import statements, variables
from .hide_secrets import MASK, is_blank, is_secret_name
from .show_value import show, show_args

PASSES = 20                                                      # times the values of a statement are kept, in a loop


def variables_of(frame) -> dict:
    """Until Python 3.12, a frame keeps the values it was asked for: an object deleted by the function would stay alive."""
    values = frame.f_locals
    if sys.version_info >= (3, 13):
        return values
    copy = dict(values)
    if sys.getrefcount(values) <= 3:                             # the frame, `values`, and this question: the app does not hold it
        values.clear()
    return copy


# ------------------------------------------------------------------ when it starts
def note_inputs(call: Call, code) -> list[dict]:
    """The arguments of the call: [{name, value}], without `self` and `cls`."""
    run, values = call.run, variables_of(call.frame)
    arguments = [(name, values[name]) for name in _argument_names(code) if name in values]
    given = arguments[1:] if arguments and arguments[0][0] in ("self", "cls") else arguments
    for name, value in arguments:
        run.secrets.add(name, value)
    shown = [] if run.is_full else show_args(arguments, run.secrets.add)
    call.inputs = {argument["name"]: argument["value"] for argument in shown}
    run.characters += sum(len(argument["value"]) for argument in shown)
    if not run.is_full:
        run.shapes[call.number, "input"] = [shape(_without_secret(name, value), name) for name, value in given]
    return shown[len(arguments) - len(given):]


def _argument_names(code) -> tuple[str, ...]:
    count = code.co_argcount + code.co_kwonlyargcount
    count += bool(code.co_flags & inspect.CO_VARARGS) + bool(code.co_flags & inspect.CO_VARKEYWORDS)
    return code.co_varnames[:count]


def _without_secret(name: str, value):
    if not is_secret_name(name):
        return value
    return None if value is None else ""


def find_secrets_named(call: Call) -> None:
    """`self.api_key = given`, `API_KEY`: the code names a secret that no variable of the function holds."""
    frame = call.frame
    names = _secret_names(frame.f_code)
    if not names:
        return
    fields = _fields_of(variables_of(frame).get(frame.f_code.co_varnames[0])) if frame.f_code.co_argcount else {}
    for name in names:
        call.run.secrets.add(name, frame.f_globals.get(name))
        call.run.secrets.add(name, fields.get(name))


@functools.lru_cache(2000)
def _secret_names(code) -> tuple[str, ...]:
    return tuple(name for name in code.co_names if is_secret_name(name))


def _fields_of(thing) -> dict:
    try:
        return object.__getattribute__(thing, "__dict__")
    except AttributeError:
        return {}


# ------------------------------------------------------------------ line by line
def line_runs(call: Call, code, line: int) -> None:
    call.line_counts[line] = call.passes(line) + 1
    first_line = statements(code.co_filename).get(line, (line, line))[0]
    if first_line != call.statement:
        statement_ends(call)
        call.statement = first_line


def statement_ends(call: Call) -> None:
    """Keep the value of each variable written in the statement. A loop keeps its first passes."""
    run = call.run
    if call.statement is None:
        return
    passes = call.values_after.setdefault(call.statement, [])
    if len(passes) >= PASSES or run.is_full:
        return
    values, places = variables_of(call.frame), {}
    for name in variables(call.frame.f_code).get(call.statement, ()):
        if name in values:
            run.secrets.add(name, values[name])
            places[name] = _place_of(call, MASK if is_secret_name(name) and not is_blank(values[name]) else show(values[name], run.secrets.add))
    if not passes or passes[-1] != places:                       # a `with` comes back to its line when it closes: nothing new
        passes.append(places)


def _place_of(call: Call, text: str) -> int:
    if text not in call.place_of_text:
        call.place_of_text[text] = len(call.texts)
        call.texts.append(text)
        call.run.characters += len(text)
    return call.place_of_text[text]


# ------------------------------------------------------------------ when it ends
def note_output(call: Call, value) -> str:
    run = call.run
    if run.is_full:
        return "…"
    text = show(value, run.secrets.add)
    run.characters += len(text)
    run.shapes[call.number, "output"] = [shape(value, "return")]
    return text


def values_at_the_end(call: Call) -> list[dict]:
    """Each variable of the function: its value when it started (None: not set yet) and when it ended."""
    find_secrets_named(call)
    if call.run.is_full:
        return []
    code, values = call.frame.f_code, variables_of(call.frame)
    names = [name for name in dict.fromkeys(code.co_varnames + code.co_cellvars) if name in values and name != "__class__"]
    shown = show_args([(name, values[name]) for name in names], call.run.secrets.add)
    call.run.characters += sum(len(variable["value"]) for variable in shown)
    return [{"name": v["name"], "before": call.inputs.get(v["name"]), "after": v["value"]} for v in shown]
