"""Story 4: thousands of requests at once."""
import threading

import rush
from client import flood
from compare import different, id_problems, list_problems
from framework import check, test
from server import wait_for


def rush_of(bench, sent, connections=50):
    server = bench.server("02_rush").start()
    replies = flood(server.port, sent, connections)
    check(different("number of answers", len(sent), len(replies)), rush.answer_problems(replies))
    return server, replies


@test()
def story_4_3000_requests_of_2_functions(bench):
    sent = rush.paths("few", 3000)
    server, _ = rush_of(bench, sent)
    check(rush.saved_problems(server.dashboard, sent))


@test()
def story_4_2000_requests_of_25_functions(bench):
    sent = rush.paths("some", 2000)
    server, _ = rush_of(bench, sent)
    check(rush.saved_problems(server.dashboard, sent))


@test(slow=True)
def story_4_60_requests_of_1000_functions(bench):
    sent = rush.paths("many", 60)
    server, _ = rush_of(bench, sent, connections=20)
    check(rush.saved_problems(server.dashboard, sent, sample=60))


@test()
def story_4_all_sizes_together(bench):
    sent = [path for trio in zip(rush.paths("few", 40), rush.paths("some", 40), rush.paths("many", 40)) for path in trio]
    server, _ = rush_of(bench, sent)
    check(rush.saved_problems(server.dashboard, sent, sample=120))


@test(slow=True)
def story_4_rushes_of_700_requests_one_after_the_other(bench):
    server, sent = bench.server("02_rush").start(), []
    for first in range(0, 2800, 700):
        new = rush.paths("some", 700, first)
        flood(server.port, new)
        sent += new
        check(rush.saved_problems(server.dashboard, sent, sample=30))


@test()
def story_4_listed_and_lost_are_the_requests_sent(bench):
    sent = rush.paths("few", 4000)
    server, _ = rush_of(bench, sent)
    listed, state = server.dashboard.wait_for(4000), server.dashboard.state()
    check(different("listed + lost", 4000, len(listed) + state["lost"]), different("total", len(listed), state["total"]), id_problems(listed))


@test()
def story_4_the_order_is_the_one_of_the_ends(bench):
    """Sent one after the other, so that their order is known."""
    server, sent = bench.server("02_rush").start(), rush.paths("some", 700)
    flood(server.port, sent, connections=1)
    check(different("order", sent[::-1], [request["path"] for request in server.dashboard.wait_for(700)]))


@test()
def story_4_what_is_read_during_a_rush_is_whole(bench):
    server = bench.server("02_rush").start()
    sent, problems = rush.paths("some", 900), []
    rushing = threading.Thread(target=flood, args=(server.port, sent, 10))
    rushing.start()
    while rushing.is_alive():
        listed = server.dashboard.requests()
        problems += id_problems(listed) + rush.whole_problems(server.dashboard, listed[:20])
    rushing.join()
    check(problems, list_problems(sent, server.dashboard.wait_for(900)))


@test()
def story_13_a_bad_request_does_not_prevent_the_others(bench):
    from client import get
    server = bench.server("07_strange").start()
    good = [f"/normal/{n}" for n in range(100)]
    bad = ["/error/surrogate", "/refuse/600", "/value/endless_integer", "/error/speechless"]
    flood(server.port, good[:50])
    for path in bad:
        get(server.port, path)
    flood(server.port, good[50:])
    wait_for(lambda: server.dashboard.state()["total"] + server.dashboard.state()["lost"] >= 104)
    listed = server.dashboard.requests()
    check(list_problems(good, [request for request in listed if request["path"] in good]))
