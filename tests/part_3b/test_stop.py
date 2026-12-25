"""Story 5: what waits at a stop is written, or counted and said in the terminal when the machine is too slow for that."""
import re
import signal

import rush
from client import Flood, flood, get
from compare import copy_problems, different, list_problems
from framework import check, locked, test
from server import wait_for
from trouble import next_start_problems, stop, whole


def stop_just_after_one_request(bench, number):
    server = bench.server("02_rush").start()
    get(server.port, "/some/1")
    server.stop(number)
    check(rush.saved_problems(server.start().dashboard, ["/some/1"]))


@test()
def story_5_sigterm_just_after_a_request(bench):
    stop_just_after_one_request(bench, signal.SIGTERM)


@test()
def story_5_sigint_just_after_a_request(bench):
    stop_just_after_one_request(bench, signal.SIGINT)


def stop_just_after_a_rush(bench, sent, connections=50):
    server = bench.server("02_rush").start()
    flood(server.port, sent, connections)
    stopped = stop(server)
    check(next_start_problems(server, sent, "/few/999999", stopped), whole(server))
    return server


@test()
def story_5_stop_with_700_requests_waiting(bench):
    stop_just_after_a_rush(bench, rush.paths("some", 700))


@test(slow=True)
def story_5_stop_with_3000_requests_waiting(bench):
    stop_just_after_a_rush(bench, rush.paths("few", 3000))


@test(slow=True)
def story_5_stop_with_60_very_large_requests_waiting(bench):
    stop_just_after_a_rush(bench, rush.paths("many", 60), connections=20)


@test()
def story_5_stop_during_a_steady_stream(bench):
    server = bench.server("02_rush").start()
    stream = Flood(server.port, "/some")
    wait_for(lambda: len(stream.replies) >= 300)
    said, lines = stop(server)
    answered = [reply.path for reply in stream.end()]
    get(server.start().port, "/few/999999")
    wait_for(lambda: any(request["path"] == "/few/999999" for request in server.dashboard.state()["runs"]))
    listed = server.dashboard.requests()
    missing = set(answered) - {request["path"] for request in listed}
    # requests whose answer the client did not get may be listed, or counted, too
    check([] if len(missing) <= said else [f"expected the terminal to say that {len(missing)} requests are missing, got {lines}"],
          list_problems({request["path"] for request in listed}, listed),
          different("requests that nobody sent", set(), {request["path"] for request in listed} - {"/few/999999", *stream.sent}),
          rush.whole_problems(server.dashboard, listed, sample=50))


@test()
def story_5_two_restarts_in_a_row_repeat_nothing(bench):
    server = stop_just_after_a_rush(bench, rush.paths("some", 300))
    before = server.dashboard.everything()
    for _ in range(2):
        server.stop()
        server.start()
    check(copy_problems(before, server.dashboard.everything()))


@test(slow=True)
def story_5_what_the_stop_could_not_write_is_counted_and_said(bench):
    """The file is locked by another program from before the requests until after the stop.
    The words are free: the numbers in the lines of [openhood] must add up to the requests that the next start does not list
    (a line without a number speaks of one request)."""
    server = bench.server("02_rush").start()
    get(server.port, "/some/0")
    server.dashboard.wait_for(1)
    sent = rush.paths("some", 300, 1)
    with locked(server.data):
        flood(server.port, sent)
        server.stop()
    said = [line for line in server.output().splitlines() if "[openhood]" in line and "http://" not in line]
    server.start()
    get(server.port, "/few/0")  # once it is listed, what the start had to write is written too
    wait_for(lambda: any(request["path"] == "/few/0" for request in server.dashboard.state()["runs"]))
    listed = [request for request in server.dashboard.requests() if request["path"] != "/few/0"]
    missing = 301 - len(listed)
    counted = sum(int((re.findall(r"\d+", line.replace(",", "")) or [0])[0]) for line in said)
    check([] if counted == missing else [f"expected the terminal to say that {missing} requests were not saved, got {said}"],
          list_problems(["/some/0"], [request for request in listed if request["path"] == "/some/0"]),
          list_problems({request["path"] for request in listed}, listed), rush.whole_problems(server.dashboard, listed))
