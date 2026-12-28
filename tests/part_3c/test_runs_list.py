"""The list of the runs: its columns, its filters, its older pages, what a click does."""
import json

import pytest
from playwright.sync_api import expect

from apps import running_app
from expected import check_duration, clock_times
from locators import OpenRun, Overview, RunsPage
from looks import colour, is_grey
from steps_api import open_api, open_route
from steps_runs import open_run, open_runs
from waiting import wait_for_runs, wait_until

ORDER = {"name": "Zoé <b>", "quantity": 2, "address": {"street": "Rue", "number": 3}}


@pytest.fixture(scope="module")
def shop(outside, tmp_path_factory):
    """One run of every kind, in this order."""
    ports = [str(port) for port in outside]
    with running_app("17_every_kind", tmp_path_factory.mktemp("data")) as app:
        app.send("POST", "/order", json=ORDER)
        app.send("POST", "/order", json={"name": "x"})
        app.get("/items/a%20b?size=3&word=%C3%A9")
        app.send("POST", "/json", json={"a": [1, 2]})
        app.send("POST", "/form", data={"name": "Zoé", "age": "4"})
        app.send("POST", "/upload", files={"file": ("a.bin", b"\0\1abc")})
        app.get("/nothing")
        app.get("/crash")
        app.get("/handled")
        app.get("/refused")
        app.get("/five-errors")
        app.get(f"/outside?times=2&ports={ports[0]}")
        app.get(f"/outside?ports={','.join(ports[:5])}")
        yield app


@pytest.fixture
def page(shop, open_page):
    page = open_page(shop.dashboard)
    open_runs(page, 13)
    return page


def called(runs):
    return [run["called"].partition("?")[0] for run in runs.read()]


def wait_for_lines(page, paths):
    """Waits until the lines are these ones, in this order."""
    runs = RunsPage(page)
    wait_until(page, lambda: called(runs), lambda now: now == paths, f"the lines {paths}")
    return runs


# The columns


def test_the_newest_run_is_first_with_its_method_route_status_and_kinds(page):
    shown = [
        [run[name] for name in ["method", "route", "status", "input", "returned"]] for run in RunsPage(page).read()
    ]
    assert [line[:3] for line in shown] == [
        ["GET", "/outside", "200"],
        ["GET", "/outside", "200"],
        ["GET", "/five-errors", "200"],
        ["GET", "/refused", "409"],
        ["GET", "/handled", "200"],
        ["GET", "/crash", "500"],
        ["GET", "/nothing", "204"],
        ["POST", "/upload", "200"],
        ["POST", "/form", "200"],
        ["POST", "/json", "200"],
        ["GET", "/items/{item}", "200"],
        ["POST", "/order", "422"],
        ["POST", "/order", "200"],
    ]
    assert shown[7][3:] == ["File", "JSON"]
    assert shown[8][3:] == ["Form", "JSON"]
    assert shown[9][3:] == ["JSON", "JSON"]
    assert shown[10][3:] == ["Parameters", "JSON"]
    assert shown[12][3:] == ["Order", "Receipt"]


def test_the_data_and_the_path_as_called_are_under_the_pointer(page):
    lines = RunsPage(page).read()
    assert json.loads(lines[12]["input_data"])["body"] == ORDER
    assert json.loads(lines[12]["returned_data"]) == {"total": 3.0, "lines": ["Zoé <b>", "Rue"]}
    assert json.loads(lines[10]["returned_data"]) == {"item": "a b", "size": 3, "word": "é"}
    assert lines[10]["called"].startswith("/items/a")
    for value in ["a b", "3", "é"]:
        assert value in lines[10]["input_data"]


