"""Story 12: the requests saved by OpenHood 0.2.0 are still there.
fixtures/older: 5 requests to projects/09_older, saved under version 0.2.0; saved.json is what its dashboard answered of them."""
import gzip
import json
import time
from pathlib import Path

from client import flood, get
from compare import different, field_problems, id_problems, list_problems, structure_problems, text_problems
from framework import check, damage_problems, databases, test
from server import wait_for

OLDER = Path(__file__).parent / "fixtures" / "older"
SENT = ["/buy/1", "/buy/2", "/buy/9", "/buy/x", "/buy/3"]
# the fields that the specification names: a new version may have others
RUN = ("id", "method", "route", "path", "status", "started_at", "duration_us", "source", "stopped", "dropped", "output_type", "output_size", "input", "output")
CALL = ("step", "parent_step", "order_no", "qualname", "file", "line", "input", "output", "start_us", "duration_us", "items", "error_no")
ERROR = ("no", "exception", "message", "raised_step", "caught_step", "escaped", "line")


def server_after_the_update(bench, **options):
    """The name of the app's folder depends on where the project is: the installed version makes it, then receives the older file."""
    server = bench.server("09_older", **options)
    maker = bench.server("09_older", data=server.data).start()
    get(maker.port, "/buy/1")
    maker.dashboard.wait_for(1)
    maker.stop()
    [file] = databases(server.data)
    for other in file.parent.glob("runs.db*"):
        other.unlink()
    file.write_bytes(gzip.decompress((OLDER / "runs.db.gz").read_bytes()))
    return server


def older_problems(server):
    dashboard = server.dashboard
    listed = [request for request in dashboard.requests() if request["id"] <= 5]
    problems = list_problems(SENT, listed)
    if problems:
        return problems + different("failed", None, dashboard.state()["failed"])
    for old in json.loads((OLDER / "saved.json").read_text()):
        new = dashboard.saved(old["run"]["id"])
        found = field_problems({name: old["run"][name] for name in RUN}, new["run"]) + structure_problems(new)
        for part, names in (("calls", CALL), ("errors", ERROR)):
            found += different(f"number of {part}", len(old[part]), len(new[part]))
            found += [problem for before, after in zip(old[part], new[part]) for problem in field_problems({name: before[name] for name in names}, after)]
        problems += [f"{old['run']['path']}: {problem}" for problem in found]
    return problems


@test()
def story_12_older_requests_are_listed_with_their_content(bench):
    server = server_after_the_update(bench).start()
    first = server.dashboard.saved(1)
    check(older_problems(server), text_problems("output of /buy/1", '{"name": "ada", "price": 7}', first["run"]["output"]))


@test()
def story_12_new_requests_come_after_the_older_ones(bench):
    server = server_after_the_update(bench).start()
    get(server.port, "/buy/4")
    server.dashboard.wait_for(6)
    server.stop()
    server.start()
    listed = server.dashboard.requests()
    check(list_problems([*SENT, "/buy/4"], listed), id_problems(listed), older_problems(server))
    functions = {function["qualname"] for function in server.dashboard.ask("/api/known")["functions"]}
    check(different("functions of the Map", {"buy", "price", "refuse"}, functions))


@test(servers=2)
def story_12_three_workers_update_the_file_together(bench):
    server = server_after_the_update(bench, workers=3).start()
    new = [f"/buy/{n}" for n in (0, 4, 5)]
    flood(server.port, new)
    listed = server.dashboards[0].wait_for(8)
    check(list_problems(SENT + new, listed), older_problems(server), damage_problems(bench.folder, server.data))


@test()
def story_12_killed_during_the_update(bench):
    server = server_after_the_update(bench)
    whole = 0.6
    for part in range(6):
        begin = time.monotonic()
        server.start(wait=False)
        wait_for(lambda: time.monotonic() > begin + whole * (0.4 + part * 0.15))
        server.kill()
    check(damage_problems(bench.folder, server.data), older_problems(server.start()))
