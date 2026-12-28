"""The page Runs while the app lives: requests that come in, an app that stops, comes back, or changes; two pages."""
import shutil

import pytest
from playwright.sync_api import expect

from apps import PROJECTS
from locators import OpenRun, RunsPage, TopBar
from steps_api import wait_until_still
from steps_runs import open_graph, open_run, open_runs, open_tab
from waiting import wait_until

TWICE = ["GET /twice", "twice()", "price()", "discount()"]


@pytest.fixture
def app(start_app):
    return start_app("14_graph")


def called(runs):
    return [run["called"] for run in runs.read()]


def test_new_runs_come_at_the_top_and_what_is_open_stays(app, open_page):
    app.get("/twice")
    app.get("/loop")
    page = open_page(app.dashboard)
    runs = open_runs(page, 2)
    run = open_graph(page, runs.run_of("/twice"), TWICE)
    run.graph.button("Zoom in").click()
    run.graph.card("price()").click()
    run.panel.call_buttons.nth(1).click()
    expect(run.panel.value("Returned")).to_have_text("15")
    wait_until_still(page)
    width = run.graph.read()["cards"][0]["box"]["width"]
    app.get("/simple", 5)
    app.get("/error", 5)
    expect(runs.runs).to_have_count(12)
    assert called(runs) == ["/error"] * 5 + ["/simple"] * 5 + ["/loop", "/twice"]
    expect(run.open_tab).to_contain_text("Execution graph")
    expect(run.panel.title).to_have_text("price()")
    expect(run.panel.value("Returned")).to_have_text("15")
    assert run.graph.read()["cards"][0]["box"]["width"] == pytest.approx(width)
    expect(runs.chip("All")).to_contain_text("12")


def test_what_is_read_does_not_move_when_the_list_was_scrolled(app, open_page):
    app.get("/simple", 60)
    app.get("/twice")
    app.get("/loop", 30)
    page = open_page(app.dashboard)
    runs = open_runs(page, 91)
    line = OpenRun(page, runs.run_of("/twice")).line
    line.scroll_into_view_if_needed()
    page.mouse.move(700, 500)
    page.mouse.wheel(0, 300)
    wait_until_still(page)
    before = line.bounding_box()["y"]
    app.get("/error", 3)
    expect(runs.runs).to_have_count(94)
    wait_until_still(page)
    assert line.bounding_box()["y"] == pytest.approx(before, abs=1), "the line that is read moved"


def test_a_filter_goes_on_with_the_new_runs(app, open_page):
    app.get("/simple")
    app.get("/error")
    page = open_page(app.dashboard)
    runs = open_runs(page, 2)
    runs.chip("Errors").click()
    expect(runs.runs).to_have_count(1)
    app.get("/simple", 3)
    app.get("/handled")
    expect(runs.runs).to_have_count(2)
    assert called(runs) == ["/handled", "/error"]
    runs.picked_route.click()
    runs.choice("/error").click()
    expect(runs.runs).to_have_count(1)
    app.get("/handled")
    app.get("/error")
    expect(runs.runs).to_have_count(2)
    assert called(runs) == ["/error", "/error"]
    expect(runs.filter).to_contain_text(["Errors"])
    expect(runs.picked_route).to_contain_text("/error")


def test_the_list_of_the_routes_stays_open_when_a_run_comes(app, open_page):
    app.get("/simple")
    page = open_page(app.dashboard)
    runs = open_runs(page, 1)
    runs.picked_route.click()
    expect(runs.choice("/simple")).to_contain_text("1")
    app.get("/loop")
    expect(runs.runs).to_have_count(2)
    expect(runs.choice("/simple")).to_be_visible()


def test_two_pages_follow_and_do_not_disturb_each_other(app, open_page):
    app.get("/simple")
    app.get("/error")
    first, second = (open_page(app.dashboard) for _ in range(2))
    in_first, in_second = open_runs(first, 2), open_runs(second, 2)
    in_first.chip("Errors").click()
    expect(in_first.runs).to_have_count(1)
    run = open_run(second, in_second.run_of("/simple"), "Returned")
    app.get("/refused")
    expect(in_first.runs).to_have_count(2)
    expect(in_second.runs).to_have_count(3)
    expect(in_first.open_run).to_have_count(0)
    expect(run.open_tab).to_contain_text("Returned")
    expect(in_second.filter).to_contain_text(["All"])


