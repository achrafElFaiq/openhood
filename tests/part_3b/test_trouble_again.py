"""Stories 4, 5, 10: troubles that come and go, that begin in a rush, or that last until the stop."""
import re
import shutil
import time

import rush
from client import Flood, accepts_connections, flood, get
from compare import different, id_problems, list_problems, structure_problems
from framework import check, databases, locked, test
from ports import free_port
from server import happens, wait_for
from test_trouble import AFTER, DURING, LAST, OLD, hellos, is_saved, missing, overwrite, send, server_with_old_requests
from trouble import exactly_problems, in_order_problems, next_start_problems, stop, whole


def one_by_one(server, paths):
    return flood(server.port, paths, connections=1)


def said(server):
    return happens(lambda: server.dashboard.state()["failed"])


# ---------------------------------------------------------------- the lock

@test()
def story_10_locked_four_times_in_a_row(bench):
    """Requests before, during and after each lock, one by one: their order is known."""
    server, sent = bench.server("06_trouble").start(), hellos(0, 5)
    one_by_one(server, sent)
    server.dashboard.wait_for(5)
    for turn in range(1, 5):
        with locked(server.data, "IMMEDIATE" if turn % 2 else "EXCLUSIVE"):
            one_by_one(server, during := hellos(100 * turn, 10))
        one_by_one(server, after := hellos(100 * turn + 50, 5))
        sent += during + after
    check(in_order_problems(server, sent))


@test()
def story_4_locked_in_the_middle_of_a_rush(bench):
    server = bench.server("02_rush").start()
    stream = Flood(server.port, "/some", connections=20, pause=0.01)
    for count in (200, 600, 1000):
        wait_for(lambda: len(stream.replies) > count)
        with locked(server.data):
            wait_for(lambda: len(stream.replies) > count + 200)
    sent = [reply.path for reply in stream.end()]
    check(exactly_problems(server, sent), whole(server))


@test()
def story_4_a_rush_of_3000_while_locked(bench):
    server, sent = bench.server("02_rush").start(), rush.paths("few", 3000)
    get(server.port, "/some/0")
    server.dashboard.wait_for(1)
    with locked(server.data):
        flood(server.port, sent)
    check(exactly_problems(server, ["/some/0", *sent]), whole(server))


@test()
def story_6_killed_after_a_lock(bench):
    """What is listed was written: a kill takes nothing of it."""
    server = server_with_old_requests(bench).start()
    with locked(server.data):
        send(server, DURING)
    check(exactly_problems(server, OLD + DURING))
    server.kill()
    check(missing(server.start(), OLD + DURING))


@test(slow=True)
def story_10_very_large_requests_while_locked_are_dropped_and_counted(bench):
    """Each one holds 300 texts of 3,000 characters, about 1 MB. They cannot all wait in memory: after some of them the next ones
    are dropped, and counted. 400 are the guard: without any limit they would take hundreds of megabytes."""
    server, sent = server_with_old_requests(bench).start(), list(OLD)
    with locked(server.data, "IMMEDIATE"):
        while len(sent) < 400 and not server.dashboard.state()["lost"]:
            flood(server.port, new := [f"/heavy/{n}" for n in range(len(sent), len(sent) + 20)], 8)
            sent += new
        dropped = server.dashboard.state()["lost"]
    listed, state = server.dashboard.wait_for(len(sent)), server.dashboard.state()
    check([] if dropped else [f"expected a limit to what waits in memory, got none after {len(sent)} very large requests"],
          different("listed + lost", len(sent), len(listed) + state["lost"]), missing(server, OLD), id_problems(listed),
          *[structure_problems(server.dashboard.saved(request["id"])) for request in listed],
          different("calls of the large requests", {61}, {request["calls"] for request in listed if request["path"].startswith("/heavy")}))


# ---------------------------------------------------------------- the disk

