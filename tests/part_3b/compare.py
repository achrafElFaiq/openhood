"""Compares what is saved with what is expected. Every function gives the list of the differences: empty when all is right.
checker_tests.py shows that each of them sees wrong results."""
import json
import re
from collections import Counter
from urllib.parse import quote


# ---------------------------------------------------------------- the list

def list_problems(sent_paths, listed):
    """Every request that was sent is listed once, nothing else is, and ids only grow."""
    sent, found = Counter(sent_paths), Counter(request["path"] for request in listed)
    missing, extra = sent - found, found - sent
    problems = []
    if missing:
        problems.append(f"expected {sent.total()} requests, got {found.total()}: {missing.total()} missing, like {few(missing)}")
    if extra:
        problems.append(f"expected each request once, got {extra.total()} too many, like {few(extra)}")
    return problems + id_problems(listed)


def id_problems(listed):
    ids = [request["id"] for request in listed]
    if ids != sorted(set(ids), reverse=True):
        return [f"expected ids that are unique and go down, got {ids[:20]}..."]
    return []


def order_problems(paths_as_ended, listed):
    """The list is the reverse of the order in which the requests ended."""
    return different("order, newest first", list(reversed(paths_as_ended)), [request["path"] for request in listed])


# ---------------------------------------------------------------- one request

def field_problems(expected, got):
    return [problem for name in expected for problem in different(name, expected[name], got.get(name))]


def structure_problems(saved):
    """Nothing is partial: each step, parent and error that is named exists."""
    steps = [call["step"] for call in saved["calls"]]
    errors = [error["no"] for error in saved["errors"]]
    problems = []
    if len(set(steps)) != len(steps):
        problems.append(f"expected each step once, got {few(Counter(steps) - Counter(set(steps)))} several times")
    for call in saved["calls"]:
        if call["parent_step"] is not None and call["parent_step"] not in steps:
            problems.append(f"expected the parent of step {call['step']} to be saved, got no step {call['parent_step']}")
        if call["error_no"] is not None and call["error_no"] not in errors:
            problems.append(f"expected error {call['error_no']} of step {call['step']} to be saved, got errors {errors}")
    for error in saved["errors"]:
        problems += [f"expected {name} of error {error['no']} to exist, got {error[name]}"
                     for name in ("raised_step", "caught_step") if error[name] is not None and error[name] not in steps]
    problems += [f"expected the step of an outside call to exist, got {call['step']}" for call in saved["external"] if call["step"] not in steps]
    return problems


def note_problems(notes, saved):
    """The calls are the ones that the app wrote down (see projects/notebook.py), each once.
    A parent of None is not compared: the app cannot always know who started it (a thread, a task)."""
    left, problems = [as_note(call, saved) for call in saved["calls"]], []
    for note in notes:
        match = next((call for call in left if agrees(note, call)), None)
        if match:
            left.remove(match)
        else:
            near = [call for call in left if call["qualname"] == note["qualname"]] or "no such call"
            problems.append(f"expected the call {short(note)}, got {short(near)}")
    noted = {note["qualname"] for note in notes}
    return problems + [f"expected no other call, got {short(call)}" for call in left if call["qualname"] in noted]


def as_note(call, saved):
    names = {other["step"]: other["qualname"] for other in saved["calls"]}
    error = next((error for error in saved["errors"] if error["no"] == call["error_no"]), None)
    return {"line": call["line"], "qualname": call["qualname"], "parent": names.get(call["parent_step"]), "output": call["output"],
            "input": {value["name"]: value["value"] for value in call["input"]}, "error": error and error["exception"], "message": error and error["message"]}


def agrees(note, call):
    return note["qualname"] == call["qualname"] and note["parent"] in (None, call["parent"]) \
        and note.get("line", call["line"]) == call["line"] \
        and all(call["input"].get(name) == value for name, value in note["input"].items()) \
        and (note["output"] is None or note["output"] == call["output"]) \
        and (note["error"] is None) == (call["error"] is None) \
        and (note["error"] is None or (note["error"] == call["error"].split(".")[-1] and note["message"] in call["message"]))