def test_the_list_filters_and_open_run_stay_when_another_page_is_opened(app, open_page):
    app.get("/simple")
    app.get("/error")
    page = open_page(app.dashboard)
    runs = open_runs(page, 2)
    runs.chip("Errors").click()
    expect(runs.runs).to_have_count(1)
    run = open_run(page, runs.run_of("/error"), "Errors")
    TopBar(page).tab("Overview").click()
    expect(TopBar(page).open_tabs).to_have_text(["Overview"])
    TopBar(page).tab("Runs").click()
    expect(runs.runs).to_have_count(1)
    expect(run.open_tab).to_contain_text("Errors")


@pytest.mark.app_stops
def test_the_app_stops_then_comes_back(app, open_page, relay):
    relay.point_to(app)
    app.get("/simple")
    app.get("/twice")
    page = open_page(relay.address)
    runs = open_runs(page, 2)
    run = open_run(page, runs.run_of("/simple"), "Returned")
    app.stop()
    with page.expect_event("requestfailed"):  # the page asked for news, and nobody answered
        relay.cut()
    assert called(runs) == ["/twice", "/simple"]
    expect(run.values).to_contain_text("total")
    app.start()
    relay.point_to(app)
    app.get("/loop")
    expect(runs.runs).to_have_count(3)
    assert called(runs) == ["/loop", "/twice", "/simple"]
    run = open_graph(page, runs.run_of("/twice"), TWICE)
    run.graph.card("price()").click()
    expect(run.panel.value("Returned")).to_have_text("3")


@pytest.mark.app_stops
def test_filters_and_a_run_clicked_while_the_app_is_stopped(app, open_page, relay):
    relay.point_to(app)
    app.get("/simple")
    app.get("/error")
    page = open_page(relay.address)
    runs = open_runs(page, 2)
    app.stop()
    with page.expect_event("requestfailed"):
        relay.cut()
    for name in ["Errors", "External", "New"]:
        with page.expect_event("requestfailed"):
            runs.chip(name).click()
        expect(runs.filter).to_contain_text("All")
        assert called(runs) == ["/error", "/simple"]
    with page.expect_event("requestfailed"):
        runs.run_of("/simple").click(position={"x": 20, "y": 15})
    assert called(runs) == ["/error", "/simple"]
    app.start()
    relay.point_to(app)
    app.get("/twice")
    wait_until(page, lambda: called(runs), lambda paths: paths == ["/twice", "/error", "/simple"], "the new run")
    runs.chip("Errors").click()
    wait_until(page, lambda: called(runs), lambda paths: paths == ["/error"], "the errors only")
    expect(runs.filter).to_contain_text("Errors")
    runs.chip("All").click()
    expect(runs.runs).to_have_count(3)
    open_run(page, runs.run_of("/twice"), "Returned")


def without_what_was_removed(text):
    before, _, rest = text.partition("# removed: start")
    return before + rest.partition("# removed: end")[2]


@pytest.fixture
def page_without_the_code(start_app, tmp_path, open_page):
    """The page Runs of an app that ran /gone/4, whose code is no longer there."""
    project = tmp_path / "copy"
    shutil.copytree(PROJECTS / "18_changing_code", project)
    app = start_app(project)
    app.get("/gone/4")
    app.stop()
    code = project / "app.py"
    code.write_text(without_what_was_removed(code.read_text(encoding="utf-8")), encoding="utf-8")
    app.start()
    app.get("/kept")
    page = open_page(app.dashboard)
    open_runs(page, 2)
    return page


def open_gone_function(page):
    run = open_graph(page, RunsPage(page).run_of("/gone/4"), ["GET /gone/{quantity}", "gone()", "old_price()"])
    run.graph.card("old_price()").click()
    expect(run.panel.title).to_have_text("old_price()")
    return run.panel


def test_a_run_whose_route_is_gone_still_opens(page_without_the_code):
    page = page_without_the_code
    run = open_run(page, RunsPage(page).run_of("/gone/4"))
    expect(run.value("Path")).to_contain_text("4")
    open_tab(run, "Returned")
    expect(run.values).to_contain_text('"price": 12')


def test_the_panel_of_a_function_that_is_gone_shows_what_it_returned(page_without_the_code):
    panel = open_gone_function(page_without_the_code)
    expect(panel.value("Returned")).to_have_text("12")
    expect(panel.place).not_to_contain_text("app.py:0")  # no line has this number


def test_the_panel_of_a_function_that_is_gone_shows_what_it_received(page_without_the_code):
    panel = open_gone_function(page_without_the_code)
    expect(panel.value("Returned")).to_have_text("12")
    expect(panel.all).to_contain_text("quantity")
