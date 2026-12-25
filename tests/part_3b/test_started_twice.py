"""Story 14: the same process starts the app again."""
from client import flood
from compare import list_problems, structure_problems
from framework import check, run_script, test
from server import wait_for


def requests_of_the_script_problems(bench, script):
    """The script sends /add/0 to /add/29. A server started after it lists them."""
    run_script(bench.server("10_started_twice", script=script))
    server = bench.server("10_started_twice").start()
    return list_problems([f"/add/{n}" for n in range(30)], server.dashboard.wait_for(30)) \
        + [problem for saved in server.dashboard.everything() for problem in structure_problems(saved)]


@test(slow=True)
def story_14_test_client_three_times(bench):
    check(requests_of_the_script_problems(bench, "test_client_three_times.py"))


@test()
def story_14_test_client_without_lifespan(bench):
    check(requests_of_the_script_problems(bench, "test_client_without_lifespan.py"))


@test(slow=True)
def story_14_test_client_with_and_without_lifespan(bench):
    check(requests_of_the_script_problems(bench, "test_client_both_ways.py"))


@test(slow=True)
def story_14_a_server_three_times(bench):
    check(requests_of_the_script_problems(bench, "server_three_times.py"))


@test()
def story_14_a_server_without_lifespan(bench):
    """`uvicorn --lifespan off`: the app starts at its first request, and is not told when it stops."""
    server = bench.server("10_started_twice", options=("--lifespan", "off"), expected_dashboards=0)
    sent = []
    for first in (0, 15):
        server.start()
        new = [f"/add/{n}" for n in range(first, first + 15)]
        flood(server.port, new, connections=3)
        sent += new
        wait_for(server.addresses)
        server.dashboard.wait_for(len(sent))  # without lifespan, SIGTERM is like a kill: what is listed is kept
        server.stop()
    server = bench.server("10_started_twice").start()
    check(list_problems(sent, server.dashboard.wait_for(30)))
