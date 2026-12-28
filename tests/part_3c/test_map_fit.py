"""The Map fits in every window, light and dark, with all its content, also with very long and strange names."""
from urllib.parse import quote

import pytest
from playwright.sync_api import expect

from apps import running_app
from locators import Overview
from looks import box, cut_texts, is_dark, texts_over_another, visible_texts
from steps_api import wait_for_graph, wait_until_in_sight, wait_until_still
from steps_map import open_map, open_panel, open_route_map
from waiting import wait_for_runs, wait_until

WINDOWS = [
    (width, height, theme) for width, height in [(1024, 768), (1440, 900), (2560, 1440)] for theme in ["light", "dark"]
]
ROAD = ["road()", "left()", "right()", "deeper()"]
FAIL = ["fail()", "check()"]
LONG = "a_function_with_a_very_long_name_that_says_everything_it_does_and_even_more_than_what_it_does_in_the_end()"
STRANGE = ["strange_route()", "مرحبا()", LONG, "a_refusal()"]
STRANGE_PATH = "/<b>strange</b>/{word}"
STRANGE_ERROR = "ÉchecTrèsLongEtTrèsPrécisDeLaValidationDuFormulaireDeCommande"


@pytest.fixture(scope="module")
def paths(outside, tmp_path_factory):
    with running_app("19_paths", tmp_path_factory.mktemp("data")) as app:
        for path in ["/road/left", "/road/right", "/road/nowhere", f"/tags?port={outside[0]}"]:
            app.get(path)
        for name in ["ok", "ValueError", "KeyError", "TypeError", "IndexError", "LookupError", "OSError", "EOFError"]:
            app.get(f"/fail/{name}")
        yield app


@pytest.fixture(scope="module")
def strange(tmp_path_factory):
    with running_app("21_strange_functions", tmp_path_factory.mktemp("data")) as app:
        for word in ["fine", "fail"]:
            app.get(quote(f"/<b>strange</b>/{word}"))
        yield app


@pytest.fixture(params=WINDOWS, ids=lambda window: "x".join(map(str, window)))
def window(request):
    return request.param


def open_in(open_page, app, window):
    width, height, theme = window
    page = open_page(app.dashboard, width=width, height=height, theme=theme)
    wait_for_runs(Overview(page), len(app.answers))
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


def test_the_routes_the_map_and_its_buttons_fit(paths, open_page, window):
    page = open_in(open_page, paths, window)
    map_page = open_route_map(page, "/road/{word}", ROAD)
    check_texts(page)
    for route in map_page.routes.all():
        route.click(trial=True)
        assert is_across(page, route)
    for title in ["Zoom out", "Zoom in", "Fit"]:
        map_page.graph.button(title).click(trial=True)
        assert is_across(page, map_page.graph.button(title))
    assert min(card["box"]["width"] for card in map_page.graph.read()["cards"]) >= 60, "the cards are too small to be read"


def test_the_panel_fits_with_all_its_parts(paths, open_page, window):
    page = open_in(open_page, paths, window)
    map_page = open_route_map(page, "/fail/{name}", FAIL)
    panel = open_panel(page, "check()")
    wait_until_in_sight(page, map_page.graph)
    check_texts(page)
    panel.line("Errors", "KeyError").click()
    for part in ["Errors", "Last calls"]:
        panel.more(part).click()
    for part in ["Time", "Receives", "Returns", "Called by", "Errors", "Last calls"]:
        heading = panel.section(part).get_by_role("heading")
        heading.scroll_into_view_if_needed()
        assert is_across(page, heading), part
        check_texts(page)
    panel.close.click(trial=True)


def test_tags_of_errors_and_addresses_fit(paths, open_page, window):
    page = open_in(open_page, paths, window)
    names = ["tags()", *(f"tagged_{number}()" for number in range(6))]
    map_page = open_route_map(page, "/tags", names)
    check_texts(page)
    for number in range(6):
        address, error = map_page.address_tag(f"tagged_{number}()"), map_page.error_tag(f"tagged_{number}()")
        for tag in [address, error]:
            assert is_across(page, tag) and box(tag)["width"] > 10
        assert box(address)["x"] + box(address)["width"] <= box(error)["x"], "a tag over the other one"


def test_strange_and_very_long_names(strange, open_page, window):
    page = open_in(open_page, strange, window)
    map_page = open_route_map(page, STRANGE_PATH, STRANGE)
    check_texts(page)
    assert [LONG, "app.py"] in map_page.titles()
    assert STRANGE_ERROR in map_page.error_tag("a_refusal()").get_attribute("title")
    panel = open_panel(page, "a_refusal()")
    wait_until_in_sight(page, map_page.graph)
    check_texts(page)
    panel.line("Errors", STRANGE_ERROR).click()
    expect(panel.detail("Message")).to_have_text("<script>window.attacked = true</script>")
    open_panel(page, LONG)
    wait_until_in_sight(page, map_page.graph)
    check_texts(page)
    open_panel(page, "مرحبا()")
    panel.line("Receives", "été").click()
    for name in ["<b>key</b>", "🍎"]:
        expect(panel.line("Receives", name)).to_be_visible()
    assert page.evaluate("window.attacked") is None


def test_a_long_line_of_code_can_be_read_to_its_end(strange, open_page):
    """No part cut without a way to see it: scroll, or the whole text under the pointer."""
    page = open_in(open_page, strange, (1440, 900, "light"))
    open_route_map(page, STRANGE_PATH, STRANGE)
    panel = open_panel(page, "a_refusal()")
    panel.line("Errors", STRANGE_ERROR).click()
    panel.detail("Line").scroll_into_view_if_needed()
    check_texts(page)


def test_the_map_fits_again_when_the_window_changes(paths, open_page):
    page = open_in(open_page, paths, (2560, 1440, "light"))
    map_page = open_route_map(page, "/road/{word}", ROAD)
    for width, height in [(1024, 768), (1440, 900), (2560, 1440), (1024, 768)]:
        page.set_viewport_size({"width": width, "height": height})
    wait_for_graph(page, ["GET /road/{word}", *ROAD], map_page.graph)
    map_page.graph.button("Fit").click()
    wait_until_in_sight(page, map_page.graph)
    check_texts(page)


def test_300_routes_can_all_be_reached(start_app, open_page):
    app = start_app("04_many_routes")
    app.get("/route/300")
    page = open_in(open_page, app, (1024, 768, "light"))
    map_page = open_map(page)
    expect(map_page.routes).to_have_count(300)
    expect(map_page.open_route).to_contain_text("/route/300")
    map_page.route("GET", "/route/001").click()
    expect(map_page.nothing).to_be_visible()
