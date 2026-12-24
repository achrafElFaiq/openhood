"""The comparison is given wrong graphs on purpose: it must say what is wrong, and accept the right ones."""
import copy

from compare import compare, wrong_order_no

# route > (middle > leaf, leaf), (middle > leaf, leaf), broken
GRAPH = [("route", None), ("middle", 0), ("leaf", 1), ("leaf", 1), ("middle", 0), ("leaf", 4), ("leaf", 4), ("broken", 0)]


def right():
    truth = [{"request": "me", "n": n, "name": name, "parent": parent, "fails": name == "broken", "may_miss": False, "file": "app.py"}
             for n, (name, parent) in enumerate(GRAPH)]
    calls = [{"step": n, "parent_step": parent, "order_no": n + 1, "qualname": name, "file": "app.py", "error_no": 0 if name == "broken" else None,
              "input": [{"name": "caller", "value": "'me'" if parent is None else f"'me#{parent}'"}]} for n, (name, parent) in enumerate(GRAPH)]
    return truth, calls


def missing(truth, calls):
    del calls[3]


def missing_with_its_calls(truth, calls):
    del calls[4:7]


def extra(truth, calls):
    calls.append(calls[3] | {"step": 8, "order_no": 9})


def wrong_parent(truth, calls):
    calls[3]["parent_step"] = 0


def nobody_as_parent(truth, calls):
    calls[1]["parent_step"] = None


def other_call_of_the_same_function(truth, calls):
    calls[3]["parent_step"], calls[5]["parent_step"] = 4, 1


def parent_that_does_not_exist(truth, calls):
    calls[3]["parent_step"] = 77


def wrong_order(truth, calls):
    """`broken` is noted before the second `middle`, and not after."""
    new_place = {7: 4, 4: 5, 5: 6, 6: 7}
    for call in calls:
        call["step"] = new_place.get(call["step"], call["step"])
        call["parent_step"] = new_place.get(call["parent_step"], call["parent_step"])


def wrong_request(truth, calls):
    calls[3]["input"][0]["value"] = "'you#1'"


def call_of_another_request_added(truth, calls):
    calls.append(calls[3] | {"step": 8, "order_no": 9, "input": [{"name": "caller", "value": "'you#1'"}]})


def error_not_noted(truth, calls):
    calls[7]["error_no"] = None


def error_for_nothing(truth, calls):
    calls[2]["error_no"] = 1


def wrong_name(truth, calls):
    calls[2]["qualname"] = "other"


def wrong_file(truth, calls):
    calls[2]["file"] = "other.py"


def same_step_twice(truth, calls):
    calls[3]["step"] = 2


def empty_graph(truth, calls):
    calls.clear()


WRONG = {
    missing: "MISSING", missing_with_its_calls: "MISSING", extra: "EXTRA", wrong_parent: "WRONG CALLER", nobody_as_parent: "WRONG CALLER",
    other_call_of_the_same_function: "WRONG CALLER", parent_that_does_not_exist: "not in the request", wrong_order: "WRONG ORDER",
    wrong_request: "WRONG REQUEST", call_of_another_request_added: "WRONG REQUEST", error_not_noted: "WRONG ERROR", error_for_nothing: "WRONG ERROR",
    wrong_name: "MISSING", wrong_file: "MISSING", same_step_twice: "is given to 2 calls", empty_graph: "MISSING",
}


def checks():
    """(name of the test, its problems)"""
    for any_order in (False, True):
        how = "any_order" if any_order else "ordered"
        problems = compare("me", *right(), any_order=any_order)
        yield f"{how}/right_graph", [f"a right graph is refused: {problems}"] if problems else []
        for change, expected in WRONG.items():
            if any_order and change is wrong_order:
                continue
            truth, calls = right()
            change(truth, calls)
            said = compare("me", truth, copy.deepcopy(calls), any_order=any_order)
            yield f"{how}/{change.__name__}", [] if any(expected in problem for problem in said) else [f"expected {expected!r}, got {said}"]

    truth, calls = right()
    yield "wrong_dropped", [] if any("dropped" in problem for problem in compare("me", truth, calls, dropped=1)) else ["a wrong `dropped` is accepted"]
    yield "right_order_no", wrong_order_no(calls)
    calls[3]["order_no"] = calls[2]["order_no"]
    yield "same_order_no", [] if wrong_order_no(calls) else ["the same order_no twice is accepted"]
    yield "shared_order_no", wrong_order_no(calls, overlap=True)
    calls[3]["order_no"] = 0
    yield "order_no_of_the_caller", [] if wrong_order_no(calls, overlap=True) else ["an order_no lower than the caller's is accepted"]

    truth, calls = right()
    truth[7]["may_miss"] = True
    yield "accepted_absence_present", compare("me", truth, calls)
    del calls[7]
    yield "accepted_absence_absent", compare("me", truth, calls)