def test_the_classes_of_the_errors(page):
    runs = RunsPage(page)
    errors = {run["called"]: run["errors"] for run in runs.read() if run["errors"]}
    assert errors["/crash"] == ["ValueError"] and errors["/handled"] == ["ValueError"]
    assert errors["/five-errors"] == ["ValueError", "+4"]
    crash, handled = (runs.errors_of(runs.run_of(path)).first for path in ["/crash", "/handled"])
    assert colour(crash.locator("span")) == "red" and not is_grey(crash.locator("span"))
    assert is_grey(handled.locator("span"))


def test_the_outside_addresses_with_their_number_of_calls(page, outside):
    first, second = (run["external"] for run in RunsPage(page).read()[:2])
    assert second == [f"localhost:{outside[0]} × 2"]
    assert first == [f"localhost:{outside[0]} × 1", "+4"]
    all_of_them = "\n".join(f"localhost:{port} × 1" for port in outside[:5])
    under_the_pointer = page.get_by_title(all_of_them, exact=True)
    expect(under_the_pointer).to_have_count(1)  # all of them, in the order of the calls


def test_the_time_and_the_duration_of_a_run(start_app, open_page):
    app = start_app("02_pace")
    answer = app.get("/wait?seconds=1")
    [line] = open_runs(open_page(app.dashboard), 1).read()
    assert line["time"] in clock_times(answer)
    check_duration(line["duration"], 1, answer.age)


@pytest.mark.parametrize("reload", [True, False], ids=["after a reload", "while the page stays open"])
def test_a_run_of_another_day_shows_its_day(start_app, new_visitor, reload):
    app = start_app("02_pace")
    answer = app.get("/wait")
    page = new_visitor().new_page()
    page.clock.install()
    page.goto(app.dashboard)
    open_runs(page, 1)
    page.clock.fast_forward(2 * 86400 * 1000)
    if reload:
        page.reload()
        open_runs(page, 1)

    def time_shown():
        page.clock.fast_forward(1000)
        return RunsPage(page).read()[0]["time"]

    shown = wait_until(page, time_shown, lambda text: text not in clock_times(answer), "its day, two days later")
    assert any(time[:5] in shown for time in clock_times(answer))


# The filters


def test_each_filter_shows_its_runs_only(page):
    runs = RunsPage(page)
    expect(runs.chip("All")).to_contain_text("13")
    runs.chip("Errors").click()
    wait_for_lines(page, ["/five-errors", "/refused", "/handled", "/crash", "/order"])
    runs.chip("External").click()
    wait_for_lines(page, ["/outside", "/outside"])
    expect(runs.filter).to_contain_text(["External"])
    expect(runs.chip("All")).to_contain_text("13")
    runs.chip("All").click()
    expect(runs.runs).to_have_count(13)


def test_new_shows_the_runs_that_did_something_for_the_first_time(start_app, open_page):
    app = start_app("17_every_kind")
    app.get("/nothing")
    for path in ["/crash", "/crash", "/handled", "/crash", "/handled"]:
        app.get(path)
    page = open_page(app.dashboard)
    runs = open_runs(page, 6)
    first = [OpenRun(page, runs.runs.nth(place)).line for place in [2, 4]]
    runs.chip("New").click()

    def once_each(paths):
        return [path for path in paths if path != "/nothing"] == ["/handled", "/crash"]

    wait_until(page, lambda: called(runs), once_each, "only the first of each")
    for line in first:
        expect(line).to_be_visible()


def test_the_list_of_the_routes(page):
    runs = RunsPage(page)
    runs.picked_route.click()
    expect(runs.choices).to_have_count(12)
    expect(runs.choices.first).to_contain_text("13")
    expect(runs.choice("/outside")).to_contain_text("2")
    expect(runs.choice("/crash")).to_contain_text("1")
    expect(runs.choice("/strange/{word:path}")).to_have_count(0)  # it has no run
    runs.choice("/order").click()
    wait_for_lines(page, ["/order", "/order"])
    expect(runs.picked_route).to_contain_text("/order")
    expect(runs.choices).to_have_count(0)


