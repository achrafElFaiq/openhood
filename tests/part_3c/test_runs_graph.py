"""The graph of an open run: the same as on the API page, how it moves, and the panels of its functions."""
import pytest
from playwright.sync_api import expect

from apps import running_app
from locators import Graph, RunsPage
from looks import centers, colour
from steps_api import (
    cards_by_name,
    open_api,
    out_of_sight,
    point_at,
    run_route,
    source_of,
    wait_for_graph,
    wait_until_in_sight,
    wait_until_still,
)
from steps_runs import open_graph, open_runs, open_tab
from waiting import wait_until

PROJECT = "14_graph"
SIMPLE = ["GET /simple", "simple()", "price()", "discount()"]
TWICE = ["GET /twice", "twice()", "price()", "discount()"]


@pytest.fixture(scope="module")
def graphs(outside, tmp_path_factory):
    with running_app(PROJECT, tmp_path_factory.mktemp("data"), OUTSIDE_URL=f"http://localhost:{outside[0]}") as app:
        for path in ["/twice", "/recursion", "/loop?times=5", "/outside", "/error", "/simple"]:
            app.get(path)
        yield app


@pytest.fixture
def page(graphs, open_page):
    page = open_page(graphs.dashboard)
    open_runs(page, 6)
    return page


def without_places(drawn):
    """What a graph says, in no order: its cards without their place, and its links."""
    kept = ["name", "library", "number", "line", "external"]
    return sorted([card[name] for name in kept] for card in drawn["cards"]), sorted(drawn["links"])


def outlines(graph, names):
    return {name: [colour(graph.card(name), side) for side in ["borderTopColor", "backgroundColor"]] for name in names}


# The same graph as on the API page

ROUTES = {
    "/simple": SIMPLE,
    "/twice": TWICE,
    "/recursion": ["GET /recursion", "recursion()", "countdown()"],
    "/ping-pong": ["GET /ping-pong", "ping_pong()", "ping()", "pong()"],
    "/error": ["GET /error", "error()", "price()", "broken()"],
    "/handled": ["GET /handled", "handled()", "broken()"],
    "/outside": ["GET /outside", "outside()", "fetch()"],
    "/library": ["GET /library", "library()", "pydantic", "check_size()"],
    "/background": ["GET /background", "background()", "send_mail()"],
    "/gather": ["GET /gather", "gather()", "left()", "middle()", "right()", "wait_for_the_others()"],
    "/threads": ["GET /threads", "threads()", "in_a_thread()", "in_another_thread()"],
}


def test_the_graph_is_the_one_of_the_api_page(start_app, open_page, outside):
    app = start_app(PROJECT, OUTSIDE_URL=f"http://localhost:{outside[0]}")
    page = open_page(app.dashboard)
    for count, (path, names) in enumerate(ROUTES.items(), start=1):
        open_api(page)
        run_route(page, path, 500 if path == "/error" else 200)
        wait_for_graph(page, names)
        wait_until_still(page)
        expected, colours = without_places(Graph(page).read()), outlines(Graph(page), names)
        runs = open_runs(page, count)
        run = open_graph(page, runs.runs.first, names)
        assert without_places(run.graph.read()) == expected, path
        wait_until(page, lambda: outlines(run.graph, names), lambda now: now == colours, f"the colours of {path}: {colours}")
        run.line.click()


def test_a_graph_of_200_functions(start_app, open_page):
    app = start_app(PROJECT)
    app.get("/functions?count=200")
    page = open_page(app.dashboard)
    names = ["GET /functions", "functions()", *(f"step_{number:03}()" for number in range(200))]
    run = open_graph(page, open_runs(page, 1).runs.first, names)
    drawn = run.graph.read()
    assert len({(card["left"], card["top"]) for card in drawn["cards"]}) == 202
    assert cards_by_name(drawn)["step_199()"]["number"] == "201"


