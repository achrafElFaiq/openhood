"""The comparisons of compare.py see wrong results. A right one gives no problem, each wrong one gives at least one."""
from copy import deepcopy

import rush
from client import Answer, Reply
from compare import (answer_problems, copy_problems, id_problems, list_problems, live_problems, note_problems, order_problems, secret_problems,
                     structure_problems, text_problems)
from framework import check, test

LISTED = [{"id": 3, "path": "/c"}, {"id": 2, "path": "/b"}, {"id": 1, "path": "/a"}]
NOTES = rush.notes("/few/4")


def call(step, parent, qualname, output, **more):
    return {"step": step, "parent_step": parent, "order_no": step + 1, "qualname": qualname, "file": "app.py", "line": 1, "output": output, "items": None,
            "input": [{"name": "n", "value": "4"}], "start_us": 100, "duration_us": 50, "error_no": None, "detail": {"lines": [2]}} | more


SAVED = {"run": {"id": 1, "status": 200, "output": "5", "output_size": 1, "duration_us": 300}, "calls": [call(0, None, "few", "5"), call(1, 0, "step_01", "5")],
         "errors": [], "external": [], "new": []}
EVENTS = [{"t": "start", "id": 0, "parent": None, "qualname": "few", "file": "app.py", "line": 1, "args": [{"name": "n", "value": "4"}], "at": 0.1},
          {"t": "start", "id": 1, "parent": 0, "qualname": "step_01", "file": "app.py", "line": 1, "args": [{"name": "n", "value": "4"}], "at": 0.1},
          {"t": "end", "id": 1, "ms": 0.05, "lines": [2], "items": 0, "value": "5"}, {"t": "end", "id": 0, "ms": 0.05, "lines": [2], "items": 0, "value": "5"},
          {"t": "response", "ms": 0.3, "status": 200, "size": 1, "body": "5"}]


def changed(value, *path_and_new):
    """A copy with one thing changed: changed(SAVED, "calls", 0, "output", "6")."""
    *path, last, new = path_and_new
    copy = deepcopy(value)
    inside = copy
    for key in path:
        inside = inside[key]
    inside[last] = new
    return copy


def verdict(compare, right, wrongs):
    unseen = [f"expected no problem for the right one, got {compare(right)}"] if compare(right) else []
    return unseen + [f"expected a problem for: {name}, got none" for name, wrong in wrongs.items() if not compare(wrong)]


@test(servers=0)
def the_list(bench):
    check(verdict(lambda listed: list_problems(["/a", "/b", "/c"], listed), LISTED, {
        "a missing request": LISTED[1:], "a duplicate": [{"id": 4, "path": "/c"}, *LISTED], "a duplicate in place of another": changed(LISTED, 0, "path", "/b"),
        "the same id twice": changed(LISTED, 0, "id", 2), "nothing": []}))
    check(verdict(id_problems, LISTED, {"ids that go up": LISTED[::-1]}))
    check(verdict(lambda listed: order_problems(["/a", "/b", "/c"], listed), LISTED, {"another order": [LISTED[1], LISTED[0], LISTED[2]]}))


@test(servers=0)
def the_calls(bench):
    check(verdict(lambda saved: note_problems(NOTES, saved), SAVED, {
        "a missing call": changed(SAVED, "calls", SAVED["calls"][:1]), "a call twice": changed(SAVED, "calls", [*SAVED["calls"], call(2, 0, "step_01", "5")]),
        "another output": changed(SAVED, "calls", 1, "output", "6"), "another input": changed(SAVED, "calls", 1, "input", 0, "value", "5"),
        "another parent": changed(SAVED, "calls", 1, "parent_step", None), "no input": changed(SAVED, "calls", 1, "input", []),
        "an error that did not happen": changed(changed(SAVED, "calls", 1, "error_no", 1), "errors", [{"no": 1, "exception": "ValueError", "message": ""}])}))


@test(servers=0)
def partial_requests(bench):
    error = {"no": 1, "raised_step": 7, "caught_step": None}
    check(verdict(structure_problems, SAVED, {
        "no parent": changed(SAVED, "calls", SAVED["calls"][1:]), "no error": changed(SAVED, "calls", 0, "error_no", 1), "a step twice": changed(SAVED, "calls", 1, "step", 0),
        "an error raised nowhere": changed(SAVED, "errors", [error]), "an outside call from nowhere": changed(SAVED, "external", [{"step": 7}])}))


@test(servers=0)
def live_and_saved(bench):
    check(verdict(lambda saved: live_problems(EVENTS, saved), SAVED, {
        "a missing call": changed(SAVED, "calls", SAVED["calls"][:1]), "another output": changed(SAVED, "calls", 1, "output", "6"),
        "another input": changed(SAVED, "calls", 1, "input", []), "other lines": changed(SAVED, "calls", 1, "detail", {"lines": [3]}),
        "another duration": changed(SAVED, "calls", 1, "duration_us", 5000), "another status": changed(SAVED, "run", "status", 500),
        "another answer": changed(SAVED, "run", "output", "6"), "another size": changed(SAVED, "run", "output_size", 2)}))


@test(servers=0)
def before_and_after_a_restart(bench):
    check(verdict(lambda after: copy_problems([SAVED], after), [deepcopy(SAVED)], {
        "a missing request": [], "one more": [SAVED, changed(SAVED, "run", "id", 2)], "another value": [changed(SAVED, "calls", 0, "output", "6")],
        "a missing call": [changed(SAVED, "calls", SAVED["calls"][:1])]}))


@test(servers=0)
def answers(bench):
    right = {"/a": Answer(200, [("x", "1")], b"a")}
    check(verdict(lambda got: answer_problems(right, got), right, {
        "status": {"/a": Answer(500, [("x", "1")], b"a")}, "headers": {"/a": Answer(200, [], b"a")}, "body": {"/a": Answer(200, [("x", "1")], b"b")}}))
    check(verdict(rush.answer_problems, [Reply("/few/4", 200, b"5", 0)], {"a wrong sum": [Reply("/few/4", 200, b"6", 0)], "a failure": [Reply("/few/4", 500, b"5", 0)]}))
    check(verdict(lambda got: text_problems("output", '{"a":1}', got), '{"a": 1}', {"another value": '{"a": 2}', "nothing": None}))


@test(servers=0)
def secrets(bench):
    secret = 'pass"é\\word'
    check(verdict(lambda content: secret_problems([secret], {"file": content}), b"password: \xe2\x80\xa2", {
        "plain": b"..." + secret.encode() + b"...", "in JSON": rb'{"a": "pass\"\u00e9\\word"}', "in JSON, with its accent": 'pass\\"é\\\\word'.encode(),
        "in JSON inside JSON": rb'"{\"a\": \"pass\\\"\\u00e9\\\\word\"}"', "in an address": b"a=pass%22%C3%A9%5Cword", "in UTF-16": secret.encode("utf-16-le")}))