@test()
def story_10_the_disk_is_full_four_times(bench):
    server = server_with_old_requests(bench, piped=True).start()
    sent = list(OLD)
    for turn in range(1, 5):
        get(server.port, "/full", "POST")
        one_by_one(server, during := hellos(1000 * turn, 15))
        check([] if said(server) else ["expected `failed` to say that the disk is full, got null"])
        get(server.port, "/space", "POST")
        one_by_one(server, after := hellos(1000 * turn + 500, 5))
        sent += ["/full", *during, "/space", *after]
        check(exactly_problems_with_repeated_paths(server, sent))


def exactly_problems_with_repeated_paths(server, sent):
    """/full and /space are sent several times: the list is compared as a whole, in its order."""
    listed = server.dashboard.wait_for(len(sent))
    wait_for(lambda: not server.dashboard.state()["failed"])
    state = server.dashboard.state()
    new = len(sent) - len(OLD)  # the old ones were sent together: their order is not known
    return different("the list, newest first", sent[len(OLD):][::-1], [request["path"] for request in listed][:new]) + missing(server, OLD) \
        + different("total", len(sent), state["total"]) + different("lost and failed", (0, None), (state["lost"], state["failed"]))


@test()
def story_4_the_disk_becomes_full_in_the_middle_of_a_rush(bench):
    server = server_with_old_requests(bench, piped=True).start()
    stream = Flood(server.port, "/hello", connections=10, pause=0.01, first=10_000)
    wait_for(lambda: len(stream.replies) > 200)
    get(server.port, "/full", "POST")
    wait_for(lambda: len(stream.replies) > 700)
    get(server.port, "/space", "POST")
    wait_for(lambda: len(stream.replies) > 900)
    sent = [reply.path for reply in stream.end()]
    check(exactly_problems(server, [*OLD, "/full", "/space", *sent]))


# ---------------------------------------------------------------- damaged or deleted, again and again

def copies_of(content, data):
    return [path for path in data.rglob("*") if path.is_file() and path.read_bytes() == content]


@test()
def story_10_each_damaged_file_is_put_aside(bench):
    """Three starts on three different damaged files: none is deleted, nor replaced by the next one."""
    server, damaged = server_with_old_requests(bench), []
    for turn in range(3):
        [file] = databases(server.data)
        file.write_bytes(content := f"damaged number {turn} ".encode() * 1000)
        damaged.append(content)
        server.start()
        paths = hellos(1000 * turn)
        check(send(server, paths), [] if is_saved(server, paths) else missing(server, paths))
        server.stop()
        stopped = int(time.time())
        wait_for(lambda: int(time.time()) > stopped)  # the same second twice: see the next test
    kept = [len(copies_of(content, server.data)) for content in damaged]
    check(different("copies of each damaged file", [1, 1, 1], kept))


@test()
def story_10_a_damaged_file_never_takes_the_place_of_another(bench):
    """Two files damaged in the same second, or in the same hour. The first one put aside shows how they are named; if the name ends
    with a number, files with the 2,000 next numbers are there already: each is a damaged file that must not be lost."""
    server = server_with_old_requests(bench)
    [file] = databases(server.data)
    before = set(file.parent.iterdir())
    file.write_bytes(b"the first damaged file " * 1000)
    server.start()
    server.stop()
    [aside] = [path for path in set(file.parent.iterdir()) - before if path.read_bytes().startswith(b"the first damaged")]
    precious = {aside: aside.read_bytes()}
    if number := re.search(r"\d+$", aside.name):
        for later in range(1, 2001):
            path = aside.with_name(aside.name[:number.start()] + str(int(number[0]) + later))
            path.write_bytes(f"another damaged file {later}".encode())
            precious[path] = path.read_bytes()
    file.write_bytes(b"the last damaged file " * 1000)
    server.start()
    server.stop()
    gone = [path.name for path, content in precious.items() if not path.exists() or path.read_bytes() != content]
    check(different("damaged files that were replaced", [], gone), different("copies of the last one", 1, len(copies_of(b"the last damaged file " * 1000, server.data))))