def test_a_run_that_was_stopped(start_app, open_page):
    app = start_app(PROJECT)
    page = open_page(app.dashboard)
    api = open_api(page)
    api.route("GET", "/wait/{gate}").click()
    api.field("gate").fill("a")
    api.run.click()
    app.printed("(holding a\n)")
    api.stop.click()
    expect(api.run).to_be_visible()
    runs = open_runs(page, 1)
    run = open_graph(page, runs.runs.first, ["GET /wait/{gate}", "wait()", "price()", "hold()"])
    lines = {name: card["line"] for name, card in cards_by_name(run.graph.read()).items()}
    app.get("/open/a")
    for name in ["GET /wait/{gate}", "wait()", "hold()"]:
        assert "not finished" in lines[name], name
    assert "not finished" not in lines["price()"]


# Moving it


@pytest.fixture
def simple(page):
    return open_graph(page, RunsPage(page).run_of("/simple"), SIMPLE)


def width(graph):
    return graph.read()["cards"][0]["box"]["width"]


def place_in(area, across, down):
    box = area.bounding_box()
    return box["x"] + box["width"] * across, box["y"] + box["height"] * down


def test_the_wheel_scrolls_the_page_and_not_the_graph(page, simple):
    before, top = width(simple.graph), simple.line.bounding_box()["y"]
    page.mouse.move(*centers(simple.graph.card("price()"))[0])
    page.mouse.wheel(0, 120)
    wait_until(page, lambda: simple.line.bounding_box()["y"], lambda now: now < top - 5, "the page scrolled")
    wait_until_still(page)
    assert width(simple.graph) == pytest.approx(before)


@pytest.mark.parametrize("key", ["Control", "Meta"])
def test_the_wheel_with_ctrl_or_command_zooms_and_does_not_scroll(page, simple, key):
    before, top = width(simple.graph), simple.line.bounding_box()["y"]
    page.mouse.move(*centers(simple.graph.card("price()"))[0])
    page.keyboard.down(key)
    page.mouse.wheel(0, -40)
    bigger = wait_until(page, lambda: width(simple.graph), lambda now: now > before * 1.02, "bigger")
    page.mouse.wheel(0, 40)
    wait_until(page, lambda: width(simple.graph), lambda now: now < bigger * 0.98, "smaller")
    page.keyboard.up(key)
    assert simple.line.bounding_box()["y"] == pytest.approx(top)


def test_plus_minus_drag_and_the_whole_graph(page, simple):
    before = width(simple.graph)
    simple.graph.button("Zoom in").click()
    bigger = wait_until(page, lambda: width(simple.graph), lambda now: now > before * 1.02, "bigger")
    simple.graph.button("Zoom out").click()
    wait_until(page, lambda: width(simple.graph), lambda now: now < bigger * 0.98, "smaller")
    wait_until_still(page)
    places = centers(simple.graph.cards)
    x, y = place_in(simple.graph.area, 0.4, 0.85)
    page.mouse.move(x, y)
    page.mouse.down()
    page.mouse.move(x + 30, y - 20, steps=3)
    page.mouse.move(x + 60, y - 40, steps=3)
    page.mouse.up()
    wait_until_still(page)
    moved = [(round(a - c), round(b - d)) for (a, b), (c, d) in zip(centers(simple.graph.cards), places)]
    assert set(moved) == {(60, -40)}
    for _ in range(8):
        simple.graph.button("Zoom in").click()
    wait_until(page, lambda: out_of_sight(page, simple.graph), lambda names: names != [], "too big to be in sight")
    simple.graph.button("Fit").click()
    wait_until_in_sight(page, simple.graph)


# The panels


