"""Compare: how two runs are picked, what the page shows, what a click in one half does, how it closes."""
import pytest
from playwright.sync_api import expect

from apps import running_app
from expected import DURATION
from locators import CompareHalf, RunsPage, TopBar
from looks import centers, colour
from steps_api import cards_by_name, out_of_sight, point_at, wait_for_graph, wait_until_in_sight, wait_until_still
from steps_runs import compare, open_run, open_runs, words
from waiting import wait_until

SIMPLE = ["GET /simple", "simple()", "price()", "discount()"]
TWICE = ["GET /twice", "twice()", "price()", "discount()"]
ERROR = ["GET /error", "error()", "price()", "broken()"]


@pytest.fixture(scope="module")
def graphs(outside, tmp_path_factory):
    with running_app("14_graph", tmp_path_factory.mktemp("data"), OUTSIDE_URL=f"http://localhost:{outside[0]}") as app:
        for path in ["/loop?times=2", "/loop?times=5", "/error", "/twice", "/simple"]:
            app.get(path)
        yield app


@pytest.fixture
def page(graphs, open_page):
    page = open_page(graphs.dashboard)
    open_runs(page, 5)
    return page


def show(page, half, names):
    wait_for_graph(page, names, half.graph)
    wait_until_in_sight(page, half.graph)


@pytest.fixture
def halves(page):
    """/twice on top, /simple below."""
    runs = RunsPage(page)
    top, bottom = compare(page, runs.run_of("/twice"), runs.run_of("/simple"))
    show(page, top, TWICE)
    show(page, bottom, SIMPLE)
    return top, bottom


def buttons(runs):
    return [run["button"] for run in runs.read()]


# Picking


def test_picking_a_run_then_cancel(page):
    runs = RunsPage(page)
    for cancel in [lambda: runs.compare(runs.run_of("/error")).click(), lambda: page.keyboard.press("Escape")]:
        runs.compare(runs.run_of("/error")).click()
        wait_until(
            page,
            lambda: buttons(runs),
            lambda now: now == ["Compare with", "Compare with", "Cancel", "Compare with", "Compare with"],
            "Cancel on the run that was picked, Compare with on the others",
        )
        expect(runs.open_run).to_have_count(0)
        cancel()
        wait_until(page, lambda: buttons(runs), lambda now: now == ["Compare"] * 5, "as before")
    expect(TopBar(page).tab("Compare")).to_have_count(0)


def test_a_click_on_the_line_picks_the_second_run(page):
    runs = RunsPage(page)
    runs.compare(runs.run_of("/simple")).click()
    runs.run_of("/twice").get_by_text("/twice", exact=True).click()
    expect(TopBar(page).open_tabs).to_contain_text(["Compare"])
    show(page, CompareHalf(page, 0), SIMPLE)
    show(page, CompareHalf(page, 1), TWICE)


def test_a_run_can_be_picked_then_found_with_a_filter(page):
    runs = RunsPage(page)
    runs.compare(runs.run_of("/simple")).click()
    runs.chip("Errors").click()
    expect(runs.runs).to_have_count(1)
    expect(runs.compare(runs.run_of("/error"))).to_have_text("Compare with")
    runs.compare(runs.run_of("/error")).click()
    show(page, CompareHalf(page, 0), SIMPLE)
    show(page, CompareHalf(page, 1), ERROR)


# The page


def test_each_half_has_the_head_and_the_graph_of_its_run(page):
    runs = RunsPage(page)
    lines = {run["called"]: run for run in runs.read()}
    top, bottom = compare(page, runs.run_of("/error"), runs.run_of("/simple"))
    show(page, top, ERROR)
    show(page, bottom, SIMPLE)
    for half, path, status in [(top, "/error", "500"), (bottom, "/simple", "200")]:
        line = lines[path]
        assert words(half.head).split(" ", 4) == ["GET", path, line["time"], status, line["duration"]]
        assert DURATION.fullmatch(line["duration"])
    assert cards_by_name(top.graph.read())["broken()"]["number"] == "3"
    wait_until(page, lambda: colour(top.graph.card("broken()"), "borderTopColor"), lambda name: name == "red", "red")
    assert colour(bottom.graph.card("price()"), "borderTopColor") == "green"
    assert top.all.bounding_box()["y"] < bottom.all.bounding_box()["y"]


