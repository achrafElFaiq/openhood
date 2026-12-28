"""Runs the tests of the recorder: python run.py [--set NAME] [--only TEXT] [--loop uvloop] [--list]

Exit code: 0 all green, 1 something is red, 2 a test could not run."""
import argparse
import json
import sys
import tempfile
import threading
import time
import traceback
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path[:0] = [str(HERE), str(HERE / "library")]
import checker  # noqa: E402
import combinations  # noqa: E402
import secret_values  # noqa: E402
from client import get, talk  # noqa: E402
from compare import compare, wrong_order_no  # noqa: E402
from server import Server, wait_until  # noqa: E402
from tests import CASES, OVERLAP, SHOWN, STILL_SHOWN, case_of  # noqa: E402

PROJECTS = HERE / "projects"
SETS = {
    "graph": "one request at a time: the whole graph",
    "order": "one request at a time: order_no",
    "many": "all the routes of a project at the same time, several times each",
    "values": "what is shown of the inputs and outputs",
    "unchanged": "the same app without and with OpenHood",
    "freed": "objects are destroyed once the request is saved",
    "secrets": "secrets are nowhere in what the dashboard answers",
    "workers": "workers started by one request, that work for others",
    "combinations": "caller x start x callee x end",
    "checker": "the comparison itself sees wrong graphs",
}
SERVERS, COPIES, AT_ONCE = 5, 6, 40


class Tests:
    """The tests to run, and what they gave. A test that is not chosen is not checked."""

    def __init__(self, chosen_set=None, only="", listing=False):
        self.chosen_set, self.only, self.listing = chosen_set, only, listing
        self.results, self.lock = {}, threading.Lock()

    def wants(self, *names):
        return any(self.chosen_set in (None, name.split("/")[0]) and self.only in name for name in names)

    def add(self, name, check):
        """Run `check`, now, if this test is chosen: it gives (list of problems, number of calls compared)."""
        if not self.wants(name):
            return
        problems, calls = ([], 0) if self.listing else check()
        with self.lock:
            assert name not in self.results, f"two tests are named {name}"
            self.results[name] = problems, calls
            if self.listing:
                print(name)
            else:
                print("ok  " if not problems else "RED ", name, flush=True)
                for problem in problems[:6]:
                    print("       ", problem[:600], flush=True)


def send(server, address, name, case):
    if case.messages is not None:
        return talk(server.port, f"{address}/{name}", case.messages)
    secrets = {"LONG": secret_values.LONG, "BEARER": secret_values.BEARER, "NAME": name}

    def fill(text):
        for word, value in secrets.items():
            text = text.replace(word, value)
        return text
    body = fill(case.body.decode()).encode() if case.body else None
    return get(server.port, f"{address}/{name}{fill(case.query)}", case.method, body, {k: fill(v) for k, v in case.headers.items()})


def name_for(address, end):
    return address.strip("/").replace("/", ".") + f"-{end}"


def check_graph(server, address, name, case, calls_expected):
    """The graph shown for one request, against what its functions said."""
    text = server.saved(f"{address}/{name}")
    if text is None:
        return [f"NOT LISTED: the request {address}/{name}"], 0
    saved = json.loads(text)
    truth = server.truth(name)
    ran = [line for line in truth if "name" in line and not line["may_miss"]]
    problems = [] if len(ran) == calls_expected else [f"the app said {len(ran)} calls, its author expected {calls_expected}: a function ran more or less than it must"]
    return problems + compare(name, truth, saved["calls"], saved["run"]["dropped"], case.any_order), len(ran)


def requests_of(address, name, case):
    """The request itself, and the ones it causes: (address, name, calls)."""
    return [(address, name, case.calls), *(("/inner", name + end, calls) for end, calls in case.others.items())]


