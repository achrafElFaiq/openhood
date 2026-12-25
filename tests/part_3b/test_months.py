"""Story 9: the last 10,000 requests are kept, and the Map keeps what the older ones taught."""
from client import flood, get
from compare import different, id_problems, list_problems, structure_problems
from framework import Prepared, check, locked, test
from server import wait_for

KEPT, ACCEPTED, SENT, AT_ONCE = 10_000, 10_100, 10_600, 700
IN_ORDER = 1400  # the first ones are sent one by one: the oldest kept request is among them, and is known exactly


def usual(first, count):
    return [f"/usual/{n}" for n in range(first, first + count)]


def make(bench):
    """3 rare requests, then 10,600 usual ones, in groups that are saved before the next one."""
    server = bench.server("05_months").start()
    for _ in range(3):
        get(server.port, f"/rare/{server.port}")
    (bench.folder / "data" / "rare_port").write_text(str(server.port))
    ended = 3
    for first in range(0, SENT, AT_ONCE):
        group = usual(first, min(AT_ONCE, SENT - first))
        flood(server.port, group, connections=1 if first < IN_ORDER else 50)
        ended += len(group)
        server.dashboard.wait_for(min(ended, KEPT))
    server.stop()


MONTHS = Prepared(make)


def server_used_for_months(bench):
    MONTHS.copy_to(bench.folder)
    return bench.server("05_months").start()


def kept_problems(listed, sent_paths):
    """The most recent ones, all of them, and nothing older."""
    count = len(listed)
    problems = [] if count >= KEPT else [f"expected at least {KEPT} requests, got {count}"]
    return problems + list_problems(sent_paths[-count:], listed)


def grow(dashboard, port, sent, rounds=25):
    """10 more requests at a time, each group listed before the next: the number of requests kept is seen all along its way.
    Gives the largest one (a cleaning is due somewhere in 250 requests)."""
    largest = 0
    for _ in range(rounds):
        flood(port, new := usual(SENT + 1000 + len(sent), 10), 1)
        sent += new
        wait_for(lambda: set(new) <= {request["path"] for request in dashboard.state()["runs"]})
        largest = max(largest, dashboard.state()["total"])
    return [] if largest <= ACCEPTED else [f"expected at most {ACCEPTED} requests at any moment, got {largest}"]


@test()
def story_9_never_more_than_10100_are_kept(bench):
    server = server_used_for_months(bench)
    check(grow(server.dashboard, server.port, []))


@test(slow=True)
def story_9_the_last_10000_are_kept_and_an_id_is_never_used_twice(bench):
    server, sent = server_used_for_months(bench), usual(0, SENT)
    before = server.dashboard.requests()
    check(kept_problems(before, sent))
    for new in usual(SENT, 300), usual(SENT + 300, 1):
        flood(server.port, new)
        sent += new
        wait_for(lambda: new[-1] in {request["path"] for request in server.dashboard.state()["runs"]})
        listed = server.dashboard.requests()
        ids = [request["id"] for request in listed if request["path"] in new]
        check(kept_problems(listed, sent), [] if min(ids) > before[0]["id"] else [f"expected new ids above {before[0]['id']}, got {min(ids)}"])
        before = listed
        server.stop()  # older ones may be deleted at the next start
        server.start()
    check(*[structure_problems(server.dashboard.saved(request["id"])) for request in server.dashboard.requests()[::200]])


@test()
def story_9_the_map_keeps_what_was_learned(bench):
    server = server_used_for_months(bench)
    port = int((server.data / "rare_port").read_text())
    known = server.dashboard.ask("/api/known")
    functions = {function["qualname"]: function for function in known["functions"]}
    check(different("rare requests in the list", 0, sum(request["route"] == "/rare/{port}" for request in server.dashboard.requests())),
          different("routes", {"/rare/{port}", "/usual/{n}"}, {route["path"] for route in known["routes"]}),
          different("functions", {"rare", "rare_service", "rare_failure", "usual"}, set(functions)))
    check(different("outside calls of rare_service", [port], [call["port"] for call in functions["rare_service"]["external"]]),
          different("errors of rare_failure", ["Rare"], [error["exception"].split(".")[-1] for error in functions["rare_failure"]["errors"]]))


@test()
def story_4_more_than_10000_requests_waiting(bench):
    """The file is locked while they come: only the ones above 10,000 may be lost, and they are counted."""
    server = bench.server("05_months").start()
    get(server.port, "/usual/0")
    server.dashboard.wait_for(1)
    with locked(server.data):
        replies = flood(server.port, usual(1, 10_300))
    listed, state = server.dashboard.wait_for(10_301), server.dashboard.state()
    check(different("number of answers", 10_300, len(replies)), different("listed + lost", 10_301, len(listed) + state["lost"]),
          [] if state["lost"] <= 301 else [f"expected at most 301 lost (10,000 may wait), got {state['lost']}"], id_problems(listed))
