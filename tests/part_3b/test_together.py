"""Stories 7, 9, 10, 12: many processes that start together, and that do something rare at the same time."""
import shutil

import rush
from client import flood, get
from compare import different, id_problems, list_problems, structure_problems
from framework import check, damage_problems, databases, locked, test
from server import wait_for
from test_months import KEPT, MONTHS, SENT, grow, usual
from test_trouble import DURING, LAST, OLD, is_saved, missing, send
from test_update import SENT as OLDER_SENT
from test_update import older_problems, server_after_the_update


def one_list(servers, sent):
    """Each dashboard of each worker of each server shows them all, once, and says no trouble."""
    problems = []
    for dashboard in [dashboard for server in servers for dashboard in server.dashboards]:
        listed = dashboard.wait_for(len(sent))
        wait_for(lambda: not dashboard.state()["failed"])
        state = dashboard.state()
        problems += list_problems(sent, listed) + different("lost and failed", (0, None), (state["lost"], state["failed"]))
        if problems:  # the others would wait for the same requests
            break
    return problems


def start_together(servers):
    for server in servers:
        server.start(wait=False)
    for server in servers:
        server.wait_until_ready()


def flood_all(servers, count=30):
    sent = []
    for number, server in enumerate(servers):
        flood(server.port, new := rush.paths("few", count, 1000 * number))
        sent += new
    return sent


@test(servers=2, slow=True)
def story_7_two_servers_of_four_workers_on_a_new_folder(bench):
    """Three times: which one makes the file is luck, and it must not matter."""
    for turn in range(3):
        servers = [bench.server("02_rush", workers=4, data=bench.folder / f"data_{turn}") for _ in range(2)]
        start_together(servers)
        sent = flood_all(servers)
        check(one_list(servers, sent), damage_problems(bench.folder, servers[0].data), different("number of files", 1, len(databases(servers[0].data))))
        for server in servers:
            server.kill()


@test(servers=2)
def story_10_the_folder_of_three_workers_is_deleted(bench):
    """At the latest after a restart, all save again, in one list."""
    server = bench.server("06_trouble", workers=3).start()
    flood(server.port, OLD)
    server.dashboard.wait_for(len(OLD))
    shutil.rmtree(server.data)
    check(send(server, DURING))
    server.stop()
    server.start()
    check(send(server, LAST), [] if is_saved(server, LAST) else missing(server, LAST))
    ids = [[request["id"] for request in dashboard.requests()] for dashboard in server.dashboards]
    check(different("ids in the dashboards of the workers", [ids[0]] * 3, ids))


@test(servers=2)
def story_7_three_workers_locked_in_a_rush(bench):
    server = bench.server("02_rush", workers=3).start()
    get(server.port, "/few/0")
    server.dashboards[0].wait_for(1)
    sent = rush.paths("some", 600, 1)
    with locked(server.data):
        flood(server.port, sent[:400])
    flood(server.port, sent[400:])
    check(one_list([server], ["/few/0", *sent]), rush.whole_problems(server.dashboard, server.dashboard.requests(), 40))


@test(servers=2)
def story_9_three_workers_cross_the_limit_together(bench):
    MONTHS.copy_to(bench.folder)
    server = bench.server("05_months", workers=3).start()
    before = server.dashboards[0].requests()
    with locked(server.data):  # so that each worker has many requests to write at once, on any machine
        flood(server.port, new := usual(SENT, 900))
    dashboard, wanted = server.dashboards[0], set(new)
    wait_for(lambda: wanted <= {request["path"] for request in dashboard.requests()[:950]})
    too_many = grow(dashboard, server.port, more := [])
    new += more
    wanted |= set(more)
    server.stop()
    server.start()
    listed = server.dashboards[0].requests()
    old = [request for request in listed if request["path"] not in wanted]
    check(too_many, [] if len(listed) >= KEPT else [f"expected at least {KEPT} requests, got {len(listed)}"],
          list_problems(new, [request for request in listed if request["path"] in wanted]), id_problems(listed),
          different("the old ones that stay are the most recent", [request["id"] for request in before[:len(old)]], [request["id"] for request in old]),
          *[structure_problems(server.dashboards[0].saved(request["id"])) for request in listed[::200]])


@test(servers=2, slow=True)
def story_12_two_servers_update_the_same_file_together(bench):
    for turn in range(2):
        data = bench.folder / f"data_{turn}"
        servers = [server_after_the_update(bench, data=data, workers=2), bench.server("09_older", data=data, workers=2)]
        start_together(servers)
        for server, path in zip(servers, ("/buy/4", "/buy/5")):
            get(server.port, path)
        check(one_list(servers, [*OLDER_SENT, "/buy/4", "/buy/5"]), older_problems(servers[0]), damage_problems(bench.folder, data))
        for server in servers:
            server.kill()


@test(servers=2)
def story_7_a_process_killed_while_the_file_is_locked(bench):
    """Its own waiting requests may be gone with it; those of the other process of the same app are saved."""
    one, two = bench.server("02_rush").start(), bench.server("02_rush").start()
    get(one.port, "/few/0")
    one.dashboard.wait_for(1)
    with locked(one.data):
        flood(one.port, gone := rush.paths("some", 50, 1000))
        flood(two.port, kept := rush.paths("some", 50, 2000))
        one.kill()
    two.dashboard.wait_for(51)
    one.start()
    flood(one.port, after := rush.paths("few", 20, 3000), 1)
    wait_for(lambda: after[-1] in {request["path"] for request in two.dashboard.state()["runs"]})
    listed, needed = two.dashboard.requests(), {"/few/0", *kept, *after}
    check(list_problems(needed, [request for request in listed if request["path"] in needed]), id_problems(listed),
          list_problems({request["path"] for request in listed}, listed), different("requests that nobody sent", set(), {r["path"] for r in listed} - needed - set(gone)),
          rush.whole_problems(two.dashboard, listed), damage_problems(bench.folder, one.data))