def project_tests(tests, project):
    cases = {address: case_of(value) for address, value in CASES[project].items()}
    label = {address: f"{project}{address}" for address in cases}
    if tests.listing:
        answers = {}
        project_checks(tests, project, cases, label, None, answers)
        return unchanged_checks(tests, project, cases, label, answers, None)
    kinds = ("graph", "order", "many", "values", "unchanged", "freed", "secrets")
    if not any(tests.wants(f"{kind}/{name}") for kind in kinds for name in [*label.values(), project]):
        return None
    answers = {}
    with Server(PROJECTS / project) as server:
        for address, case in cases.items():
            if tests.wants(*(f"{kind}/{label[address]}" for kind in kinds)):
                answers[address] = one_request(server, address, case)
        project_checks(tests, project, cases, label, server, answers)
        kept = {address: (answer, server.truth(name_for(address, 1))) for address, answer in answers.items()}
    unchanged_checks(tests, project, cases, label, answers, kept)


def one_request(server, address, case):
    name = name_for(address, 1)
    answer = send(server, address, name, case)
    server.saved(f"{address}/{name}")  # wait for it: the next request starts when this one is over
    return answer


def project_checks(tests, project, cases, label, server, answers):
    for address, case in cases.items():
        name = name_for(address, 1)

        def graph():
            found = [check_graph(server, a, n, case, calls) for a, n, calls in requests_of(address, name, case)]
            answer = answers[address]
            wrong = [] if answer.status == case.status else [f"the app answered {answer.status} instead of {case.status}: {answer.body[:200]}"]
            return wrong + [p for problems, _ in found for p in problems], sum(calls for _, calls in found)

        def order():
            text = server.saved(f"{address}/{name}")
            calls = json.loads(text)["calls"] if text else []
            return wrong_order_no(calls, address in OVERLAP.get(project, ())) if text else ["NOT LISTED"], len(calls)

        if not case.listed:
            tests.add(f"graph/{label[address]}", lambda: ([] if server.saved(f"{address}/{name}") is None else ["LISTED: it matches no route"], 0))
        elif case.graph:
            tests.add(f"graph/{label[address]}", graph)
            tests.add(f"order/{label[address]}", order)
        if project == "26_secrets":
            tests.add(f"secrets/{label[address]}", lambda: check_secrets(server, address, name))
        if project == "25_objects_are_freed" and address != "/del_of_a_variable":
            tests.add(f"freed/{label[address]}", lambda: check_freed(server, name))
    if project == "24_values":
        for address, function, part, there, absent in SHOWN:
            tests.add(f"values{address}/{part}_of_{function}", lambda: check_shown(server, address, function, part, there, absent))
    # with many calls, one of each is enough
    if project not in ("19_many_calls", "24_values", "25_objects_are_freed", "26_secrets", "27_what_the_app_sees"):
        tests.add(f"many/{project}", lambda: many_requests(server, {a: c for a, c in cases.items() if c.many}, COPIES))
    if project == "19_many_calls":
        tests.add(f"many/{project}", lambda: many_requests(server, cases, 1))


def many_requests(server, cases, copies):
    """Every route, several times, at the same time. Each request has its own name, given to every function."""
    asked = [(address, name_for(address, f"many-{copy}"), case) for copy in range(copies) for address, case in cases.items()]
    with ThreadPoolExecutor(AT_ONCE) as visitors:
        list(visitors.map(lambda one: send(server, *one), asked))
    problems, total = [], 0
    for address, name, case in asked:
        for a, n, calls in requests_of(address, name, case):
            found, compared = check_graph(server, a, n, case, calls)
            problems += [f"{a}/{n}: {problem}" for problem in found]
            total += compared
    return problems, total


def check_shown(server, address, function, part, there, absent):
    saved = json.loads(server.saved(f"{address}/{name_for(address, 1)}"))
    call = next((call for call in saved["calls"] if call["qualname"] == function), None)
    if call is None:
        return [f"MISSING: {function}"], 1
    if part == "names":
        shown = sorted(argument["name"] for argument in call["input"])
        return ([] if shown == there else [f"names of the arguments of {function}: expected {there}, got {shown}"]), 1
    if there is None:
        return ([] if call[part] is None else [f"{part} of {function}: expected nothing, got {call[part]}"]), 1
    shown = json.dumps(call[part], ensure_ascii=False)
    problems = [f"{part} of {function}: expected {text!r} in it, got {shown[:300]}" for text in there if text not in shown]
    return problems + [f"{part} of {function}: {text!r} came later, but it is in {shown[:300]}" for text in absent if text in shown], 1