def test_two_runs_of_the_same_route_keep_their_own_values(page):
    runs = RunsPage(page)
    newer, older = (runs.runs.filter(has_text="/loop").nth(place) for place in [0, 1])
    top, bottom = compare(page, older, newer)
    for half, times in [(top, "2"), (bottom, "5")]:
        show(page, half, ["GET /loop", "loop()"])
        half.graph.card("loop()").click()
        expect(half.panel.value("Returned")).to_have_text(times)
    expect(top.panel.value("Returned")).to_have_text("2")


def test_two_runs_with_the_same_content(start_app, open_page):
    app = start_app("14_graph")
    app.get("/simple", 2)
    page = open_page(app.dashboard)
    runs = open_runs(page, 2)
    top, bottom = compare(page, runs.runs.nth(0), runs.runs.nth(1))
    for half in [top, bottom]:
        show(page, half, SIMPLE)
        half.graph.card("price()").click()
        expect(half.panel.value("Returned")).to_have_text("6")
        expect(half.graph.marked()).to_have_text(["price()"])


def test_the_same_two_runs_the_other_way_round(page, halves):
    TopBar(page).tab("Runs").click()
    runs = RunsPage(page)
    top, bottom = compare(page, runs.run_of("/simple"), runs.run_of("/twice"))
    show(page, top, SIMPLE)
    show(page, bottom, TWICE)


# One half does not change the other


def test_each_half_has_its_own_panel(page, halves):
    top, bottom = halves
    top.graph.card("price()").click()
    expect(top.panel.title).to_have_text("price()")
    expect(bottom.panel.all).to_have_count(0)
    top.panel.call_buttons.nth(1).click()
    expect(top.panel.value("Returned")).to_have_text("15")
    bottom.graph.card("discount()").click()
    expect(bottom.panel.value("Returned")).to_have_text("3.0")
    expect(top.panel.title).to_have_text("price()")
    expect(top.panel.value("Returned")).to_have_text("15")
    expect(point_at(page, bottom.panel, 0, "total").values).to_have_text("6")
    bottom.panel.close.click()
    expect(bottom.panel.all).to_have_count(0)
    expect(top.panel.value("Returned")).to_have_text("15")


def test_a_call_in_the_code_stays_in_its_half(page, halves):
    top, bottom = halves
    top.graph.card("twice()").click()
    expect(top.panel.title).to_have_text("twice()")
    top.panel.word(3, "price").click()  # price(5)
    expect(top.panel.title).to_have_text("price()")
    expect(top.panel.value("Returned")).to_have_text("15")
    expect(top.graph.marked()).to_have_text(["price()"])
    expect(bottom.panel.all).to_have_count(0)


def width(half):
    return half.graph.read()["cards"][0]["box"]["width"]


@pytest.mark.parametrize("moved", [0, 1], ids=["the top one", "the bottom one"])
def test_moving_one_half_moves_only_this_one(page, halves, moved):
    half, other = halves[moved], halves[1 - moved]
    still = centers(other.graph.cards)
    before = width(half)
    half.graph.button("Zoom in").click()
    bigger = wait_until(page, lambda: width(half), lambda now: now > before * 1.02, "bigger")
    half.graph.button("Zoom out").click()
    wait_until(page, lambda: width(half), lambda now: now < bigger * 0.98, "smaller")
    wait_until_still(page)
    before = width(half)
    page.mouse.move(*centers(half.graph.card("price()"))[0])
    page.mouse.wheel(0, -60)
    wait_until(page, lambda: width(half), lambda now: now > before * 1.02, "bigger with the wheel")
    wait_until_still(page)
    places = centers(half.graph.cards)
    area = half.graph.area.bounding_box()
    x, y = area["x"] + area["width"] * 0.4, area["y"] + area["height"] * 0.9
    page.mouse.move(x, y)
    page.mouse.down()
    page.mouse.move(x - 40, y - 30, steps=4)
    page.mouse.up()
    wait_until_still(page)
    steps = {(round(a - c), round(b - d)) for (a, b), (c, d) in zip(centers(half.graph.cards), places)}
    assert steps == {(-40, -30)}
    for _ in range(8):
        half.graph.button("Zoom in").click()
    wait_until(page, lambda: out_of_sight(page, half.graph), lambda names: names != [], "too big to be in sight")
    half.graph.button("Fit").click()
    wait_until_in_sight(page, half.graph)
    assert centers(other.graph.cards) == still, "the other half moved"


