"""The panel of a function: its execution, its code, its values, and the box that opens under the pointer."""
import re
import time

import pytest
from playwright.sync_api import expect

from apps import running_app
from expected import check_duration, clock_times_between
from locators import ApiPage, Graph, Panel
from looks import box, colour
from steps_api import open_api, point_at, run_route, source_of, wait_until_in_sight

PROJECT = "14_graph"


@pytest.fixture(scope="module")
def graphs(outside, tmp_path_factory):
    url = f"http://localhost:{outside[0]}"
    with running_app(PROJECT, tmp_path_factory.mktemp("data"), OUTSIDE_URL=url) as app:
        yield app


@pytest.fixture
def page(graphs, open_page):
    page = open_page(graphs.dashboard)
    open_api(page)
    return page


def open_panel(page, path, card, title=None, status=200, **values):
    run_route(page, path, status, **values)
    wait_until_in_sight(page)
    Graph(page).card(card).click()
    panel = Panel(page)
    expect(panel.title).to_have_text(title or card)
    return panel


# The parts


def test_the_title_the_place_and_the_code(page):
    panel = open_panel(page, "/cart/{quantity}", "total()", "Cart.total()", quantity="4")
    first, code = source_of(PROJECT, "Cart.total")
    expect(panel.place).to_contain_text(f"app.py:{first}–{first + len(code) - 1}")
    expect(panel.lines).to_have_count(len(code))
    assert panel.lines.all_text_contents() == code
    assert panel.first_line_number() == first
    expect(panel.fact("Function calls")).to_have_text("2")
    expect(panel.fact("Ran")).to_have_text("1 time")
    expect(panel.value("Returned")).to_have_text("6.0")
    panel.close.click()
    expect(panel.all).to_have_count(0)


def test_only_the_lines_that_ran_are_green(page):
    panel = open_panel(page, "/handled", "handled()")
    _, code = source_of(PROJECT, "handled")
    expect(panel.lines_that_ran).to_have_text(code[1:])
    assert colour(panel.lines_that_ran.first, "backgroundColor") == "green"
    panel.close.click()
    run_route(page, "/recursion")
    wait_until_in_sight(page)
    Graph(page).card("countdown()").click()
    expect(panel.title).to_have_text("countdown()")
    # The first call: it does not reach `return "zero"`.
    expect(panel.lines_that_ran).to_have_text(["if number == 0:", "return countdown(number - 1)"])


def test_an_error_raised_and_an_error_handled(page):
    panel = open_panel(page, "/error", "broken()", status=500)
    expect(panel.section("Execution")).to_contain_text("ValueError: cannot use this")
    expect(panel.value("Raised")).to_contain_text("ValueError: cannot use this")
    expect(panel.section("Returned")).to_have_count(0)
    first, code = source_of(PROJECT, "handled")
    run_route(page, "/handled")
    wait_until_in_sight(page)
    Graph(page).card("handled()").click()
    expect(panel.title).to_have_text("handled()")
    expect(panel.section("Execution")).to_contain_text("ValueError: cannot use that")
    expect(panel.section("Execution")).to_contain_text(f"line {first + 2}")
    expect(panel.value("Returned")).to_have_text("'saved'")


def test_a_generator_says_how_many_items_it_gave(page):
    panel = open_panel(page, "/generator", "numbers()")
    expect(panel.section("Yielded")).to_contain_text("5 items")
    expect(panel.section("Returned")).to_have_count(0)


def test_each_call_has_a_button_that_shows_it_in_the_whole_panel(page):
    panel = open_panel(page, "/twice", "price()")
    expect(panel.fact("Ran")).to_have_text("2 times")
    expect(panel.call_buttons).to_have_text(["1", "2"])
    expect(panel.value("Returned")).to_have_text("3")
    expect(point_at(page, panel, 0, "quantity").values).to_have_text("1")
    panel.title.hover()
    panel.call_buttons.nth(1).click()
    expect(panel.value("Returned")).to_have_text("15")
    expect(point_at(page, panel, 0, "quantity").values).to_have_text("5")