def check_freed(server, name):
    """Without OpenHood, all of them are destroyed before the answer is received or just after."""
    expected = {"arguments_and_results-1": 1, "errors-1": 2, "generators-1": 2, "tasks_and_threads-1": 4, "unhandled-1": 1}[name]

    def freed():
        return [line["freed"] for line in server.truth(name) if "freed" in line]
    wait_until(lambda: len(freed()) == expected, 5)
    return ([] if len(freed()) == expected else [f"KEPT ALIVE after the request was saved: expected {expected} objects destroyed, got {freed()}"]), expected


def all_texts(value):
    if isinstance(value, dict):
        for key, inside in value.items():
            yield key
            yield from all_texts(inside)
    elif isinstance(value, list):
        for inside in value:
            yield from all_texts(inside)
    elif isinstance(value, str):
        yield value


def check_secrets(server, address, name):
    path = f"{address}/{name}"
    text = server.saved(path)
    if text is None:
        return ["NOT LISTED"], 0
    saved = json.loads(text)
    if address == "/ordinary_values":
        return check_ordinary_values(saved), len(saved["calls"])
    listed = [run for run in json.loads(server.read(f"/api/runs?before={saved['run']['id'] + 1}"))["runs"] if run["path"] == path]
    problems = [] if listed else ["the request is not in the list"]
    for place, answer in (("saved", saved), ("list", listed)):
        for part, inside in (answer.items() if isinstance(answer, dict) else [("runs", answer)]):
            leaked = {shown for text in all_texts(inside) for shown in leaks(text)}
            problems += [f"SECRET in /api/{place}, {part}: {shown}" for shown in sorted(leaked)[:3]]
    return problems, len(saved["calls"])


def leaks(text, size=10):
    """The pieces of a secret found in a text, whole or cut: `size` characters in a row are enough."""
    for title, secret in (("LONG", secret_values.LONG), ("WITH_QUOTES", "wN3é6"), ("WITH_QUOTES", "Zq7v'X2"), ("WITH_QUOTES", "Zq7v\\'X2"),
                          ("BEARER", secret_values.BEARER[7:]), ("KEY", secret_values.KEY[3:]), ("JWT", secret_values.JWT.split(".")[1]),
                          ("JWT", secret_values.JWT.split(".")[2]), ("ADDRESS", secret_values.IN_THE_ADDRESS)):
        size_here = min(size, len(secret))
        for start in range(len(secret) - size_here + 1):
            piece = secret[start:start + size_here]
            if piece in text:
                around = text.index(piece)
                yield f"{title} in {text[max(0, around - 40):around + 40]!r}"
                break


def check_ordinary_values(saved):
    problems = []
    for value, login, echo in zip(STILL_SHOWN, saved["calls"][1::2], saved["calls"][2::2]):
        password, text = login["input"][1]["value"], echo["input"][1]["value"]
        if value in password:
            problems.append(f"password={value} is shown: {password}")
        if value not in text:
            problems.append(f"text={value} must be shown, it is hidden under the name password only: got {text}")
    return problems


def unchanged_checks(tests, project, cases, label, answers, kept):
    """The same requests to the same app without OpenHood."""
    chosen = [address for address in cases if tests.wants(f"unchanged/{label[address]}")]
    if tests.listing:
        return [tests.add(f"unchanged/{label[address]}", None) for address in chosen]
    if not chosen:
        return None
    with Server(PROJECTS / project, with_openhood=False) as plain:
        for address in chosen:
            case, name = cases[address], name_for(address, 1)
            answer = send(plain, address, name, case)
            with_it, truth = kept[address]
            expected = lines_to_compare(truth, case)
            wait_until(lambda: lines_to_compare(plain.truth(name), case) == expected, 3)  # what runs after the answer
            tests.add(f"unchanged/{label[address]}", lambda: (differences(answer, with_it, plain, case, lines_to_compare(plain.truth(name), case), expected), len(expected)))


