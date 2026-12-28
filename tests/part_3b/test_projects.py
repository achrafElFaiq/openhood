"""Story 8: the requests of two projects, or of two apps of one project, are not mixed."""
from client import flood, get
from compare import list_problems
from framework import check, test
from ports import free_port


def send_and_check(servers_and_routes):
    """20 requests to each at the same time; each list holds its own ones, also after a restart."""
    expected = {route: [f"/{route}/{n}" for n in range(20)] for _, route in servers_and_routes}
    for server, route in servers_and_routes:
        flood(server.port, expected[route])
    for server, route in servers_and_routes:
        check(list_problems(expected[route], server.dashboard.wait_for(20)))
    for server, route in servers_and_routes:
        server.stop()
        check(list_problems(expected[route], server.start().dashboard.requests()))


@test(servers=2)
def story_8_two_projects(bench):
    send_and_check([(bench.server("02_rush").start(), "few"), (bench.server("05_months").start(), "usual")])


@test(servers=2)
def story_8_two_projects_whose_folders_have_the_same_name(bench):
    send_and_check([(bench.server(f"04_same_name/{which}/shop").start(), which) for which in ("first", "second")])


@test(servers=2)
def story_8_two_apps_of_one_project(bench):
    env = {"ADMIN_DASHBOARD_PORT": str(free_port())}
    send_and_check([(bench.server("03_two_apps", app=f"app:{which}", env=env).start(), which) for which in ("shop", "admin")])


@test()
def story_8_two_apps_in_one_process(bench):
    ports = {"ADMIN_DASHBOARD_PORT": str(free_port()), "ADMIN_PORT": str(free_port())}
    server = bench.server("03_two_apps", script="both.py", env=ports, expected_dashboards=2).start()
    expected = {f"/{route}/": [f"/{route}/{n}" for n in range(20)] for route in ("shop", "admin")}
    for shop_path, admin_path in zip(*expected.values()):
        get(server.port, shop_path)
        get(int(ports["ADMIN_PORT"]), admin_path)
    for start in range(2):
        for dashboard in server.dashboards:
            listed = dashboard.wait_for(20)
            check([] if listed else ["expected 20 requests in each dashboard, got none in one"])
            check(list_problems(next(paths for route, paths in expected.items() if listed[0]["path"].startswith(route)), listed))
        if start == 0:
            server.stop()
            server.start()