def test_at_most_60_buttons_for_the_calls(page):
    panel = open_panel(page, "/many-calls", "one_step()", times="100")
    expect(panel.fact("Ran")).to_have_text("100 times")
    expect(panel.call_buttons).to_have_count(60)
    panel.call_buttons.nth(9).click()
    expect(panel.value("Returned")).to_have_text("10")  # the tenth call gets 9


def test_the_panel_says_how_many_calls_there_are_past_60(page):
    panel = open_panel(page, "/many-calls", "one_step()", times="150")
    expect(panel.call_buttons).to_have_count(60)
    expect(panel.section("Execution")).to_contain_text("of 150")
    run_route(page, "/twice")
    wait_until_in_sight(page)
    Graph(page).card("price()").click()
    expect(panel.fact("Ran")).to_have_text("2 times")
    expect(panel.section("Execution")).not_to_contain_text("of 2")


def test_the_outside_calls_what_was_sent_and_what_came_back(page, outside):
    panel = open_panel(page, "/outside", "fetch()")
    address = f"localhost:{outside[0]}"
    first, _ = source_of(PROJECT, "fetch")
    expect(panel.fact("External calls")).to_have_text(address)
    calls = panel.section("External calls")
    expect(calls).to_contain_text(address)
    expect(calls).to_contain_text(f"line {first + 1}")
    expect(calls.get_by_text("GET /stock")).to_be_hidden()
    calls.locator("summary").click()
    expect(calls.get_by_text("GET /stock HTTP/1.1")).to_be_visible()
    expect(calls.get_by_text("Content-Type: application/json")).to_be_visible()
    expect(calls).to_contain_text("{}")
    panel.call_buttons.nth(1).click()
    calls.locator("summary").click()
    expect(calls.get_by_text("GET /prices HTTP/1.1")).to_be_visible()


# The pointer on the code


def test_the_value_of_a_variable_after_each_line(page):
    panel = open_panel(page, "/simple", "simple()")
    expect(point_at(page, panel, 1, "first").values).to_have_text("6")
    expect(point_at(page, panel, 2, "second").values).to_have_text("3.0")
    expect(point_at(page, panel, 3, "second").values).to_have_text("3.0")


def test_each_pass_of_a_loop_has_a_button_and_the_last_is_shown(page):
    panel = open_panel(page, "/loop", "loop()", times="5")
    value_box = point_at(page, panel, 3, "square")  # square = number * number
    expect(value_box.passes).to_have_text(["1", "2", "3", "4", "5"])
    expect(value_box.chosen_pass).to_have_text("5")
    expect(value_box.all).not_to_contain_text("first")
    expect(value_box.values).to_have_text("16")
    value_box.passes.nth(2).click()
    expect(value_box.values).to_have_text("4")
    expect(value_box.all).to_be_visible()
    expect(point_at(page, panel, 0, "times").values).to_have_text("5")


def test_at_most_20_buttons_for_the_passes(page):
    panel = open_panel(page, "/loop", "loop()", times="50")
    value_box = point_at(page, panel, 3, "square")
    expect(value_box.passes).to_have_count(20)
    expect(value_box.chosen_pass).to_have_text("20")
    expect(value_box.values).to_have_text(str(19 * 19))
    expect(value_box.all).to_contain_text("first 20 passes")


def test_a_call_in_the_code_shows_what_it_received_and_returned(page):
    panel = open_panel(page, "/simple", "simple()")
    value_box = point_at(page, panel, 2, "discount")
    expect(value_box.name).to_have_text("discount()")
    for text in ["Received", "total", "6", "rate", "0.5", "Returned", "3.0"]:
        expect(value_box.all).to_contain_text(text)


def test_a_call_that_failed_shows_its_error(page):
    panel = open_panel(page, "/error", "error()", status=500)
    value_box = point_at(page, panel, 2, "broken")
    expect(value_box.all).to_contain_text("Raised")
    expect(value_box.all).to_contain_text("ValueError: cannot use this")


def test_a_line_that_made_several_calls_has_a_button_for_each(page):
    panel = open_panel(page, "/many-calls", "many_calls()", times="4")
    value_box = point_at(page, panel, 3, "one_step")
    expect(value_box.passes).to_have_text(["1", "2", "3", "4"])
    value_box.passes.nth(1).click()
    expect(value_box.values.first).to_have_text("1")
    expect(value_box.values.last).to_have_text("2")


