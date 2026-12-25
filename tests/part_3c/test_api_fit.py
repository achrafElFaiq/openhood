"""The API page fits in every window, light and dark, with all its content: compares boxes, never images."""
import pytest
from playwright.sync_api import expect

from apps import running_app
from locators import ApiPage, Graph, Panel
from looks import box, cut_texts, is_dark, texts_over_another, visible_texts
from steps_api import (
    open_api,
    open_route,
    run_route,
    source_of,
    wait_for_graph,
    wait_until_in_sight,
    wait_until_still,
)
from waiting import wait_until

WINDOWS = [
    (width, height, theme) for width, height in [(1024, 768), (1440, 900), (2560, 1440)] for theme in ["light", "dark"]
]
FETCH = ["GET /outside", "outside()", "fetch()"]


@pytest.fixture(scope="module")
def documented(tmp_path_factory):
    with running_app("12_documented", tmp_path_factory.mktemp("data")) as app:
        yield app


@pytest.fixture(scope="module")
def forms(tmp_path_factory):
    with running_app("13_forms", tmp_path_factory.mktemp("data")) as app:
        yield app


@pytest.fixture(scope="module")
def graphs(outside, tmp_path_factory):
    url = f"http://localhost:{outside[0]}"
    with running_app("14_graph", tmp_path_factory.mktemp("data"), OUTSIDE_URL=url) as app:
        yield app


@pytest.fixture(params=WINDOWS, ids=lambda window: "x".join(map(str, window)))
def window(request):
    return request.param


def open_in(open_page, app, window):
    width, height, theme = window
    page = open_page(app.dashboard, width=width, height=height, theme=theme)
    open_api(page)
    page.evaluate("document.fonts.ready")
    assert is_dark(page) == (theme == "dark")
    return page


def is_inside(page, element):
    place, size = box(element), page.viewport_size
    return (
        place["width"] > 0
        and place["x"] >= 0
        and place["y"] >= 0
        and place["x"] + place["width"] <= size["width"]
        and place["y"] + place["height"] <= size["height"]
    )


def check_texts(page):
    page.mouse.move(0, 0)
    wait_until_texts_are_still(page)
    assert texts_over_another(page) == []
    assert cut_texts(page) == []


def wait_until_texts_are_still(page):
    """The end of the scrolls and of the movements: every text at the same place twice."""

    def still():
        before = visible_texts(page)
        page.evaluate("() => new Promise(done => requestAnimationFrame(() => requestAnimationFrame(done)))")
        wait_until_still(page)
        return before == visible_texts(page)

    wait_until(page, still, bool, "a page that does not move")


def test_the_list_and_the_documentation_fit(documented, open_page, window):
    page = open_in(open_page, documented, window)
    api = open_route(page, "POST", "/animals")
    check_texts(page)
    for line in [api.route_lines.first, api.route_lines.last, api.schema("Wide").locator("summary").first]:
        line.scroll_into_view_if_needed()
        assert is_inside(page, line)
    for text in ["Example Value", "Schema"]:
        api.documentation.get_by_role("button", name=text).first.click(trial=True)
    api.run.click(trial=True)
    api.filter.click(trial=True)
    api.route("GET", "/from-a-library").scroll_into_view_if_needed()  # its summary is long
    check_texts(page)


def test_the_whole_form_can_be_reached(forms, open_page, window):
    page = open_in(open_page, forms, window)
    api = open_route(page, "GET", "/query")
    for name in ["text", "optional", "count", "words", "size", "needed_size", "flag"]:
        api.field(name).click(trial=True)
        assert is_inside(page, api.field(name)), name
        assert box(api.field(name))["width"] >= 100, f"{name} is too small to type in"
    check_texts(page)
    api = open_route(page, "POST", "/order")
    api.body.scroll_into_view_if_needed()
    assert box(api.body)["width"] >= 200 and box(api.body)["height"] >= 60
    check_texts(page)


def test_the_graph_the_answer_and_the_form_fit_together(graphs, open_page, window):
    page = open_in(open_page, graphs, window)
    api = run_route(page, "/gather")
    names = ["GET /gather", "gather()", "left()", "middle()", "right()", "wait_for_the_others()"]
    wait_for_graph(page, names)
    wait_until_in_sight(page)
    check_texts(page)
    for element in [api.answer_status, api.answer_time, api.answer_body]:
        element.scroll_into_view_if_needed()
        assert is_inside(page, element)
    for title in ["Zoom out", "Zoom in", "Fit"]:
        Graph(page).button(title).click(trial=True)
    api.back_to_documentation.click(trial=True)


def test_the_panel_fits_with_all_its_parts(graphs, open_page, window):
    page = open_in(open_page, graphs, window)
    run_route(page, "/outside")
    wait_for_graph(page, FETCH)
    wait_until_in_sight(page)
    Graph(page).card("fetch()").click()
    panel = Panel(page)
    expect(panel.title).to_have_text("fetch()")
    check_texts(page)
    _, code = source_of("14_graph", "fetch")
    expect(panel.lines).to_have_count(len(code))
    for part in ["Execution", "Code", "External calls", "Returned"]:
        heading = panel.section(part).get_by_role("heading").first
        heading.scroll_into_view_if_needed()
        assert is_inside(page, heading), part
    for button in [panel.close, *panel.call_buttons.all()]:
        button.click(trial=True)


def test_the_page_fits_again_when_the_window_changes(graphs, open_page):
    page = open_in(open_page, graphs, (2560, 1440, "light"))
    api = run_route(page, "/simple")
    names = ["GET /simple", "simple()", "price()", "discount()"]
    wait_for_graph(page, names)
    for width, height in [(1024, 768), (1440, 900), (2560, 1440), (1024, 768)]:
        page.set_viewport_size({"width": width, "height": height})
    wait_for_graph(page, names)
    Graph(page).button("Fit").click()
    wait_until_in_sight(page)
    check_texts(page)
    expect(ApiPage(page).open_route).to_contain_text("/simple")
    api.run.click(trial=True)


def test_very_long_names_push_nothing_out(start_app, open_page, window):
    page = open_in(open_page, start_app("05_strange_texts"), window)
    api = open_route(page, "GET", "/long/".ljust(300, "p"))
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    api.run.click()
    expect(api.answer_status).to_be_visible()
    expect(api.run).to_be_visible()
    wait_until_in_sight(page)
    check_texts(page)
