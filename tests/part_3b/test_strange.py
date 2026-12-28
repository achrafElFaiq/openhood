"""Story 13: strange content is saved like the rest. The project 07_strange holds the strange values."""
import json

from client import get, raw_get
from compare import different, field_problems, list_problems, live_problems, note_problems, structure_problems, text_problems
from framework import check, run_script, test

JSON = {"Content-Type": "application/json"}


class Strange:
    """Sends strange requests one after the other, and reads each one as it is saved, now and after a restart."""

    def __init__(self, bench):
        self.notebook = bench.folder / "notebook"
        self.server = bench.server("07_strange", env={"NOTEBOOK": str(self.notebook)}).start()
        self.problems, self.sent, self.saved = [], 0, []

    def send(self, name, path, method="GET", body=None, headers=None, raw=False):
        """The answer and what is saved of it ({} when it is not listed)."""
        answer = raw_get(self.server.port, path) if raw else get(self.server.port, path, method, body, headers)
        return answer, self.read(name)

    def read(self, name):
        self.sent += 1
        dashboard = self.server.dashboard
        lost_before = self.sent - 1 - len(self.saved)
        dashboard.wait_for(self.sent)
        state = dashboard.state()
        if state["total"] != len(self.saved) + 1:
            self.problems.append(f"{name}: expected the request to be listed, got lost = {state['lost'] - lost_before}, failed: {state['failed']}")
            return {}
        saved = dashboard.saved(state["runs"][0]["id"])
        self.saved.append(saved)
        self.compare(name, structure_problems(saved))
        return saved

    def notes(self):
        """Of the last request: the app wrote them down."""
        lines = self.notebook.read_text().splitlines()
        self.notebook.write_text("")
        return [json.loads(line) for line in lines]

    def compare(self, name, *problems):
        self.problems += [f"{name}: {problem}" for some in problems for problem in some]

    def end(self):
        """All that was saved is still there, the same, after a restart; and a normal request is saved."""
        self.server.stop()
        self.server.start()
        for saved in self.saved:
            again = self.server.dashboard.saved(saved["run"]["id"])
            self.compare(f"{saved['run']['path'][:60]} after a restart", *(different(part, saved[part], again[part]) for part in saved))
        get(self.server.port, "/normal/1")
        self.compare("a normal request after them", list_problems([*(saved["run"]["path"] for saved in self.saved), "/normal/1"],
                                                                self.server.dashboard.wait_for(len(self.saved) + 1)))
        check(self.problems)


@test()
def story_13_strange_values(bench):
    """What `carry` received and gave back is in its notes. repr() writes a lone surrogate and a null in plain letters."""
    strange = Strange(bench)
    for name in ("surrogate", "null", "emoji", "right_to_left", "newlines", "quote", "over_64_bits", "under_64_bits", "huge_integer", "nan",
                 "infinity", "minus_infinity"):
        _, saved = strange.send(name, f"/value/{name}")
        if saved:
            strange.compare(name, note_problems(strange.notes(), saved))
    strange.end()


@test()
def story_13_strange_values_are_the_same_live_and_saved(bench):
    strange = Strange(bench)
    for name in ("surrogate", "null", "emoji", "newlines", "huge_integer", "nan", "endless_integer", "circle", "long_text"):
        events = strange.server.dashboard.send("/value/{name}", f"/value/{name}")
        if saved := strange.read(name):
            strange.compare(name, live_problems(events, saved))
    strange.end()


@test()
def story_13_values_that_cannot_be_written(bench):
    """An integer of 5,000 digits, an object without repr(), a list inside itself: the spec does not say how they are shown."""
    strange = Strange(bench)
    for name in ("endless_integer", "unprintable", "circle", "bytes", "long_text", "odd_keys"):
        answer, saved = strange.send(name, f"/value/{name}")
        if saved:
            strange.compare(name, field_problems({"status": answer.status, "path": f"/value/{name}"}, saved["run"]),
                            different("functions", True, "carry" in [call["qualname"] for call in saved["calls"]]))
    strange.end()


@test()
def story_13_strange_errors(bench):
    strange = Strange(bench)
    for name, exception in {"no_message": "ValueError", "huge_message": "ValueError", "surrogate": "ValueError", "null": "ValueError", "emoji_name": "Émoji",
                            "speechless": "Speechless", "integer": "KeyError", "group": "ExceptionGroup"}.items():
        _, saved = strange.send(name, f"/error/{name}")
        if saved:
            strange.compare(name, different("status", 500, saved["run"]["status"]),
                            different("exceptions", True, exception in [error["exception"].split(".")[-1] for error in saved["errors"]]))
    strange.end()


