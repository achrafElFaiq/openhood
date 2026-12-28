"""Story 6: kill -9 at any moment. The next start works, nothing is partial or twice, and what was listed before the kill is there."""
import time

import rush
from client import Flood, flood, get
from compare import id_problems, list_problems
from framework import check, damage_problems, test
from server import happens, wait_for


def after_kill_problems(bench, server, needed, possible=None):
    """`needed` must be there; what else is listed must be in `possible` (requests that were sent)."""
    damage = damage_problems(bench.folder, server.data)
    listed = server.start().dashboard.wait_for(len(needed))
    kept = [request for request in listed if request["path"] in set(needed)]
    unknown = {request["path"] for request in listed} - set(needed) - set(possible or needed)
    twice = len(listed) - len({request["path"] for request in listed})
    return damage + list_problems(needed, kept) + id_problems(listed) + rush.whole_problems(server.dashboard, listed, sample=60) \
        + ([f"expected only requests that were sent, got {sorted(unknown)[:5]}"] if unknown else []) \
        + ([f"expected each request once, got {twice} twice"] if twice else [])


def new_request_problems(server):
    """After all that, a new request is saved."""
    get(server.port, "/few/999999")
    found = happens(lambda: any(request["path"] == "/few/999999" for request in server.dashboard.state()["runs"]))
    return [] if found else [f"expected a new request to be saved, got failed: {server.dashboard.state()['failed']}"]


@test()
def story_6_kill_when_idle(bench):
    server, sent = bench.server("02_rush").start(), rush.paths("some", 200)
    flood(server.port, sent)
    server.dashboard.wait_for(200)
    server.kill()
    check(after_kill_problems(bench, server, sent), new_request_problems(server))


@test(servers=2)
def story_6_requests_are_written_when_nobody_reads_them(bench):
    """The dashboard of the killed process is never asked: another process of the same app says when its requests are in the file."""
    server, witness, sent = bench.server("02_rush").start(), bench.server("02_rush").start(), rush.paths("some", 300)
    flood(server.port, sent)
    witness.dashboard.wait_for(300)
    server.kill()
    witness.kill()
    check(after_kill_problems(bench, server, sent))


def kill_during_a_stream(bench, route, connections, pause, rounds, listed_first):
    server, needed, possible = bench.server("02_rush"), [], []
    for number in range(rounds):
        server.start()
        first = 10 ** 6 * number  # each round has its own numbers
        stream = Flood(server.port, route, connections, pause, first)
        before = server.dashboard.state()["total"]
        wait_for(lambda: server.dashboard.state()["total"] > before + listed_first)
        needed = [request["path"] for request in server.dashboard.requests()]  # the stream goes on: more are being written
        server.kill()
        stream.end()
        possible += stream.sent
        check(after_kill_problems(bench, server, needed, possible))
        server.kill()
    server.start()
    check(new_request_problems(server))


@test(slow=True)
def story_6_kill_during_a_steady_stream_twice(bench):
    kill_during_a_stream(bench, "/some", connections=5, pause=0.03, rounds=2, listed_first=60)


@test(slow=True)
def story_6_kill_during_a_stream_of_very_large_requests(bench):
    kill_during_a_stream(bench, "/many", connections=2, pause=0.1, rounds=1, listed_first=5)


@test()
def story_6_kill_in_a_rush(bench):
    """As fast as possible, so that the kill lands in the middle of a writing: only what is true at any moment is checked."""
    server, possible = bench.server("02_rush"), []
    for number in range(4):
        server.start()
        stream = Flood(server.port, "/some", 50, 0, 10 ** 6 * number)
        wait_for(lambda: len(stream.replies) > 150 + 170 * number)
        server.kill()
        stream.end()
        possible += stream.sent
        check(after_kill_problems(bench, server, [], possible))
        server.kill()


@test(slow=True)
def story_6_kill_during_the_first_start(bench):
    kill_while_starting(bench, server=bench.server("02_rush"), sent=[], new_folder_each_time=True)


@test()
def story_6_kill_during_a_start(bench):
    server, sent = bench.server("02_rush").start(), rush.paths("some", 200)
    flood(server.port, sent)
    server.dashboard.wait_for(200)
    server.stop()
    kill_while_starting(bench, server, sent)


def kill_while_starting(bench, server, sent, new_folder_each_time=False):
    """The start is cut at 6 moments spread over the time that a whole start takes here."""
    begin = time.monotonic()
    server.start()
    whole = time.monotonic() - begin
    server.stop()
    for part in range(6):
        if new_folder_each_time:
            server.data = bench.folder / f"data_{part}"
        begin = time.monotonic()
        server.start(wait=False)
        wait_for(lambda: time.monotonic() > begin + whole * (0.5 + part * 0.11))
        server.kill()
        if new_folder_each_time:
            check(new_request_problems(server.start()))
            server.kill()
    check(after_kill_problems(bench, server, sent) if sent else [], new_request_problems(server.start() if not sent else server))


@test()
def story_6_kill_during_the_stop(bench):
    server, sent = bench.server("02_rush").start(), []
    for part in range(4):
        flood(server.port, new := rush.paths("some", 400, 1000 * part))
        sent += new
        server.process.terminate()
        begin = time.monotonic()
        wait_for(lambda: time.monotonic() > begin + 0.05 * part)
        server.kill()
        check(after_kill_problems(bench, server, [], sent))


@test()
def story_6_old_requests_survive_kills_in_a_row(bench):
    server, sent = bench.server("02_rush").start(), rush.paths("some", 200)
    flood(server.port, sent)
    server.dashboard.wait_for(200)
    for _ in range(3):
        server.kill()
        server.start()
    server.kill()
    check(after_kill_problems(bench, server, sent), new_request_problems(server))
