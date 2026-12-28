"""Compares the graph told by the app with the graph shown by OpenHood. Gives a list of differences, in plain words."""
import re
from collections import Counter

NOTED = 5000  # the first calls of a request, the others are only counted
CALLER = re.compile(r"'([\w.-]+?)(?:#(\d+)\??)?'")


def compare(name, truth, calls, dropped=0, any_order=False):
    """truth: the lines of library/truth.py for this request; calls: the ones of /api/saved.

    any_order: several threads run at the same time, so nobody knows which one starts first."""
    ran = [line for line in truth if "name" in line]
    calls = sorted(calls, key=lambda call: call["step"])
    problems = numbering(calls) + of_another_request(name, calls)
    calls = without_accepted(ran, calls)
    ran = [line for line in ran if not line["may_miss"]]
    if dropped != max(0, len(ran) - NOTED):
        problems.append(f"dropped: expected {max(0, len(ran) - NOTED)}, got {dropped}")
    if any_order and len(ran) > NOTED:  # which ones are kept is not known: only what is sure is compared
        return problems + ([f"expected {NOTED} calls, got {len(calls)}"] if len(calls) != NOTED else []) + wrong_callers(name, ran, calls)
    ran = ran[:NOTED]
    different = missing_and_extra(ran, calls)
    problems += different + wrong_callers(name, ran, calls)
    if not different:
        problems += wrong_errors(ran, calls)
        if not any_order:
            problems += wrong_order(ran, calls)
    return problems


def numbering(calls):
    """Each call has its own step, and a caller that is in the request."""
    steps = Counter(call["step"] for call in calls)
    problems = [f"step {step} is given to {times} calls" for step, times in steps.items() if times > 1]
    return problems + [f"{call['qualname']} (step {call['step']}) has a caller that is not in the request: step {call['parent_step']}"
                       for call in calls if call["parent_step"] is not None and call["parent_step"] not in steps]


def wrong_order_no(calls, overlap=False):
    """`order_no` is greater than the caller's, and grows in the order the calls started when nothing overlaps."""
    calls = sorted(calls, key=lambda call: call["step"])
    number = {call["step"]: call["order_no"] for call in calls}
    for call in calls:
        if call["parent_step"] is not None and call["order_no"] <= number[call["parent_step"]]:
            return [f"{call['qualname']} (step {call['step']}): expected an order_no greater than its caller's {number[call['parent_step']]}, got {call['order_no']}"]
    if overlap:
        return []
    for before, after in zip(calls, calls[1:]):
        if not before["order_no"] < after["order_no"]:
            return [f"{after['qualname']} (step {after['step']}) started after {before['qualname']} (step {before['step']}): "
                    f"expected a greater order_no, got {before['order_no']} then {after['order_no']}"]
    return []


def said_caller(call):
    """(request, number) of the `caller` argument shown in the input of a call, or None."""
    for argument in call["input"] or []:
        if argument["name"] == "caller" and (found := CALLER.fullmatch(argument["value"] or "")):
            return found[1], int(found[2]) if found[2] else None
    return None


def of_another_request(name, calls):
    return [f"WRONG REQUEST: {call['qualname']} was called for {said[0]}, not for {name}"
            for call in calls if (said := said_caller(call)) and said[0] != name]


def without_accepted(ran, calls):
    """Take away the calls that the spec lets be absent, when they are there."""
    calls = list(calls)
    for line in ran:
        if line["may_miss"]:
            found = next((c for c in calls if c["qualname"] == line["name"] and said_caller(c) == (line["request"], line["parent"])), None)
            if found:
                calls.remove(found)
    return calls


