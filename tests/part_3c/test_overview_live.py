"""The Overview stays true by itself: new runs, two pages, an app that stops, time that passes."""
import re

import pytest
from playwright.sync_api import expect

from expected import clock_times, possible_agos
from locators import PLUS, Overview, TopBar
from looks import from_left_to_right
from waiting import wait_for_runs, wait_until


def test_the_first_request_fills_an_empty_page(start_app, open_page):
    app = start_app("01_shop")
    overview = Overview(open_page(app.dashboard))
    expect(overview.numbers.locator("b")).to_have_text(["0", "0", "0 of 8", "–", "0", "–"])
    for section, text in [
        ("Errors", "No failing runs."),
        ("External", "No external calls."),
        ("Run times", "No runs."),
        ("New", "Nothing new."),
    ]:
        expect(overview.section(section)).to_contain_text(text)
    assert all("Never run" in line for line in overview.routes().all_inner_texts())
    app.get("/crash")
    wait_for_runs(overview, 1)
    expect(overview.number("Failed")).to_have_text("1")
    expect(overview.number("Routes run")).to_have_text("1 of 8")
    expect(overview.last_status()).to_have_text("500")
    expect(overview.dots()).to_have_count(1)
    expect(overview.errors()).to_have_count(2)
    expect(overview.routes().first).to_contain_text("/crash")
    expect(overview.section("New")).not_to_contain_text("Nothing new.")


def test_a_route_that_starts_failing_goes_to_the_top(start_app, open_page):
    app = start_app("01_shop")
    app.get("/items", 5)
    overview = Overview(open_page(app.dashboard))
    wait_for_runs(overview, 5)
    expect(overview.routes().first).to_contain_text("/items")
    app.get("/crash")
    wait_for_runs(overview, 6)
    expect(overview.routes().first).to_contain_text("/crash")
    expect(overview.errors().filter(has_text="ZeroDivisionError")).to_contain_text("GET /crash")


def test_many_requests_at_the_same_time_are_each_counted_once(start_app, open_page):
    app = start_app("01_shop")
    overview = Overview(open_page(app.dashboard))
    answers = app.get_together(["/items", "/items/7", "/crash", "/handled"] * 50, at_once=40)
    assert [answer.status for answer in answers] == [200, 404, 500, 200] * 50
    wait_for_runs(overview, 200)
    expect(overview.number("Failed")).to_have_text("100")
    expect(overview.dots()).to_have_count(200)
    for path, failed in [("/items", 0), ("/items/{item_id}", 50), ("/crash", 50), ("/handled", 0)]:
        line = overview.route("GET", path).inner_text().split("\n")
        assert line[2:4] == ["50", str(failed)]
    assert {line.rsplit("\n", 1)[1] for line in overview.errors().all_inner_texts()} == {"50"}


def test_two_pages_follow_and_do_not_disturb_each_other(start_app, open_page):
    app = start_app("02_pace")
    app.get("/wait?seconds=3")
    app.get("/wait?seconds=3")
    app.get("/wait")
    first, second = (open_page(app.dashboard) for _ in range(2))
    for page in [first, second]:
        wait_for_runs(Overview(page), 3)
    whole = Overview(second).times().all_text_contents()
    Overview(first).chart_button(PLUS).click()
    wait_until(first, Overview(first).times().all_text_contents, lambda times: times != whole, "zoomed")
    TopBar(first).theme.click()
    TopBar(first).tab("Runs").click()
    assert Overview(second).times().all_text_contents() == whole
    app.get("/fail")
    wait_for_runs(Overview(second), 4)
    expect(TopBar(second).open_tabs).to_have_text(["Overview"])
    TopBar(first).tab("Overview").click()
    wait_for_runs(Overview(first), 4)
    for page in [first, second]:
        expect(Overview(page).number("Failed")).to_have_text("1")


def test_what_the_user_opened_and_scrolled_stays(start_app, open_page):
    app = start_app("11_warnings")
    app.get("/loop")
    page = open_page(app.dashboard, width=1024, height=768)
    overview = Overview(page)
    wait_for_runs(overview, 1)
    expect(overview.warnings.get_by_text("5,000")).to_be_hidden()
    overview.warnings.get_by_text("1 warning").click()
    expect(overview.warnings).to_contain_text(re.compile(r"1\b.*5,000", re.DOTALL))
    expect(overview.warnings.get_by_text("5,000")).to_be_visible()
    app.get("/calm")
    wait_for_runs(overview, 2)
    expect(overview.warnings.get_by_text("5,000")).to_be_visible()


