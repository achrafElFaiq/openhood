"""The Map while the app lives: new runs, two pages, an app that stops and comes back, code that changes."""
import shutil

import pytest
from playwright.sync_api import expect

from apps import PROJECTS
from locators import MapPage, Overview, TopBar
from steps_api import wait_for_graph, wait_until_in_sight, wait_until_still
from steps_map import open_map, open_panel, open_route_map, runs_of, section_lines, wait_for_runs_of
from waiting import wait_for_runs, wait_until

LEFT = ["road()", "left()"]
BOTH = ["road()", "left()", "right()", "deeper()"]


@pytest.fixture
def app(start_app):
    return start_app("19_paths")


def test_the_first_run_draws_the_map_by_itself(app, open_page):
    page = open_page(app.dashboard)
    map_page = open_map(page)
    expect(map_page.nothing).to_be_visible()
    expect(map_page.open_route).to_contain_text("/items/{name}")
    app.get("/items/a")
    wait_for_graph(page, ["GET /items/{name}", "read_item()", "load()", "show()"], map_page.graph)
    expect(map_page.nothing).to_have_count(0)
    wait_until_in_sight(page, map_page.graph)


def test_a_new_path_is_added_and_the_numbers_grow(app, open_page):
    app.get("/road/left")
    page = open_page(app.dashboard)
    open_route_map(page, "/road/{word}", LEFT)
    panel = open_panel(page, "road()")
    expect(panel.number("Calls")).to_have_text("1")
    app.get("/road/right")
    app.get("/road/nowhere")
    wait_for_runs_of(page, {"road()": "3 runs", "left()": "1 run", "right()": "1 run", "deeper()": "1 run"})
    expect(panel.number("Calls")).to_have_text("3")
    expect(panel.number("Raised")).to_have_text("1")
    expect(MapPage(page).error_tag("road()")).to_contain_text("HTTPException")
    expect(panel.lines("Calls")).to_have_count(2)


def test_the_route_the_panel_what_is_unfolded_and_the_place_stay(app, open_page):
    app.get("/wide")
    app.get("/road/left")
    page = open_page(app.dashboard)
    names = ["wide()", "last_step()"] + [f"{name}()" for name in "one two three four five six seven eight".split()]
    map_page = open_route_map(page, "/wide", names)
    panel = open_panel(page, "wide()")
    panel.more("Calls").click()
    expect(panel.lines("Calls")).to_have_count(8)
    map_page.graph.button("Zoom in").click()
    wait_until_still(page)
    before = [card["box"] for card in map_page.graph.read()["cards"]]
    app.get("/wide", 2)
    app.get("/same-name")
    wait_for_runs_of(page, dict.fromkeys(names, "3 runs"))
    expect(panel.number("Calls")).to_have_text("3")
    wait_until_still(page)
    after = [card["box"] for card in map_page.graph.read()["cards"]]
    assert [pytest.approx(box, abs=1) for box in before] == after
    expect(map_page.open_route).to_contain_text("/wide")
    expect(panel.lines("Calls")).to_have_count(8)
    expect(panel.more("Calls")).to_have_text("Less")


def test_an_open_error_and_an_open_argument_stay(app, open_page):
    app.get("/fail/KeyError")
    app.send("POST", "/order", json={"name": "x", "quantity": 1, "address": {"street": "s"}})
    page = open_page(app.dashboard)
    open_route_map(page, "/fail/{name}", ["fail()", "check()"])
    panel = open_panel(page, "check()")
    panel.line("Errors", "KeyError").click()
    expect(panel.detail("Message")).to_be_visible()
    app.get("/fail/KeyError")
    expect(panel.number("Calls")).to_have_text("2")
    expect(panel.detail("Message")).to_be_visible()
    open_route_map(page, "/order", ["make_order()", "bill()"], "POST")
    open_panel(page, "bill()")
    panel.line("Receives", "options").click()
    expect(panel.lines("Receives")).to_have_count(4)
    app.send("POST", "/order", json={"name": "x", "quantity": 1, "address": {"street": "s"}})
    expect(panel.number("Calls")).to_have_text("2")
    expect(panel.lines("Receives")).to_have_count(4)


def test_the_map_stays_when_another_page_is_opened(app, open_page):
    app.get("/road/left")
    app.get("/wide")
    page = open_page(app.dashboard)
    map_page = open_route_map(page, "/road/{word}", LEFT)
    open_panel(page, "left()")
    TopBar(page).tab("Runs").click()
    expect(TopBar(page).open_tabs).to_have_text(["Runs"])
    app.get("/road/right")
    TopBar(page).tab("Map").click()
    wait_for_graph(page, ["GET /road/{word}", *BOTH], map_page.graph)
    expect(map_page.open_route).to_contain_text("/road/{word}")


def test_50_requests_at_the_same_moment(app, open_page):
    page = open_page(app.dashboard)
    open_map(page)
    app.get_together(["/road/left", "/road/right", "/road/nowhere", "/items/a", "/fail/KeyError"] * 10, at_once=50)
    open_route_map(page, "/road/{word}", BOTH)
    wait_for_runs_of(page, {"road()": "30 runs", "left()": "10 runs", "right()": "10 runs", "deeper()": "10 runs"})
    panel = open_panel(page, "road()")
    expect(panel.number("Calls")).to_have_text("30")
    expect(panel.number("Raised")).to_have_text("10")
    open_route_map(page, "/fail/{name}", ["fail()", "check()"])
    open_panel(page, "check()")
    expect(panel.number("Calls")).to_have_text("10")
    assert section_lines(page, "Errors") == ["KeyError not handled 10"]