def lines_to_compare(truth, case):
    lines = [("did " + line["did"]) if "did" in line else f"{line['name']} called by {line['parent']}"
             for line in truth if "freed" not in line and not line.get("may_miss")]
    return sorted(line.partition(" called by")[0] for line in lines) if case.any_order else lines


def differences(without, with_it, plain, case, order_without, order_with):
    problems = []
    if case.is_a_depth:
        depth, depth_with_it = json.loads(without.body)[0], json.loads(with_it.body)[0]
        if not depth - 1 <= depth_with_it <= depth:
            problems.append(f"RECURSION: stops at {depth_with_it} instead of {depth}")
    elif (without.status, without.headers, without.body) != (with_it.status, with_it.headers, with_it.body) and not case.any_order:
        same = str(plain.port).encode()
        if (without.status, without.body.replace(same, b"")) != (with_it.status, with_it.body):
            problems.append(f"ANSWER: without OpenHood {without.status} {without.body[:200]}, with it {with_it.status} {with_it.body[:200]}")
        elif without.headers != with_it.headers:
            problems.append(f"HEADERS: without OpenHood {without.headers}, with it {with_it.headers}")
    if order_without != order_with:
        place = next((i for i, (a, b) in enumerate(zip(order_without, order_with)) if a != b), min(len(order_without), len(order_with)))
        problems.append(f"ORDER: action {place} is {order_without[place:place + 1]} without OpenHood, {order_with[place:place + 1]} with it")
    return problems


# Workers started by one request

WORKER_KINDS = {
    # address: (calls told by the request that starts the worker, any order)
    "/tasks/direct/1": (4, False), "/tasks/task/1": (5, False), "/tasks/thread/1": (5, False),
    "/tasks/direct/3": (6, False), "/tasks/thread/3": (7, True), "/threads/direct/1": (4, False), "/threads/thread/1": (5, False),
    "/threads/direct/3": (6, True), "/threads/thread/3": (7, True),
}


def worker_tests(tests):
    project = PROJECTS / "22_workers_started_by_a_request"
    names = [f"workers{a}" for a in WORKER_KINDS] + [f"workers/holds_a_{k}" for k in ("task/direct", "task/task", "task/thread", "thread/direct", "thread/thread")]
    names.append("workers/computed_once")
    if tests.listing:
        return [tests.add(name, None) for name in names]
    if not tests.wants(*names):
        return None
    with Server(project) as server:
        for address, (calls, any_order) in WORKER_KINDS.items():
            tests.add(f"workers{address}", lambda: served_by_the_first(server, address, calls, any_order))
        for name in names[len(WORKER_KINDS):-1]:
            tests.add(name, lambda: first_still_open(server, name.removeprefix("workers"), 7 if name.endswith("/task") or name.endswith("/thread") else 6, 1))
        tests.add("workers/computed_once", lambda: first_still_open(server, "/computed_once", 5, 2))


def served_by_the_first(server, address, calls, any_order):
    """One request starts the worker, a second comes after it, then ten at once."""
    first = case_of(calls)
    first.any_order = any_order
    names = [name_for(address, number) for number in range(12)]
    for name in names[:2]:
        get(server.port, f"{address}/{name}")
        server.saved(f"{address}/{name}")
    with ThreadPoolExecutor(10) as visitors:
        list(visitors.map(lambda name: get(server.port, f"{address}/{name}"), names[2:]))
    return together(server, address, [(names[0], first), *((name, case_of(1)) for name in names[1:])])


def first_still_open(server, address, calls, calls_of_the_second):
    """The first request is still open when its worker works for the second one."""
    first, second = name_for(address, "first"), name_for(address, "second")
    with ThreadPoolExecutor(1) as visitor:
        answer = visitor.submit(get, server.port, f"{address}/{first}")
        wait_until(lambda: any(line.get("name") == "leaf" for line in server.truth(first)))
        get(server.port, f"{address}/{second}")
        answer.result()
    return together(server, address, [(first, case_of(calls)), (second, case_of(calls_of_the_second))])