def missing_and_extra(ran, calls):
    """Compare the ways that lead to each call, such as `route > middle > leaf`, and how many times each one is there."""
    ways = Ways()
    expected = ways.count((line["n"], line["parent"], line["name"], line["file"]) for line in ran)
    got = ways.count((call["step"], call["parent_step"], call["qualname"], call["file"]) for call in calls)
    missing, extra = expected - got, got - expected
    problems = []
    for way in list(missing):  # the same function at another place: its caller is wrong
        for other in list(extra):
            if ways.names[way][1] == ways.names[other][1] and missing[way] > 0 and extra[other] > 0:
                times = min(missing[way], extra[other])
                problems.append(f"WRONG CALLER{of(times)}: expected {ways.text(way)}, got {ways.text(other)}")
                missing[way] -= times
                extra[other] -= times
    problems += [f"MISSING{of(times)}: {ways.text(way)}" for way, times in missing.items() if times > 0]
    return problems + [f"EXTRA{of(times)}: {ways.text(way)}" for way, times in extra.items() if times > 0]


def of(times):
    return f" ({times} times)" if times > 1 else ""


class Ways:
    """Gives a number to each way, so that very deep graphs stay cheap to compare."""

    def __init__(self):
        self.numbers, self.names = {}, {}

    def count(self, calls):
        way_of, counted = {None: None}, Counter()
        for number, parent, name, file in calls:
            way = (way_of.get(parent, "unknown"), f"{name} in {file}" if file != "app.py" else name)
            way_of[number] = self.numbers.setdefault(way, len(self.numbers))
            self.names[way_of[number]] = way
            counted[way_of[number]] += 1
        return counted

    def text(self, way):
        names = []
        while way in self.names:
            way, name = self.names[way]
            names.append(name)
        names = names[::-1] if len(names) < 8 else [*names[:-4:-1], "...", *names[3::-1]]
        return " > ".join(names if way is None else ["(unknown)", *names])


def wrong_callers(name, ran, calls):
    """Two calls of the same function are not the same call: check the exact one, when the input tells it."""
    names = {line["n"]: line["name"] for line in ran}
    by_step = {call["step"]: call for call in calls}
    step_of, problems = {}, []
    for call in calls:
        said = said_caller(call)
        if not said or said[0] != name:
            continue
        number, parent = said[1], call["parent_step"]
        if parent is None or number is None:
            if (parent is None) != (number is None):
                problems.append(f"WRONG CALLER: {call['qualname']} says it was called by {names.get(number, 'nobody')}, shown under {by_step[parent]['qualname'] if parent in by_step else 'nobody'}")
        elif step_of.setdefault(number, parent) != parent:
            problems.append(f"WRONG CALLER: calls of {names.get(number)} number {number} are shown under two different calls: steps {step_of[number]} and {parent}")
    if len(set(step_of.values())) != len(step_of):
        problems.append("WRONG CALLER: the calls made by two different calls are shown under the same one")
    return problems[:5]


def wrong_order(ran, calls):
    """Same calls: now the exact place of each one."""
    place_of_line = {line["n"]: place for place, line in enumerate(ran)}
    place_of_step = {call["step"]: place for place, call in enumerate(calls)}
    for place, (line, call) in enumerate(zip(ran, calls)):
        if line["name"] != call["qualname"]:
            return [f"WRONG ORDER: call {place} is {line['name']}, got {call['qualname']}"]
        if place_of_line.get(line["parent"]) != place_of_step.get(call["parent_step"]):
            return [f"WRONG CALLER: call {place}, {line['name']}, comes from call {place_of_line.get(line['parent'])}, got call {place_of_step.get(call['parent_step'])}"]
    return []


def wrong_errors(ran, calls):
    """How many calls of each function ended with an exception."""
    not_said = {line["name"] for line in ran if line["fails"] is None}
    expected = Counter(line["name"] for line in ran if line["fails"])
    got = Counter(call["qualname"] for call in calls if call["error_no"] is not None)
    return [f"WRONG ERROR: an exception came out of {name} {expected[name]} times, got {got[name]} calls with an error_no"
            for name in sorted((expected | got).keys() - not_said) if expected[name] != got[name]]