# ---------------------------------------------------------------- followed live / saved / saved again

def live_problems(events, saved):
    """What was followed live (/api/run) is what is saved (/api/saved)."""
    starts, ends = [e for e in events if e["t"] == "start"], {e["id"]: e for e in events if e["t"] == "end"}
    calls = sorted(saved["calls"], key=lambda call: call["step"])
    problems = different("steps, in order", [e["id"] for e in starts], [call["step"] for call in calls])
    errors = {error["no"]: error for error in saved["errors"]}
    for start, call in zip(starts, calls):
        end = ends.get(start["id"], {})
        expected = {"parent_step": start["parent"], "qualname": start["qualname"], "file": start["file"], "line": start["line"],
                    "input": start["args"], "output": end.get("value"), "items": end.get("items") or None}
        got = call | {"items": call["items"] or None}
        problems += [f"step {call['step']}: {problem}" for problem in field_problems(expected, got)]
        if end:
            message = errors.get(call["error_no"], {}).get("message")
            problems += different(f"step {call['step']}: error", end.get("error"), message)
            problems += different(f"step {call['step']}: lines", end["lines"], call["detail"]["lines"])
            problems += near(f"step {call['step']}: duration_us", end["ms"] * 1000, call["duration_us"])
        problems += near(f"step {call['step']}: start_us", start["at"] * 1000, call["start_us"])
    answer = next((e for e in events if e["t"] == "response"), None)
    if answer:
        problems += field_problems({"status": answer["status"], "output_size": answer["size"]}, saved["run"])
        problems += text_problems("output", answer["body"], saved["run"]["output"])
        problems += near("duration_us", answer["ms"] * 1000, saved["run"]["duration_us"])
    return problems


def text_problems(name, expected, got):
    """The same text, or the same JSON written with other spaces."""
    return different(name, as_json(expected), as_json(got))


def as_json(text):
    try:
        return json.loads(text, parse_constant=str)
    except (TypeError, ValueError):
        return text or None


def near(name, expected, got, margin=20):
    """Both are microseconds, one of them rounded."""
    return [] if abs(expected - got) <= margin else [f"{name}: expected {expected:.0f}, got {got}"]


def copy_problems(before, after):
    """Two readings of the same saved requests ({"run", "calls", ...} each) are identical."""
    old, new = ({saved["run"]["id"]: saved for saved in reading} for reading in (before, after))
    problems = different("ids", sorted(old), sorted(new))
    for id in sorted(old.keys() & new.keys()):
        problems += [f"request {id}: {problem}" for part in old[id] for problem in different(part, old[id][part], new[id].get(part))]
    return problems


# ---------------------------------------------------------------- answers and files

def answer_problems(without, with_openhood):
    """The app answers the same with OpenHood as without it."""
    problems = []
    for name, expected in without.items():
        got = with_openhood[name]
        problems += [f"{name}: {problem}" for part in ("status", "headers", "body") for problem in different(part, getattr(expected, part), getattr(got, part))]
    return problems


def secret_problems(secrets, contents):
    """No file holds a secret, plain or written as in JSON or in a URL."""
    return [f"expected no secret in the files, got {secret!r} in {name}" for name, content in contents.items() for secret in secrets
            if any(form in content for form in forms_of(secret))]


def forms_of(secret):
    escaped = json.dumps(secret)[1:-1]
    texts = {secret, escaped, json.dumps(escaped)[1:-1], json.dumps(secret, ensure_ascii=False)[1:-1], quote(secret, safe="")}
    return [text.encode("utf-8", "surrogatepass") for text in texts] + [secret.encode("utf-16-le")]


# ---------------------------------------------------------------- words

def different(name, expected, got):
    return [] if expected == got else [f"{name}: expected {short(expected)}, got {short(got)}"]


def few(counter):
    return ", ".join(str(key) for key in list(counter)[:3])


def short(value, size=220):
    text = ascii(value) if re.search(r"[\x00-\x1f\ud800-\udfff]", repr(value)) else repr(value)
    return text if len(text) <= size else f"{text[:size]}... ({len(text)} characters)"
