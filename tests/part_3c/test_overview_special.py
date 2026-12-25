"""The special cases of the Overview: unusual apps, unusual names, very many runs."""
from urllib.parse import quote

import pytest
from playwright.sync_api import expect
from websockets.sync.client import connect

from locators import ApiPage, MapPage, Overview, RunsPage, TopBar
from looks import box, boxes, colour, texts_over_another
from waiting import wait_for_runs

BOLD_PATH = "/<b>bold</b>"
ARABIC_PATH = "/🍎/مرحبا بالعالم"
QUOTES_PATH = "/\"quotes\"&'more'"
LONG_PATH = "/long/".ljust(300, "p")
SCRIPT = "<script>window.attacked = true</script>"
IMAGE = "<img src=x onerror='window.attacked = true'>"


@pytest.fixture
def strange_page(start_app, open_page):
    app = start_app("05_strange_texts")
    for path, status in [(BOLD_PATH, 200), (ARABIC_PATH, 200), (LONG_PATH, 200), (QUOTES_PATH, 500), ("/été", 500)]:
        assert app.get(quote(path)).status == status
    page = open_page(app.dashboard)
    wait_for_runs(Overview(page), 5)
    return page


def test_an_app_without_any_route(start_app, open_page):
    overview = Overview(open_page(start_app("03_no_route").dashboard))
    expect(overview.number("Routes run")).to_have_text("0 of 0")
    expect(overview.count("Routes")).to_have_text("0")
    expect(overview.section("Routes")).to_contain_text("No routes.")


@pytest.fixture
def one_run_page(start_app, open_page):
    app = start_app("02_pace")
    app.get("/wait")
    page = open_page(app.dashboard)
    wait_for_runs(Overview(page), 1)
    return page


def all_dots_are_whole(overview):
    """No dot is cut by a side of the chart. Half a pixel is free: positions are rounded."""
    plot = box(overview.plot())
    left, right = plot["x"] - 0.5, plot["x"] + plot["width"] + 0.5
    return all(left <= dot["x"] and dot["x"] + dot["width"] <= right for dot in boxes(overview.dots()))


def test_one_run_is_one_whole_dot_in_the_chart(one_run_page):
    overview = Overview(one_run_page)
    expect(overview.dots()).to_have_count(1)
    assert all_dots_are_whole(overview), "the dot is cut by the edge of the chart"


def test_no_text_over_another_with_one_run(one_run_page):
    assert texts_over_another(one_run_page) == []


def test_runs_of_the_same_second_are_all_in_the_chart(start_app, open_page):
    app = start_app("02_pace")
    app.get_together(["/wait"] * 10, at_once=10)
    overview = Overview(open_page(app.dashboard))
    wait_for_runs(overview, 10)
    expect(overview.dots()).to_have_count(10)
    assert all_dots_are_whole(overview)


def test_a_route_removed_since_keeps_its_runs_but_not_its_line(start_app, open_page):
    app = start_app("08_changing_routes", ROUTES="old kept")
    app.get("/old", 3)
    app.get("/kept", 2)
    wait_for_runs(Overview(open_page(app.dashboard)), 5)
    app.stop()
    app.start(ROUTES="kept new")
    overview = Overview(open_page(app.dashboard))
    wait_for_runs(overview, 5)
    expect(overview.dots()).to_have_count(5)
    expect(overview.number("Routes run")).to_have_text("1 of 2")
    expect(overview.count("Routes")).to_have_text("2")
    assert [line.split("\n")[1] for line in overview.routes().all_inner_texts()] == ["/kept", "/new"]


def test_the_same_path_with_two_methods_is_two_lines(start_app, open_page):
    app = start_app("06_same_path")
    app.get("/baskets", 3)
    app.send("POST", "/baskets")
    app.send("POST", "/baskets")
    overview = Overview(open_page(app.dashboard))
    wait_for_runs(overview, 5)
    lines = [line.split("\n")[:4] for line in overview.routes().all_inner_texts()[:2]]
    assert lines == [["POST", "/baskets", "2", "2"], ["GET", "/baskets", "3", "0"]]
    expect(overview.number("Routes run")).to_have_text("2 of 5")