def test_a_click_on_a_call_opens_that_very_call_and_back_returns(page):
    panel = open_panel(page, "/twice", "twice()")
    expect(panel.back).to_be_hidden()
    panel.word(3, "price").click()  # the second call to price(), with 5
    expect(panel.title).to_have_text("price()")
    expect(panel.value("Returned")).to_have_text("15")
    panel.back.click()
    expect(panel.title).to_have_text("twice()")
    expect(panel.value("Returned")).to_have_text("'done'")


def test_back_returns_to_the_call_that_was_shown(page):
    panel = open_panel(page, "/recursion", "countdown()")
    panel.call_buttons.nth(2).click()  # countdown(2)
    expect(point_at(page, panel, 0, "number").values).to_have_text("2")
    panel.title.hover()
    panel.word(3, "countdown").click()
    expect(panel.back).to_be_visible()
    expect(point_at(page, panel, 0, "number").values).to_have_text("1")
    panel.back.click()
    expect(panel.back).to_be_hidden()
    expect(point_at(page, panel, 0, "number").values).to_have_text("2")


def test_the_box_stays_under_the_pointer_and_closes_when_it_leaves(page):
    panel = open_panel(page, "/loop", "loop()", times="5")
    value_box = point_at(page, panel, 3, "square")
    place = box(value_box.all)
    page.clock.install()  # the box waits a moment for the pointer to come: a slow machine must not take longer
    page.clock.pause_at(page.evaluate("Date.now() + 1000"))
    page.mouse.move(place["x"] + place["width"] / 2, place["y"] + place["height"] / 2, steps=5)
    page.clock.run_for(1000)
    page.clock.resume()
    value_box.passes.first.click()
    expect(value_box.values).to_have_text("0")
    panel.title.hover()
    expect(value_box.all).to_have_count(0)


@pytest.mark.parametrize("size", [(1024, 768), (1440, 900), (2560, 1440)])
def test_the_box_is_never_outside_the_window(graphs, open_page, size):
    page = open_page(graphs.dashboard, width=size[0], height=size[1])
    open_api(page)
    panel = open_panel(page, "/loop", "loop()", times="50")
    words = [(0, "times"), (1, "done"), (2, "number"), (3, "square"), (4, "square"), (5, "done")]
    for line, name in words:
        place = box(point_at(page, panel, line, name).all)
        assert place["x"] >= 0 and place["y"] >= 0, name
        assert place["x"] + place["width"] <= size[0] and place["y"] + place["height"] <= size[1], name


def test_the_time_of_the_run_and_of_a_function(page):
    sent = time.time()
    panel = open_panel(page, "/simple", "price()")
    received = time.time()
    shown = re.search(r"\d\d:\d\d:\d\d", panel.place.inner_text()).group()
    assert shown in clock_times_between(sent, received)
    check_duration(panel.fact("Time").inner_text(), 0, float("inf"))


def test_strange_and_very_long_values(start_app, open_page):
    page = open_page(start_app("16_answers").dashboard)
    open_api(page)
    panel = open_panel(page, "/strange-values", "look()")
    value_box = point_at(page, panel, 0, "value")
    for text in ["🍎", "مرحبا", "<b>bold</b>", "<script>window.attacked = true</script>"]:
        expect(value_box.all).to_contain_text(text)
    value_box = point_at(page, panel, 0, "long")
    shown = value_box.all.inner_text()
    hidden = 10_000 - shown.count("z")
    assert hidden == 0 or f"{hidden:,}" in shown, "it does not say how many characters are missing"
    assert page.evaluate("window.attacked") is None


def test_a_new_run_does_not_leave_the_panel_of_the_old_one(page):
    panel = open_panel(page, "/twice", "price()")
    expect(panel.value("Returned")).to_have_text("3")
    run_route(page, "/simple")
    wait_until_in_sight(page)
    Graph(page).card("price()").click()
    expect(panel.fact("Ran")).to_have_text("1 time")
    expect(panel.value("Returned")).to_have_text("6")
    expect(ApiPage(page).open_route).to_contain_text("/simple")