def test_the_filters_add_up(page):
    runs = RunsPage(page)
    runs.picked_route.click()
    runs.choice("/order").click()
    runs.chip("Errors").click()
    expect(runs.runs).to_have_count(1)
    assert runs.read()[0]["status"] == "422"
    runs.chip("External").click()
    expect(runs.nothing).to_be_visible()
    runs.picked_route.click()
    runs.choice("All routes").click()
    wait_for_lines(page, ["/outside", "/outside"])


def test_the_list_of_the_routes_closes_and_changes_nothing(page):
    runs = RunsPage(page)
    runs.picked_route.click()
    expect(runs.choices.first).to_be_visible()
    page.keyboard.press("Escape")
    expect(runs.choices).to_have_count(0)
    runs.picked_route.click()
    expect(runs.choices.first).to_be_visible()
    runs.chip("All").hover()
    page.mouse.down()
    page.mouse.up()
    expect(runs.choices).to_have_count(0)
    expect(runs.picked_route).to_have_text("All routes")
    expect(runs.runs).to_have_count(13)


# Opening


def test_several_runs_can_be_open_and_each_closes(page):
    runs = RunsPage(page)
    crash = open_run(page, runs.run_of("/crash"))
    handled = open_run(page, runs.run_of("/handled"))
    expect(runs.open_run).to_have_count(2)
    expect(crash.tabs).to_have_count(6)
    crash.line.click()
    expect(crash.all).to_have_count(0)
    expect(handled.all).to_be_visible()
    handled.line.click()
    expect(runs.open_run).to_have_count(0)


# None, and many


def test_no_run_then_the_first_one_shows_by_itself(start_app, open_page):
    app = start_app("02_pace")
    page = open_page(app.dashboard)
    runs = open_runs(page, 0)
    expect(runs.nothing).to_be_visible()
    expect(runs.older).to_have_count(0)
    app.get("/never")
    expect(runs.runs).to_have_count(1)
    expect(runs.nothing).to_have_count(0)
    expect(runs.chip("All")).to_contain_text("1")


def open_when_saved(page, count):
    wait_for_runs(Overview(page), count)
    page.reload()
    return open_runs(page, min(count, 100))


def numbers(runs):
    return [int(run["called"].partition("?")[0].rpartition("/")[2]) for run in runs.read()]


def test_older_runs_come_100_at_a_time_each_once(start_app, open_page):
    app = start_app("17_every_kind")
    for number in range(250):
        app.get(f"/items/{number}")
    page = open_page(app.dashboard)
    runs = open_when_saved(page, 250)
    for shown in [100, 200, 250]:
        expect(runs.runs).to_have_count(shown)
        assert numbers(runs) == list(range(249, 249 - shown, -1))
        if shown < 250:
            runs.older.click()
    expect(runs.older).to_have_count(0)


def test_exactly_100_runs_have_no_older_ones(start_app, open_page):
    app = start_app("17_every_kind")
    app.get("/items/1", 100)
    runs = open_when_saved(open_page(app.dashboard), 100)
    expect(runs.older).to_have_count(0)


def test_1050_runs_none_is_missing_also_when_others_come_in_between(start_app, open_page):
    app = start_app("17_every_kind")
    for number in range(1050):
        app.get(f"/items/{number}")
    page = open_page(app.dashboard)
    runs = open_when_saved(page, 1050)
    expect(runs.chip("All")).to_contain_text("1,050")
    for new in range(1050, 1053):  # a run comes in before each click
        app.get(f"/items/{new}")
        wait_until(page, lambda: numbers(runs)[0], lambda first: first == new, f"the run {new}")
        runs.older.click()
        wait_until(page, lambda: len(numbers(runs)), lambda count: count == 100 * (new - 1048) + new - 1049, "100 more")
    while runs.older.count():
        before = runs.runs.count()
        runs.older.click()
        wait_until(page, runs.runs.count, lambda count: count > before, "older runs")
    assert numbers(runs) == list(range(1052, -1, -1))


