"""The pages Runs and Compare fit in every window, light and dark, with all their content: compares boxes, never images."""
import pytest
from playwright.sync_api import expect

from apps import running_app
from locators import RunsPage
from looks import box, boxes, cut_texts, is_dark, texts_over_another, visible_texts
from steps_api import wait_for_graph, wait_until_in_sight, wait_until_still
from steps_runs import compare, open_graph, open_run, open_runs, open_tab
from waiting import wait_until

WINDOWS = [
    (width, height, theme) for width, height in [(1024, 768), (1440, 900), (2560, 1440)] for theme in ["light", "dark"]
]
OUTSIDE = ["GET /outside", "outside()", "fetch()"]
CRASH = ["GET /crash", "crash()", "broken()"]


@pytest.fixture(scope="module")
def shop(outside, tmp_path_factory):
    with running_app("17_every_kind", tmp_path_factory.mktemp("data")) as app:
        for path in ["/handled", "/crash", "/items/" + "w" * 300, f"/outside?ports={outside[0]}"]:
            app.get(path)
        app.send("POST", "/json", json={"word " * 40: "long " * 400})
        app.get(f"/outside?ports={outside[1]}&times=3")
        yield app


@pytest.fixture(params=WINDOWS, ids=lambda window: "x".join(map(str, window)))
def page(shop, open_page, request):
    width, height, theme = request.param
    page = open_page(shop.dashboard, width=width, height=height, theme=theme)
    open_runs(page, 6)
    page.evaluate("document.fonts.ready")
    assert is_dark(page) == (theme == "dark")
    return page


def check_texts(page):
    page.mouse.move(0, 0)

    def still():
        before = visible_texts(page)
        wait_until_still(page)
        return before == visible_texts(page)

    wait_until(page, still, bool, "a page that does not move")
    assert texts_over_another(page) == []
    assert cut_texts(page) == []
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), "the page is wider than the window"


def is_across(page, element):
    place = box(element)
    return place["width"] > 0 and place["x"] >= 0 and place["x"] + place["width"] <= page.viewport_size["width"]


def test_the_list_fits(page):
    runs = RunsPage(page)
    check_texts(page)
    for name in ["All", "New", "Errors", "External"]:
        runs.chip(name).click(trial=True)
    for line in runs.runs.all():
        runs.compare(line).click(trial=True)
        assert is_across(page, runs.compare(line))
    runs.picked_route.click()
    for choice in runs.choices.all():
        choice.click(trial=True)
        assert is_across(page, choice)


@pytest.mark.parametrize("size", [(1024, 768), (1440, 900), (2560, 1440)])
def test_a_name_and_how_many_more_can_be_read(outside, start_app, open_page, size):
    app = start_app("17_every_kind")
    app.get("/five-errors")
    app.get(f"/outside?ports={outside[0]},{outside[1]},{outside[2]}")
    page = open_page(app.dashboard, width=size[0], height=size[1])
    names = open_runs(page, 2).names
    expect(names).to_have_count(2)  # 1 address of 3, 1 error of 5
    assert [place["width"] >= 20 for place in boxes(names)] == [True, True], "nothing of these names can be seen"
    assert names.last.evaluate("name => name.scrollWidth <= name.clientWidth"), "ValueError is cut"
    check_texts(page)


@pytest.mark.parametrize("tab", ["Input", "Returned", "New"])
def test_long_values_fit(page, tab):
    line = RunsPage(page).runs.nth(1)  # /json
    run = open_run(page, line)
    if tab != "Input":
        open_tab(run, tab)
    run.content.scroll_into_view_if_needed()
    check_texts(page)
    assert is_across(page, run.content)
    assert box(run.content)["height"] > 20


def test_an_error_and_an_outside_call_fit(page):
    runs = RunsPage(page)
    run = open_run(page, runs.run_of("/crash"), "Errors")
    run.entries.click()
    expect(run.value("Raised in")).to_have_text("broken()")
    run.content.scroll_into_view_if_needed()
    check_texts(page)
    run.line.click()
    run = open_run(page, runs.runs.first, "External calls")
    expect(run.entries).to_have_count(1)
    check_texts(page)


def test_the_graph_and_the_panel_fit(page):
    run = open_graph(page, RunsPage(page).runs.first, OUTSIDE)
    check_texts(page)
    run.graph.card("fetch()").click()
    expect(run.panel.title).to_have_text("fetch()")
    check_texts(page)
    for part in ["Execution", "Code", "External calls", "Returned"]:
        heading = run.panel.section(part).get_by_role("heading").first
        heading.scroll_into_view_if_needed()
        assert is_across(page, heading), part
    run.panel.close.click(trial=True)
    for title in ["Zoom out", "Zoom in", "Fit"]:
        run.graph.button(title).click(trial=True)


def test_a_comparison_fits_with_both_panels(page):
    runs = RunsPage(page)
    top, bottom = compare(page, runs.run_of("/crash"), runs.runs.first)
    for half, names in [(top, CRASH), (bottom, OUTSIDE)]:
        wait_for_graph(page, names, half.graph)
        wait_until_in_sight(page, half.graph)
    check_texts(page)
    for half, name in [(top, "broken()"), (bottom, "fetch()")]:
        half.graph.card(name).click()
        expect(half.panel.title).to_have_text(name)
    check_texts(page)
    for half, last in [(top, "Raised"), (bottom, "Returned")]:
        heading = half.panel.section(last).get_by_role("heading").first
        heading.scroll_into_view_if_needed()
        assert is_across(page, heading)
        half.panel.close.click(trial=True)
        for title in ["Zoom out", "Zoom in", "Fit"]:
            half.graph.button(title).click(trial=True)


def test_the_comparison_fits_again_when_the_window_changes(shop, open_page):
    page = open_page(shop.dashboard, width=2560, height=1440)
    runs = open_runs(page, 6)
    halves = compare(page, runs.run_of("/crash"), runs.runs.first)
    for width, height in [(1024, 768), (1440, 900), (2560, 1440), (1024, 768)]:
        page.set_viewport_size({"width": width, "height": height})
    for half, names in zip(halves, [CRASH, OUTSIDE]):
        wait_for_graph(page, names, half.graph)
        half.graph.button("Fit").click()
        wait_until_in_sight(page, half.graph)
    check_texts(page)
