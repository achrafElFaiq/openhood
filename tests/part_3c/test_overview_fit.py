"""The Overview fits in every window, light and dark: compares boxes, never images."""
from urllib.parse import quote

import pytest
from playwright.sync_api import expect

from apps import running_app
from locators import Overview, TopBar
from looks import box, boxes, cut_texts, texts_over_another
from waiting import wait_for_runs

WINDOWS = [(1024, 768, "light"), (1440, 900, "dark"), (2560, 1440, "light")]
LONG_PATH = "/long/".ljust(300, "p")


@pytest.fixture(scope="module")
def shop(outside, tmp_path_factory):
    urls = {"OUTSIDE_URL": f"http://localhost:{outside[0]}", "OUTSIDE_URL_2": f"http://localhost:{outside[1]}"}
    with running_app("01_shop", tmp_path_factory.mktemp("data"), **urls) as app:
        for path in ["/items", "/items/4", "/crash", "/handled", "/stock", "/pay", "/items/wrong"]:
            app.get(path, 2)
        yield app


@pytest.fixture(scope="module")
def strange(tmp_path_factory):
    with running_app("05_strange_texts", tmp_path_factory.mktemp("data")) as app:
        for path in [LONG_PATH, "/<b>bold</b>", "/\"quotes\"&'more'", "/été"]:
            app.get(quote(path))
        yield app


def open_overview(open_page, app, runs, window):
    width, height, theme = window
    page = open_page(app.dashboard, width=width, height=height, theme=theme)
    wait_for_runs(Overview(page), runs)
    page.evaluate("document.fonts.ready")
    return page


def boxes_out_of_the_window(page):
    """The numbers, the parts and the title that go past the left or the right of the window."""
    width = page.viewport_size["width"]
    overview = Overview(page)
    out = []
    for name, elements in [("numbers", overview.numbers), ("parts", overview.sections), ("theme", TopBar(page).theme)]:
        for number, place in enumerate(boxes(elements), start=1):
            if place["x"] < 0 or place["x"] + place["width"] > width:
                out.append(f"{name}, number {number}")
    return out


@pytest.mark.parametrize("window", WINDOWS)
def test_no_text_over_another(shop, open_page, window):
    page = open_overview(open_page, shop, 14, window)
    assert texts_over_another(page) == []
    assert boxes_out_of_the_window(page) == []


@pytest.mark.parametrize("window", WINDOWS)
def test_every_run_has_its_dot(shop, open_page, window):
    overview = Overview(open_overview(open_page, shop, 14, window))
    expect(overview.dots()).to_have_count(14)
    for dot in overview.dots().all():
        expect(dot).to_be_visible()


@pytest.mark.parametrize("window", WINDOWS)
def test_every_button_and_every_line_can_be_reached(shop, open_page, window):
    page = open_overview(open_page, shop, 14, window)
    overview = Overview(page)
    for element in [
        *overview.all.get_by_role("button").all(),
        *overview.errors().all(),
        *overview.external().all(),
        *overview.news().all(),
        TopBar(page).theme,
    ]:
        element.click(trial=True)  # scrolls to it, and checks that nothing is over it


@pytest.mark.parametrize("window", WINDOWS)
def test_a_text_that_is_cut_is_whole_under_the_pointer(shop, open_page, window):
    page = open_overview(open_page, shop, 14, window)
    assert cut_texts(page) == []


@pytest.mark.parametrize("window", WINDOWS)
def test_very_long_texts_push_nothing_out_of_the_page(strange, open_page, window):
    page = open_overview(open_page, strange, 4, window)
    assert boxes_out_of_the_window(page) == []
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    version = box(Overview(page).head.get_by_text("1<2", exact=True))
    assert version["x"] + version["width"] <= window[0], "the title pushed the version out of the page"


def test_a_very_long_title_or_path_is_whole_under_the_pointer(strange, open_page):
    page = open_overview(open_page, strange, 4, (1440, 900, "light"))
    assert cut_texts(page) == []


def test_the_page_fits_again_when_the_window_changes(shop, open_page):
    page = open_overview(open_page, shop, 14, (2560, 1440, "light"))
    for width, height in [(1024, 768), (1440, 900), (2560, 1440)] * 3:
        page.set_viewport_size({"width": width, "height": height})
    page.set_viewport_size({"width": 1024, "height": 768})
    expect(Overview(page).dots()).to_have_count(14)
    assert texts_over_another(page) == []
    assert boxes_out_of_the_window(page) == []