# Leaving and coming back


def test_another_page_then_the_same_comparison(page, halves, graphs):
    top, bottom = halves
    top.graph.card("price()").click()
    expect(top.panel.title).to_have_text("price()")
    for name in ["Overview", "API", "Map", "Runs"]:
        TopBar(page).tab(name).click()
        expect(TopBar(page).open_tabs).to_have_text([name])
        expect(top.all).to_be_hidden()
        TopBar(page).tab("Compare").click()
        wait_for_graph(page, TWICE, top.graph)
        wait_for_graph(page, SIMPLE, bottom.graph)


def test_the_cross_closes_the_comparison_and_opens_runs(page, halves):
    TopBar(page).close_compare.click()
    expect(TopBar(page).open_tabs).to_have_text(["Runs"])
    expect(TopBar(page).tab("Compare")).to_have_count(0)
    runs = RunsPage(page)
    wait_until(page, lambda: buttons(runs), lambda now: now == ["Compare"] * 5, "no run is picked any more")
    top, bottom = compare(page, runs.run_of("/error"), runs.run_of("/twice"))
    show(page, top, ERROR)
    show(page, bottom, TWICE)


def test_the_cross_from_another_page_leaves_this_page_open(page, halves):
    TopBar(page).tab("Overview").click()
    expect(TopBar(page).open_tabs).to_have_text(["Overview"])
    TopBar(page).close_compare.click()
    expect(TopBar(page).tab("Compare")).to_have_count(0)
    expect(TopBar(page).open_tabs).to_have_text(["Overview"])


def test_new_runs_do_not_change_the_comparison_nor_the_pick(start_app, open_page):
    app = start_app("14_graph")
    app.get("/twice")
    app.get("/simple")
    page, other = open_page(app.dashboard), open_page(app.dashboard)
    runs, seen = open_runs(page, 2), open_runs(other, 2)
    runs.compare(runs.run_of("/twice")).click()
    app.get("/loop")
    expect(runs.runs).to_have_count(3)
    assert buttons(runs) == ["Compare with", "Compare with", "Cancel"]
    runs.compare(runs.run_of("/simple")).click()
    top, bottom = CompareHalf(page, 0), CompareHalf(page, 1)
    show(page, top, TWICE)
    show(page, bottom, SIMPLE)
    app.get("/error", 3)
    expect(seen.runs).to_have_count(6)
    expect(TopBar(other).tab("Compare")).to_have_count(0)  # the other page compares nothing
    TopBar(page).tab("Runs").click()
    expect(runs.runs).to_have_count(6)
    TopBar(page).tab("Compare").click()
    wait_for_graph(page, TWICE, top.graph)
    wait_for_graph(page, SIMPLE, bottom.graph)


def test_a_run_that_was_refused_has_no_function(start_app, open_page):
    app = start_app("17_every_kind")
    app.send("POST", "/order", json={"name": "x"})
    app.send("POST", "/order", json={"name": "x", "quantity": 1, "address": {"street": "s", "number": 1}})
    page = open_page(app.dashboard)
    runs = open_runs(page, 2)
    top, bottom = compare(page, runs.runs.nth(1), runs.runs.nth(0))
    show(page, bottom, ["POST /order", "order()"])
    expect(top.head).to_contain_text("422")
    expect(top.graph.card("order()")).to_have_count(0)


def test_an_open_run_stays_open_after_a_comparison(page):
    runs = RunsPage(page)
    run = open_run(page, runs.run_of("/simple"), "Returned")
    compare(page, runs.run_of("/error"), runs.run_of("/twice"))
    TopBar(page).close_compare.click()
    expect(run.open_tab).to_contain_text("Returned")