def test_older_runs_of_one_route_only(start_app, open_page):
    app = start_app("17_every_kind")
    for number in range(120):
        app.get(f"/items/{number}")
        app.get("/nothing")
    page = open_page(app.dashboard)
    runs = open_when_saved(page, 240)
    runs.picked_route.click()
    expect(runs.choice("/items/{item}")).to_contain_text("120")
    runs.choice("/items/{item}").click()
    wait_until(page, lambda: called(runs)[1:2], lambda second: second == ["/items/118"], "one route only")
    expect(runs.runs).to_have_count(100)
    runs.older.click()
    expect(runs.runs).to_have_count(120)
    assert numbers(runs) == list(range(119, -1, -1))
    expect(runs.older).to_have_count(0)


def test_100_requests_at_the_same_moment_each_with_its_own_content(start_app, open_page):
    app = start_app("17_every_kind")
    page = open_page(app.dashboard)
    open_runs(page, 0)
    app.get_together([f"/items/{number}?size={number}" for number in range(100)], at_once=100)
    runs = RunsPage(page)
    expect(runs.runs).to_have_count(100)
    assert sorted(numbers(runs)) == list(range(100))
    for run in runs.read():
        number = int(run["called"].partition("?")[0].rpartition("/")[2])
        assert json.loads(run["returned_data"]) == {"item": str(number), "size": number, "word": ""}


def test_300_requests_between_two_updates_of_the_page(start_app, new_visitor):
    app = start_app("17_every_kind")
    app.get("/items/0")
    page = new_visitor().new_page()
    page.clock.install()
    page.goto(app.dashboard)
    runs = open_runs(page, 1)
    page.clock.pause_at(page.evaluate("Date.now()") + 1000)  # the page asks for nothing
    for number in range(1, 301):
        app.get(f"/items/{number}")
    page.clock.resume()
    expect(runs.chip("All")).to_have_text("All 301")
    wait_until(page, lambda: numbers(runs)[0], lambda first: first == 300, "the last run")
    while runs.older.count():
        before = runs.runs.count()
        runs.older.click()
        wait_until(page, runs.runs.count, lambda count: count > before, "older runs")
    assert numbers(runs) == list(range(300, -1, -1))


def test_a_long_run_comes_at_the_top_when_it_ends(start_app, open_page):
    """The last ended first. The two last ones end together: in any order."""
    app = start_app("17_every_kind")
    page = open_page(app.dashboard)
    runs = open_runs(page, 0)
    with app.in_background("/wait/a"):
        app.printed("(holding a\n)")
        app.get("/crash")
        expect(runs.run_of("/crash")).to_be_visible()
        app.get("/open/a")
    wait_until(page, lambda: len(called(runs)), lambda count: count == 3, "the three runs")
    assert called(runs)[2] == "/crash"
    assert set(called(runs)[:2]) == {"/open/a", "/wait/a"}


# Without an answer


def test_a_run_stopped_from_the_dashboard(start_app, open_page):
    app = start_app("17_every_kind")
    page = open_page(app.dashboard)
    open_api(page)
    api = open_route(page, "GET", "/wait/{gate}")
    api.field("gate").fill("a")
    api.run.click()
    app.printed("(holding a\n)")
    api.stop.click()
    expect(api.run).to_be_visible()
    app.get("/open/a")
    runs = open_runs(page, 2)
    run = next(run for run in runs.read() if run["called"] == "/wait/a")
    assert (run["status"], run["returned"]) == ("–", "Stopped")


@pytest.mark.parametrize("route, returned", [("/drops/a", "Stopped"), ("/wait/a", "Text")], ids=["a stream", "a function that goes on"])
def test_a_run_whose_client_left(start_app, open_page, route, returned):
    app = start_app("17_every_kind")
    app.leave(route)
    app.get("/open/a")
    page = open_page(app.dashboard)
    runs = open_runs(page, 2)
    run = next(run for run in runs.read() if run["called"] == route)
    assert run["returned"] == returned
