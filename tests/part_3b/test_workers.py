"""Story 7: several workers, or several processes of the same app, make one list."""
import json
import os
import signal

import rush
from client import Flood, flood, get
from compare import different, list_problems
from framework import check, damage_problems, test
from server import children, happens, kill, wait_for
from trouble import next_start_problems, stop, whole


def one_list_problems(server, sent, sample=60):
    """The dashboard of each worker shows the requests of all, and no worker lost any."""
    dashboards = server.dashboards
    listed = dashboards[0].wait_for(len(sent))
    problems = different("lost of each worker", [0] * len(dashboards), [dashboard.state()["lost"] for dashboard in dashboards])
    problems += list_problems(sent, listed) + rush.whole_problems(dashboards[0], listed, sample)
    for dashboard in dashboards[1:]:
        problems += different("ids in the dashboard of another worker", [r["id"] for r in listed], [r["id"] for r in dashboard.requests()])
    return problems


@test(servers=2)
def story_7_three_workers_in_a_rush(bench):
    server, sent = bench.server("02_rush", workers=3).start(), rush.paths("some", 1200)
    check(rush.answer_problems(flood(server.port, sent)), one_list_problems(server, sent))
    server.stop()
    check(one_list_problems(server.start(), sent))


@test(servers=2, slow=True)
def story_7_three_workers_with_very_large_requests(bench):
    server, sent = bench.server("02_rush", workers=3).start(), rush.paths("many", 90)
    flood(server.port, sent, connections=12)
    check(one_list_problems(server, sent, sample=90))


@test(servers=2)
def story_7_workers_create_the_file_together(bench):
    """On a new folder, six times: which worker comes first is luck."""
    for attempt in range(6):
        server = bench.server("02_rush", workers=4, data=bench.folder / f"data_{attempt}").start()
        flood(server.port, sent := rush.paths("few", 60))
        check(one_list_problems(server, sent), damage_problems(bench.folder, server.data))
        server.kill()


@test(servers=2)
def story_7_stop_of_three_workers_just_after_requests(bench):
    server, sent = bench.server("02_rush", workers=3).start(), rush.paths("some", 600)
    flood(server.port, sent)
    stopped = stop(server)
    check(next_start_problems(server, sent, "/few/999999", stopped), whole(server))


@test(servers=2)
def story_7_ctrl_c_in_the_terminal_of_three_workers(bench):
    """The terminal sends SIGINT to the server and to each worker at the same time."""
    server, sent = bench.server("02_rush", workers=3).start(), rush.paths("some", 300)
    flood(server.port, sent)
    for pid in children(server.process.pid):
        os.kill(pid, signal.SIGINT)
    stopped = stop(server, number=signal.SIGINT)
    check(next_start_problems(server, sent, "/few/999999", stopped), whole(server))


@test(servers=2)
def story_7_a_worker_is_killed_in_a_stream(bench):
    server = bench.server("02_rush", workers=3).start()
    victim = json.loads(get(server.port, "/worker/1").body)
    stream = Flood(server.port, "/some", connections=9, pause=0.03)
    wait_for(lambda: server.dashboards[0].state()["total"] > 60)
    # what every worker lists is in the file; the stream goes on, so that more is being written
    needed = set.intersection(*[{request["path"] for request in dashboard.requests()} for dashboard in server.dashboards])
    kill(victim)
    stream.end()
    possible = {"/worker/1", *stream.sent}
    wait_for(lambda: victim not in children(server.process.pid))
    dashboard = server.dashboards[0]
    happens(lambda: not list_problems(needed, [request for request in dashboard.requests() if request["path"] in set(needed)]))
    listed = dashboard.requests()
    after = rush.paths("few", 40)
    flood(server.port, after)
    happens(lambda: set(after) <= {request["path"] for request in dashboard.requests()})  # those of the stream may still come too
    everything = dashboard.requests()
    check(list_problems(needed, [request for request in listed if request["path"] in set(needed)]),
          different("requests that nobody sent", set(), {request["path"] for request in listed} - possible),
          different("requests listed twice", 0, len(everything) - len({request["path"] for request in everything})),
          list_problems(after, [request for request in everything if request["path"] in set(after)]),
          rush.whole_problems(dashboard, [request for request in listed if request["route"] != "/worker/{n}"], sample=50), damage_problems(bench.folder, server.data))


@test(servers=2)
def story_7_two_processes_of_the_same_app(bench):
    one, two = bench.server("02_rush"), bench.server("02_rush")
    one.start(wait=False)
    two.start()
    wait_for(lambda: one.dashboards)
    streams = [Flood(server.port, "/some", 10, 0.01, first) for server, first in ((one, 0), (two, 10**6))]
    wait_for(lambda: all(len(stream.replies) > 400 for stream in streams))
    sent = [reply.path for stream in streams for reply in stream.end()]
    for server in (one, two):
        check(rush.saved_problems(server.dashboard, sent, sample=60))
    one.stop()
    flood(two.port, more := rush.paths("few", 50))
    check(list_problems(sent + more, two.dashboard.wait_for(len(sent) + 50)))
    check(list_problems(sent + more, one.start().dashboard.requests()))