@test()
def story_10_a_half_damaged_file_is_put_aside_as_it_is(bench):
    server = server_with_old_requests(bench)
    [file] = databases(server.data)
    overwrite(file, 0, 100)
    content = file.read_bytes()
    server.start()
    check(send(server, DURING), [] if is_saved(server, DURING) else missing(server, DURING),
          different("copies of the damaged file, unchanged", 1, len(copies_of(content, server.data))))
    server.stop()
    server.start()
    check(missing(server, DURING), different("copies after a restart", 1, len(copies_of(content, server.data))))


@test(slow=True)
def story_10_deleted_twice_while_running(bench):
    """Saving goes on after a restart at the latest, each time, and what was saved since then stays."""
    server = server_with_old_requests(bench).start()
    for turn in range(2):
        shutil.rmtree(server.data, ignore_errors=True)
        check(send(server, hellos(1000 * turn)))
        server.stop()
        server.start()
        check(send(server, paths := hellos(1000 * turn + 500)), [] if is_saved(server, paths) else missing(server, paths))
        listed = server.dashboard.requests()
        check(list_problems({request["path"] for request in listed}, listed))
    check(different("failed", None, server.dashboard.state()["failed"]))


@test()
def story_8_the_trouble_of_one_app_is_not_the_one_of_the_other(bench):
    """Two apps in one process, each with its file. One file is locked: the other app saves."""
    ports = {"ADMIN_DASHBOARD_PORT": str(free_port()), "ADMIN_PORT": str(free_port())}
    server = bench.server("03_two_apps", script="both.py", env=ports, expected_dashboards=2).start()
    app_ports = {"shop": server.port, "admin": int(ports["ADMIN_PORT"])}
    for route, port in app_ports.items():
        get(port, f"/{route}/0")
    dashboards = {wait_for(lambda: dashboard.state()["runs"])[0]["path"].split("/")[1]: dashboard for dashboard in server.dashboards}
    folder = next(file.parent for file in databases(server.data) if b"/shop/0" in b"".join(path.read_bytes() for path in file.parent.glob("runs.db*")))
    with locked(folder):
        for route, port in app_ports.items():
            flood(port, [f"/{route}/{n}" for n in range(1, 30)])
        during = dashboards["admin"].wait_for(30)
    check(list_problems([f"/admin/{n}" for n in range(30)], during), list_problems([f"/shop/{n}" for n in range(30)], dashboards["shop"].wait_for(30)))


# ---------------------------------------------------------------- the stop during a trouble

@test()
def story_5_stop_while_the_disk_is_full(bench):
    server = server_with_old_requests(bench, piped=True).start()
    get(server.port, "/full", "POST")
    send(server, DURING + AFTER)
    said(server)
    stopped = stop(server)
    check(next_start_problems(server, [*OLD, "/full", *DURING, *AFTER], LAST[0], stopped))


@test()
def story_5_stop_while_locked_after_a_first_lock(bench):
    """What the first lock delayed was written: only the second one counts."""
    server = server_with_old_requests(bench).start()
    with locked(server.data):
        send(server, DURING)
    check(exactly_problems(server, OLD + DURING))
    with locked(server.data):
        send(server, AFTER)
        stopped = stop(server)
    check(next_start_problems(server, OLD + DURING + AFTER, LAST[0], stopped))


@test()
def story_5_the_lock_ends_during_the_stop(bench):
    """Written or counted: both are right, but each request is one of them."""
    server = bench.server("02_rush").start()
    get(server.port, "/some/0")
    server.dashboard.wait_for(1)
    sent = rush.paths("some", 300, 1)
    with locked(server.data):
        flood(server.port, sent)
        server.process.terminate()
        wait_for(lambda: not accepts_connections(server.port))  # the stop has begun
    check(next_start_problems(server, ["/some/0", *sent], "/few/0", stop(server)), whole(server))


@test(servers=2)
def story_5_stop_of_three_workers_while_locked(bench):
    """Each worker counts its own requests."""
    server, sent = bench.server("02_rush", workers=3).start(), rush.paths("some", 90)
    get(server.port, "/some/1000")
    server.dashboard.wait_for(1)
    with locked(server.data):
        flood(server.port, sent)
        stopped = stop(server)
    check(next_start_problems(server, ["/some/1000", *sent], "/few/0", stopped))