def together(server, address, asked):
    problems, total = [], 0
    for name, case in asked:
        found, compared = check_graph(server, address, name, case, case.calls)
        problems += [f"{name}: {problem}" for problem in found]
        total += compared
    return problems, total


# Combinations

def combination_tests(tests, part, parts):
    """One test for each kind of caller and way of starting. The app is written in a temporary folder."""
    groups = {}
    for number, ((caller, start, callee, end), _) in enumerate(combinations.combinations()):
        groups.setdefault(f"combinations/{caller}/{start}", []).append((number, f"{callee} {end}"))
    groups = dict(list(groups.items())[part::parts])
    if tests.listing:
        return [tests.add(name, None) for name in groups]
    groups = {name: members for name, members in groups.items() if tests.wants(name)}
    if not groups:
        return None
    with tempfile.TemporaryDirectory(prefix="part_3a_combinations_") as folder:
        Path(folder, "app.py").write_text(combinations.write_app())
        with Server(folder) as server:
            for name, members in groups.items():
                tests.add(name, lambda: check_combinations(server, members))


def check_combinations(server, members):
    with ThreadPoolExecutor(8) as visitors:
        answers = list(visitors.map(lambda member: get(server.port, f"/combination/{member[0]}/c{member[0]}"), members))
    problems, total = [], 0
    for (number, words), answer in zip(members, answers):
        name = f"c{number}"
        said = len([line for line in server.truth(name) if "name" in line])
        found, compared = check_graph(server, f"/combination/{number}", name, case_of(said), max(said, 4))  # the route, run_N, the caller, the callee
        if answer.status != 200:
            found.insert(0, f"the app answered {answer.status}")
        problems += [f"{words}: {problem}" for problem in found]
        total += compared
    return problems, total


def checker_tests(tests):
    for name, problems in checker.checks():
        tests.add(f"checker/{name}", lambda: (problems, 1))


def main():
    options = argparse.ArgumentParser(description=__doc__)
    options.add_argument("--set", choices=SETS, help="; ".join(f"{name}: {what}" for name, what in SETS.items()))
    options.add_argument("--only", default="", help="only the tests with this text in their name")
    options.add_argument("--loop", choices=("asyncio", "uvloop"), default="asyncio", help="the event loop of uvicorn")
    options.add_argument("--list", action="store_true", help="print the names of the tests")
    options = options.parse_args()
    Server.loop = options.loop
    tests, begin, broken = Tests(options.set, options.only, options.list), time.monotonic(), []
    slow_first = sorted(CASES, key=lambda project: project not in ("19_many_calls", "24_values", "26_secrets"))
    work = [(combination_tests, part, 3) for part in range(3)] + [(project_tests, project) for project in slow_first] + [(worker_tests,), (checker_tests,)]
    with ThreadPoolExecutor(1 if options.list else SERVERS) as pool:
        running = {pool.submit(function, tests, *arguments): arguments or function.__name__ for function, *arguments in work}
        for future in as_completed(running):
            if future.exception():
                broken.append(running[future])
                print("COULD NOT RUN", running[future], *traceback.format_exception(future.exception()), flush=True)
    if options.list:
        return 0
    if not tests.results:
        print("no test has this name")
        return 2
    red = sorted(name for name, (problems, _) in tests.results.items() if problems)
    by_set = Counter(name.split("/")[0] for name in tests.results)
    red_by_set = Counter(name.split("/")[0] for name in red)
    print("\n" + "\n".join(f"{name:13} {by_set[name]:4} tests, {red_by_set[name]} red" for name in SETS if by_set[name]))
    print(f"\n{len(tests.results)} tests, {sum(calls for _, calls in tests.results.values())} calls checked, {len(red)} red, {time.monotonic() - begin:.0f} s")
    return 2 if broken else 1 if red else 0


if __name__ == "__main__":
    sys.exit(main())