@test()
def story_13_strange_answers(bench):
    strange = Strange(bench)
    for name in ("json_that_is_not", "image_that_is_not", "text_that_is_not", "unknown_charset", "wrong_charset", "not_a_type", "json_nan",
                 "json_surrogate", "empty_json"):
        answer, saved = strange.send(name, f"/answer/{name}")
        if saved:
            expected = {"status": 200, "output_size": len(answer.body), "output_type": dict(answer.headers)["content-type"]}
            strange.compare(name, field_problems(expected, saved["run"]))
            if name in ("json_that_is_not", "unknown_charset", "json_nan"):  # texts that can be shown as they are
                strange.compare(name, text_problems("output", answer.body.decode(), saved["run"]["output"]))
    strange.end()


@test()
def story_13_status_codes_that_the_server_sends(bench):
    strange = Strange(bench)
    for code in (201, 204, 299, 304, 418, 599):
        for route in ("status", "refuse"):
            answer, saved = strange.send(f"{route} {code}", f"/{route}/{code}")
            strange.compare(f"{route} {code}", different("status of the answer", code, answer.status), field_problems({"status": code}, saved.get("run", {})))
    strange.end()


@test(slow=True)
def story_13_status_codes_that_only_a_test_client_lets_pass(bench):
    run_script(bench.server("07_strange", script="status_codes.py"))
    listed = bench.server("07_strange").start().dashboard.wait_for(4)
    check(different("status", [999, 799, 600, 201], [request["status"] for request in listed]))


@test()
def story_13_status_codes_that_the_server_refuses(bench):
    """The app gives them, the server fails, the client gets nothing: these requests ended too."""
    strange = Strange(bench)
    for code in (0, 99, 1000, -1, 2**70):
        strange.send(f"status {code}", f"/status/{code}", raw=True)
        strange.send(f"refuse {code}", f"/refuse/{code}", raw=True)
    strange.end()


@test()
def story_13_strange_paths_queries_and_headers(bench):
    strange = Strange(bench)
    cases = {"emoji": "%F0%9F%99%82", "null": "a%00b", "right_to_left": "%D7%A9%E2%80%AE", "not_utf8": "%FF%FE", "surrogate": "%ED%A0%80",
             "8000_characters": "x" * 8000, "percent": "100%25%zz", "slashes": "//a/../b//"}
    for name, text in cases.items():
        query = "" if name == "8000_characters" else f"?q={text}%0D%0A"
        answer, saved = strange.send(name, f"/text/{text}{query}", headers={"X-Strange": "\xff\xe9\xa0"})
        if saved:
            strange.compare(name, different("status of the answer", 200, answer.status), text_problems("output", answer.body.decode(), saved["run"]["output"]))
            notes = strange.notes()
            if name == "8000_characters":  # long values are cut
                strange.compare(name, different("start of the path", "/text/xxxxxxxx", saved["run"]["path"][:14]))
            else:
                strange.compare(name, note_problems(notes, saved))
    strange.end()


@test()
def story_13_strange_bodies(bench):
    strange = Strange(bench)
    bodies = {"empty": b"", "not_utf8": b"\xff\xfe\x00", "broken_json": b'{"a": ', "nan": b"[NaN, 1e999]", "surrogate": b'{"\\ud800": "\\u0000"}',
              "long_number": b"[" + b"9" * 5000 + b"]", "twice_the_same_key": b'{"a": 1, "a": 2}', "deep_500": b"[" * 500 + b"]" * 500,
              "deep_100000": b"[" * 100_000 + b"]" * 100_000, "20_MB": b"[" + b"1," * 10_000_000 + b"1]"}
    for route in ("/size", "/json"):
        for name, body in bodies.items():
            if (route, name) == ("/json", "20_MB"):
                continue
            answer, saved = strange.send(f"{route} {name}", route, "POST", body, JSON)
            if saved:
                strange.compare(f"{route} {name}", different("status", answer.status, saved["run"]["status"]),
                                different("output_size", len(answer.body), saved["run"]["output_size"]))
    strange.end()


@test()
def story_13_very_large_answers_and_many_calls(bench):
    strange = Strange(bench)
    _, saved = strange.send("an answer of 20 MB", "/big")
    if saved:
        strange.compare("an answer of 20 MB", different("output_size", 20_000_000, saved["run"]["output_size"]))
    for path, calls in (("/calls/4000", 4001), ("/calls/5000", 5001), ("/calls/12000", 12001), ("/down/300", 302), ("/down/600", 602)):
        _, saved = strange.send(path, path)
        if saved:  # what the recorder dropped is counted
            strange.compare(path, different("calls + dropped", calls, len(saved["calls"]) + saved["run"]["dropped"]), different("status", 200, saved["run"]["status"]))
    _, saved = strange.send("endless recursion", "/down/100000")
    if saved:
        strange.compare("endless recursion", different("status", 500, saved["run"]["status"]))
    strange.end()


@test()
def story_13_names_that_are_not_ascii(bench):
    strange = Strange(bench)
    _, saved = strange.send("names", "/names/21")
    if saved:
        strange.compare("names", note_problems(strange.notes(), saved), different("file", True, "数える.py" in [call["file"] for call in saved["calls"]]))
    strange.end()