def test_a_websocket_route_and_a_mounted_app(start_app, open_page):
    app = start_app("07_mounted_and_websocket")
    app.get("/outside")
    app.get("/inside/hello")
    with connect(app.url.replace("http", "ws") + "/talk", proxy=None) as talk:
        talk.send("hello")
        assert talk.recv() == "hello"
    overview = Overview(open_page(app.dashboard))
    wait_for_runs(overview, 3)
    expect(overview.number("Failed")).to_have_text("0")
    expect(overview.number("Routes run")).to_have_text("3 of 3")
    expect(overview.route("GET", "/inside/hello")).to_have_count(1)
    assert colour(overview.method(overview.route("WEBSOCKET", "/talk"))) == "violet"


def test_3500_runs(start_app, open_page):
    app = start_app("02_pace")
    app.get_together(["/fail"] * 500)
    app.get_together(["/wait"] * 3000)
    overview = Overview(open_page(app.dashboard))
    wait_for_runs(overview, 3500)
    expect(overview.number("Failed")).to_have_text("500")
    expect(overview.dots()).to_have_count(3000)
    # The 500 failed runs are the oldest: the chart does not have them any more.
    assert overview.dots().evaluate_all("dots => new Set(dots.map(dot => getComputedStyle(dot).fill)).size") == 1
    assert colour(overview.dots().first, "fill") == "blue"
    app.get("/wait")
    wait_for_runs(overview, 3501)
    expect(overview.dots()).to_have_count(3000)


def test_strange_texts_are_shown_as_written(strange_page):
    overview = Overview(strange_page)
    title = f"<b>bold</b>{SCRIPT}{IMAGE} it's \"quoted\" & done 🍎 مرحبا بالعالم ".ljust(300, "t")
    expect(overview.title).to_have_text(title)
    for text in ["1<2", SCRIPT + " & 🍎", "d" * 10_000]:
        expect(overview.head).to_contain_text(text)
    for path in [BOLD_PATH, ARABIC_PATH, QUOTES_PATH, LONG_PATH, "/été"]:
        expect(overview.route("GET", path)).to_have_count(1)
    expect(overview.errors().filter(has_text="ValueError")).to_contain_text(f"GET {QUOTES_PATH}")
    expect(overview.errors().filter(has_text="مشكلة")).to_contain_text("GET /été")
    assert strange_page.evaluate("window.attacked") is None


@pytest.mark.parametrize(
    "route, key", [("bold", "<b>bold</b>"), ("image", IMAGE), ("dot", "a.b"), ("words", "two words")]
)
def test_a_key_returned_is_shown_as_written_in_new(start_app, open_page, route, key):
    app = start_app("05_strange_texts")
    app.get(f"/key/{route}")
    page = open_page(app.dashboard)
    overview = Overview(page)
    wait_for_runs(overview, 1)
    expect(overview.news().filter(has_text="returns name text")).to_have_count(1)
    lines = names(overview.news().all_inner_texts())
    assert any(f"returns {key} number" in line for line in lines), f"no line of New has the key {key}: {lines}"
    assert page.evaluate("window.attacked") is None


def names(news):
    """The lines without their time, each on one line."""
    return [" ".join(text.split("\n")[:-1]) for text in news]


@pytest.mark.parametrize("path", [BOLD_PATH, ARABIC_PATH, QUOTES_PATH, LONG_PATH])
def test_the_buttons_of_a_route_with_a_strange_path(strange_page, path):
    page, top_bar = strange_page, TopBar(strange_page)
    places = [
        ("API", ApiPage(page).open_route),
        ("Map", MapPage(page).open_route),
        ("Runs", RunsPage(page).picked_route),
    ]
    for button, place in places:
        top_bar.tab("Overview").click()
        Overview(page).route("GET", path).get_by_role("button", name=button).click()
        expect(top_bar.open_tabs).to_have_text([button])
        expect(place).to_contain_text(path)
    expect(RunsPage(page).runs).to_have_count(1)
    assert page.evaluate("window.attacked") is None
