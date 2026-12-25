"""Everything that can be clicked on the Overview leads where the spec says."""
import random

import pytest
from playwright.sync_api import expect

from apps import running_app
from expected import check_duration
from locators import ApiPage, MapPage, Overview, RunsPage, TopBar
from looks import from_left_to_right
from waiting import wait_for_runs, wait_until


@pytest.fixture(scope="module")
def shop(outside, tmp_path_factory):
    urls = {"OUTSIDE_URL": f"http://localhost:{outside[0]}", "OUTSIDE_URL_2": f"http://localhost:{outside[1]}"}
    with running_app("01_shop", tmp_path_factory.mktemp("data"), **urls) as app:
        app.get("/items", 3)
        app.get("/items/4", 3)
        app.get("/crash", 2)
        app.get("/stock")
        app.get("/pay")
        app.send("POST", "/orders?quantity=1")
        yield app


@pytest.fixture
def page(shop, open_page):
    page = open_page(shop.dashboard)
    wait_for_runs(Overview(page), 11)
    return page


def routes_and_statuses(runs_page):
    """The route and the status of each run listed, from the newest."""
    return [(f"{run['method']} {run['route']}", run["status"]) for run in runs_page.read()]


def check_runs_page(page, filter, route, runs):
    runs_page = RunsPage(page)
    expect(TopBar(page).open_tabs).to_have_text(["Runs"])
    expect(runs_page.filter.first).to_contain_text(filter)
    expect(runs_page.picked_route).to_have_text(route)
    expect(runs_page.runs).to_have_count(len(runs))
    wait_until(page, lambda: routes_and_statuses(runs_page), lambda listed: listed == runs, f"the runs {runs}")


@pytest.mark.parametrize("method, path", [("GET", "/items/{item_id}"), ("POST", "/orders"), ("DELETE", "/orders")])
def test_api_of_a_route(page, method, path):
    Overview(page).route(method, path).get_by_role("button", name="API").click()
    expect(TopBar(page).open_tabs).to_have_text(["API"])
    expect(ApiPage(page).open_route).to_have_count(1)
    expect(ApiPage(page).open_route).to_contain_text(method)
    expect(ApiPage(page).open_route.get_by_text(path, exact=True)).to_be_in_viewport()


@pytest.mark.parametrize("method, path", [("GET", "/items/{item_id}"), ("POST", "/orders")])
def test_map_of_a_route(page, method, path):
    Overview(page).route(method, path).get_by_role("button", name="Map").click()
    expect(TopBar(page).open_tabs).to_have_text(["Map"])
    expect(MapPage(page).open_route).to_have_count(1)
    expect(MapPage(page).open_route).to_contain_text(method)
    expect(MapPage(page).open_route.get_by_text(path, exact=True)).to_be_visible()


def test_runs_of_a_route(page):
    Overview(page).route("GET", "/items/{item_id}").get_by_role("button", name="Runs").click()
    check_runs_page(page, "All", "GET/items/{item_id}", [("GET /items/{item_id}", "404")] * 3)


@pytest.mark.parametrize("line", ["404", "HTTPException 404"])
def test_a_line_of_errors(page, line):
    Overview(page).errors().filter(has=page.get_by_text(line, exact=True)).click()
    check_runs_page(page, "Errors", "GET/items/{item_id}", [("GET /items/{item_id}", "404")] * 3)


def test_all_errors(page):
    Overview(page).all_button("Errors").click()
    runs = [("GET /crash", "500")] * 2 + [("GET /items/{item_id}", "404")] * 3
    check_runs_page(page, "Errors", "All routes", runs)


def test_a_line_of_external_and_all(page, outside):
    with_calls = [("GET /pay", "200"), ("GET /stock", "200")]
    Overview(page).external().filter(has_text=f"localhost:{outside[0]}").click()
    check_runs_page(page, "External", "All routes", with_calls)
    TopBar(page).tab("Overview").click()
    Overview(page).all_button("External").click()
    check_runs_page(page, "External", "All routes", with_calls)


def test_a_line_of_new_opens_the_run_that_did_it_first(start_app, open_page):
    app = start_app("02_pace")
    first = app.get("/wait?seconds=1")
    app.get("/wait", 3)
    page = open_page(app.dashboard)
    wait_for_runs(Overview(page), 4)
    Overview(page).news().filter(has_text="wait()").filter(has_text="returns").click()
    check_runs_page(page, "All", "GET/wait", [("GET /wait", "200")] * 4)
    open_run = RunsPage(page).open_run
    expect(open_run).to_have_count(1)
    expect(open_run).to_be_in_viewport()
    check_duration(run_time(open_run), 1, first.seconds)


def run_time(run):
    return run.inner_text().split("\n")[-2]  # the last one is the button Compare


def test_all_new(page):
    Overview(page).all_button("New").click()
    expect(TopBar(page).open_tabs).to_have_text(["Runs"])
    expect(RunsPage(page).filter).to_contain_text("New")
    expect(RunsPage(page).picked_route).to_have_text("All routes")
    # The first run of each route did something for the first time.
    routes = {route for route, _ in routes_and_statuses(RunsPage(page))}
    assert routes == {"GET /items", "GET /items/{item_id}", "GET /crash", "GET /stock", "GET /pay", "POST /orders"}


def test_a_dot_opens_its_run_also_when_it_is_older_than_the_100_first_listed(start_app, open_page):
    app = start_app("02_pace")
    first = app.get("/wait?seconds=1")  # alone at the top left of the chart
    app.get_together(["/wait"] * 150)
    page = open_page(app.dashboard)
    overview = Overview(page)
    wait_for_runs(overview, 151)
    expect(overview.dots()).to_have_count(151)
    oldest = from_left_to_right(overview.dots())[0]
    oldest.click()
    expect(TopBar(page).open_tabs).to_have_text(["Runs"])
    open_run = RunsPage(page).open_run
    expect(open_run).to_have_count(1)
    expect(open_run).to_be_in_viewport()
    check_duration(run_time(open_run), 1, first.seconds)


def test_double_clicks_and_fast_clicks_in_any_order(page):
    """Every error in the console fails the test when it ends."""
    top_bar, overview = TopBar(page), Overview(page)
    targets = [
        lambda: overview.route("GET", "/crash").get_by_role("button", name="API"),
        lambda: overview.route("GET", "/crash").get_by_role("button", name="Map"),
        lambda: overview.route("GET", "/crash").get_by_role("button", name="Runs"),
        lambda: overview.errors().first,
        lambda: overview.all_button("Errors"),
        lambda: overview.external().first,
        lambda: overview.all_button("External"),
        lambda: overview.news().first,
        lambda: overview.all_button("New"),
        lambda: overview.dots().first,
        lambda: overview.chart_button("Zoom in"),
        lambda: overview.chart_button("Zoom out"),
        lambda: overview.chart_button("Fit"),
        lambda: top_bar.tab("Runs"),
        lambda: top_bar.theme,
    ]
    order = targets * 3
    random.Random(1).shuffle(order)
    for number, target in enumerate(order):
        top_bar.tab("Overview").click()
        # Not a real pointer: the second click must arrive even if the first one changed the page.
        target().evaluate("(element, times) => { for (let i = 0; i < times; i++) "
                          "element.dispatchEvent(new MouseEvent('click', {bubbles: true})); }", 1 + number % 3)
    for name in ["API", "Map", "Runs", "Overview"] * 5:
        top_bar.tab(name).click()
        top_bar.tab(name).click()
    expect(top_bar.open_tabs).to_have_text(["Overview"])
    expect(overview.number("Runs")).to_have_text("11")
    expect(overview.routes()).to_have_count(8)