def test_the_list_of_routes_stays_where_it_was_scrolled(start_app, open_page):
    app = start_app("04_many_routes")
    app.get("/route/001")
    page = open_page(app.dashboard)
    overview = Overview(page)
    wait_for_runs(overview, 1)
    expect(overview.count("Routes")).to_have_text("300")
    expect(overview.routes()).to_have_count(300)
    overview.route("GET", "/route/290").scroll_into_view_if_needed()
    expect(overview.route("GET", "/route/290")).to_be_in_viewport()
    app.get("/route/001")
    wait_for_runs(overview, 2)
    expect(overview.route("GET", "/route/290")).to_be_in_viewport()


@pytest.fixture
def stopped(start_app, open_page, relay):
    """A page that was open when its app was stopped, and that asked for news three times since."""
    app = start_app("01_shop")
    app.get("/items", 2)
    app.get("/crash")
    relay.point_to(app)
    page = open_page(relay.address)
    overview = Overview(page)
    wait_for_runs(overview, 3)
    before = numbers_and_lists(overview)
    failed_requests = []
    page.on("requestfailed", lambda request: failed_requests.append(request.url))
    app.stop()
    relay.cut()
    wait_until(page, lambda: len(failed_requests), lambda count: count >= 3, "the page asked 3 times for news")
    return app, overview, before


@pytest.mark.app_stops
def test_the_page_stays_as_it_was_when_the_app_stops(stopped):
    _, overview, before = stopped
    assert numbers_and_lists(overview) == before


@pytest.mark.app_stops
def test_the_page_follows_again_when_the_app_is_back(stopped, relay):
    app, overview, _ = stopped
    app.start()
    relay.point_to(app)
    app.get("/crash")
    wait_for_runs(overview, 4)
    expect(overview.number("Failed")).to_have_text("2")
    expect(overview.route("GET", "/crash")).to_contain_text(re.compile(r"/crash\s*2\s*2"))
    expect(overview.dots()).to_have_count(4)


def numbers_and_lists(overview):
    """All that is written, without the times: they go on when the app is stopped."""
    return {
        "numbers": overview.numbers.locator("b").all_inner_texts()[:5],
        "routes": [line.split("\n")[:4] for line in overview.routes().all_inner_texts()],
        "errors": overview.errors().all_inner_texts(),
        "news": [line.split("\n")[:2] for line in overview.news().all_inner_texts()],
        "dots": overview.dots().count(),
    }


def test_the_time_since_the_last_run_stays_true_without_any_request(start_app, new_visitor):
    app = start_app("02_pace")
    answer = app.get("/wait")
    page = new_visitor().new_page()
    page.clock.install()
    page.goto(app.dashboard)
    overview = Overview(page)
    wait_for_runs(overview, 1)
    ages = {
        "the last run": lambda: overview.number("Last run").inner_text(),
        "the line of the route": lambda: overview.route("GET", "/wait").inner_text().split("\n")[6],
        "the first line of New": lambda: overview.news().first.inner_text().split("\n")[-1],
    }
    for jump in [0, 5 * 60, 3 * 3600, 2 * 86400]:
        page.clock.fast_forward(jump * 1000)
        for name, read in ages.items():
            wait_until(page, read, lambda text: text in possible_agos(page, answer), f"the true age in {name}, {jump} s later")


def test_a_run_of_another_day_shows_its_day(start_app, new_visitor):
    app = start_app("02_pace")
    answer = app.get("/wait?seconds=1")
    app.get("/wait")
    page = new_visitor().new_page()
    page.clock.install()
    page.goto(app.dashboard)
    overview = Overview(page)
    wait_for_runs(overview, 2)
    page.clock.fast_forward(2 * 86400 * 1000)
    page.reload()  # what the page does without a reload is another test
    wait_until(page, lambda: overview.number("Last run").inner_text(), lambda text: text == "2 d ago", "2 days later")
    from_left_to_right(overview.dots())[0].hover()
    expect(overview.dot_text()).to_be_visible()
    shown = overview.dot_text().inner_text().split("·")[0].strip()
    assert shown not in clock_times(answer), "only the time is shown, not the day"
    assert shown[-8:] in clock_times(answer) or shown[-5:] in {time[:5] for time in clock_times(answer)}