def test_two_pages_follow_and_do_not_disturb_each_other(app, open_page):
    app.get("/road/left")
    app.get("/same-name")
    first, second = (open_page(app.dashboard) for _ in range(2))
    open_route_map(first, "/road/{word}", LEFT)
    in_second = open_route_map(second, "/same-name", ["same_name()", "load()", "load()"])
    open_panel(first, "left()")
    app.get("/road/right")
    app.get("/same-name")
    wait_for_runs_of(first, {"road()": "2 runs", "left()": "1 run", "right()": "1 run", "deeper()": "1 run"})
    wait_until(second, lambda: runs_of(second)["same_name()"], lambda runs: runs == "2 runs", "2 runs")
    expect(in_second.open_route).to_contain_text("/same-name")
    expect(in_second.panel.all).to_have_count(0)


@pytest.mark.app_stops
def test_the_app_stops_then_comes_back(app, open_page, relay):
    relay.point_to(app)
    app.get("/road/left")
    app.get("/road/right")
    app.get("/same-name")
    page = open_page(relay.address)
    map_page = open_route_map(page, "/road/{word}", BOTH)
    panel = open_panel(page, "road()")
    app.stop()
    with page.expect_event("requestfailed"):  # the page asked for news, and nobody answered
        relay.cut()
    wait_for_graph(page, ["GET /road/{word}", *BOTH], map_page.graph)
    expect(panel.number("Calls")).to_have_text("2")
    app.start()
    relay.point_to(app)
    app.get("/road/left")
    wait_for_runs_of(page, {"road()": "3 runs", "left()": "2 runs", "right()": "1 run", "deeper()": "1 run"})
    expect(panel.number("Calls")).to_have_text("3")


@pytest.mark.app_stops
def test_clicks_while_the_app_is_stopped_break_nothing(app, open_page, relay):
    relay.point_to(app)
    app.get("/road/left")
    app.get("/same-name")
    page = open_page(relay.address)
    wait_for_runs(Overview(page), 2)
    map_page = open_route_map(page, "/road/{word}", LEFT)
    app.stop()
    with page.expect_event("requestfailed"):
        relay.cut()
    for click in [
        lambda: map_page.graph.card("left()").click(),
        lambda: map_page.route("GET", "/same-name").click(),
        lambda: map_page.route("GET", "/road/{word}").click(),
        lambda: map_page.graph.button("Fit").click(),
    ]:
        click()
        with page.expect_event("requestfailed"):  # the page had the time to ask, and to fail
            pass
        expect(map_page.open_route).to_contain_text("/road/{word}")
    wait_for_graph(page, ["GET /road/{word}", *LEFT], map_page.graph)


# The code changes


@pytest.fixture
def moving(start_app, tmp_path, open_page):
    """An app that ran once. `change` changes its steps.py, starts it again, and opens the map."""
    project = tmp_path / "copy"
    shutil.copytree(PROJECTS / "20_moving_code", project)
    app = start_app(project)
    app.get("/total/1")

    def change(old, new):
        app.stop()
        steps = project / "steps.py"
        code = steps.read_text(encoding="utf-8")
        assert old in code
        steps.write_text(code.replace(old, new), encoding="utf-8")
        app.start()
        page = open_page(app.dashboard)
        wait_for_runs(Overview(page), len(app.answers))
        return page

    change.app = app
    return change


EXTRA = "def extra(number):\n    return inner(number)\n"
ROUTE = "/total/{number}"


def test_a_removed_function_leaves_with_those_that_only_it_led_to(moving):
    page = moving(EXTRA, "")
    open_route_map(page, ROUTE, ["total()", "kept()"])
    moving.app.get("/total/1")
    wait_for_runs_of(page, {"total()": "2 runs", "kept()": "2 runs"})


def test_a_renamed_function_comes_once_it_ran(moving):
    page = moving("def extra(", "def renamed(")
    map_page = open_route_map(page, ROUTE, ["total()", "kept()"])
    moving.app.get("/total/1")
    wait_for_graph(page, [f"GET {ROUTE}", "total()", "kept()", "renamed()", "inner()"], map_page.graph)
    assert runs_of(page)["renamed()"] == "1 run"


def test_the_calls_of_the_old_code_leave_and_those_of_the_new_code_come(moving):
    page = moving("return inner(number)", "return other(number)")
    map_page = open_route_map(page, ROUTE, ["total()", "kept()", "extra()"])
    moving.app.get("/total/1")
    drawn = wait_for_graph(page, [f"GET {ROUTE}", "total()", "kept()", "extra()", "other()"], map_page.graph)
    assert ["extra()", "other()"] in drawn["links"]


def test_a_function_that_only_moved_in_its_file_keeps_its_calls(moving):
    page = moving(EXTRA, "# a comment\n\n\n" + EXTRA)
    open_route_map(page, ROUTE, ["total()", "kept()", "extra()", "inner()"])
    moving.app.get("/total/1")
    wait_for_runs_of(page, dict.fromkeys(["total()", "kept()", "extra()", "inner()"], "2 runs"))


def test_nothing_changes_after_a_restart_with_the_same_code(moving):
    page = moving("def kept(", "def kept(")
    open_route_map(page, ROUTE, ["total()", "kept()", "extra()", "inner()"])
    assert runs_of(page) == dict.fromkeys(["total()", "kept()", "extra()", "inner()"], "1 run")