def test_a_card_opens_its_panel_with_the_code_and_the_values(page):
    run = open_graph(page, RunsPage(page).run_of("/twice"), TWICE)
    run.graph.card("price()").click()
    panel = run.panel
    expect(panel.title).to_have_text("price()")
    first, code = source_of(PROJECT, "price")
    expect(panel.lines).to_have_count(len(code))
    assert panel.lines.all_text_contents() == code and panel.first_line_number() == first
    expect(panel.lines_that_ran).to_have_text(code[1:])
    expect(panel.fact("Ran")).to_have_text("2 times")
    expect(panel.value("Returned")).to_have_text("3")
    panel.call_buttons.nth(1).click()
    expect(panel.value("Returned")).to_have_text("15")
    expect(point_at(page, panel, 0, "quantity").values).to_have_text("5")
    expect(run.graph.marked()).to_have_text(["price()"])


def test_the_panel_says_the_time_the_file_and_the_lines_as_on_the_api_page(page):
    run = open_graph(page, RunsPage(page).run_of("/twice"), TWICE)
    run.graph.card("price()").click()
    first, code = source_of(PROJECT, "price")
    expect(run.panel.place).to_contain_text(f"app.py:{first}–{first + len(code) - 1}")


def test_the_three_ways_to_close_the_panel(page):
    run = open_graph(page, RunsPage(page).run_of("/simple"), SIMPLE)
    for close in [
        lambda: run.graph.card("price()").click(),
        lambda: run.panel.close.click(),
        lambda: page.mouse.click(*place_in(run.graph.area, 0.4, 0.85)),
    ]:
        wait_until_in_sight(page, run.graph)
        run.graph.card("price()").click()
        expect(run.panel.title).to_have_text("price()")
        wait_until_still(page)
        close()
        expect(run.panel.all).to_have_count(0)
        expect(run.graph.marked()).to_have_count(0)


def test_a_call_in_the_code_opens_that_very_call(page):
    run = open_graph(page, RunsPage(page).run_of("/twice"), TWICE)
    run.graph.card("twice()").click()
    expect(run.panel.title).to_have_text("twice()")
    run.panel.word(3, "price").click()  # price(5)
    expect(run.panel.title).to_have_text("price()")
    expect(run.panel.value("Returned")).to_have_text("15")
    expect(run.graph.marked()).to_have_text(["price()"])


def test_the_passes_of_a_loop_and_the_error_and_the_outside_calls(page, outside):
    runs = RunsPage(page)
    loop = open_graph(page, runs.runs.filter(has_text="/loop"), ["GET /loop", "loop()"])
    loop.graph.card("loop()").click()
    expect(loop.panel.title).to_have_text("loop()")
    value_box = point_at(page, loop.panel, 3, "square")
    expect(value_box.passes).to_have_count(5)
    expect(value_box.values).to_have_text("16")
    loop.panel.title.hover()
    loop.line.click()
    error = open_graph(page, runs.run_of("/error"), ROUTES["/error"])
    error.graph.card("broken()").click()
    expect(error.panel.value("Raised")).to_contain_text("ValueError: cannot use this")
    error.line.click()
    fetch = open_graph(page, runs.run_of("/outside"), ROUTES["/outside"])
    fetch.graph.card("fetch()").click()
    calls = fetch.panel.section("External calls")
    expect(calls).to_contain_text(f"localhost:{outside[0]}")
    calls.locator("summary").click()
    expect(calls).to_contain_text("GET /stock HTTP/1.1")


def test_two_open_runs_have_each_their_own_graph(page):
    runs = RunsPage(page)
    simple = open_graph(page, runs.run_of("/simple"), SIMPLE)
    simple.graph.card("price()").click()
    expect(simple.panel.value("Returned")).to_have_text("6")
    twice = open_graph(page, runs.run_of("/twice"), TWICE)
    twice.graph.card("price()").click()
    expect(twice.panel.value("Returned")).to_have_text("3")
    assert [len(run.graph.read()["cards"]) for run in [simple, twice]] == [4, 4]
    expect(simple.graph.card("simple()")).to_have_count(1)
    expect(twice.graph.card("twice()")).to_have_count(1)
    open_tab(simple, "Input")
    expect(twice.open_tab).to_contain_text("Execution graph")
