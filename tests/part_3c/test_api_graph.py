"""The graph of a run: which functions, in which order, who called whom, and how it moves."""
import pytest
from playwright.sync_api import expect

from apps import running_app
from expected import check_duration
from locators import ApiPage, Graph, Panel, TopBar
from looks import centers, colour
from steps_api import (
    cards_by_name,
    open_api,
    open_route,
    out_of_sight,
    run_route,
    wait_for_answer,
    wait_for_graph,
    wait_until_in_sight,
    wait_until_still,
)
from waiting import wait_until


@pytest.fixture(scope="module")
def graphs(outside, tmp_path_factory):
    url = f"http://localhost:{outside[0]}"
    with running_app("14_graph", tmp_path_factory.mktemp("data"), OUTSIDE_URL=url) as app:
        yield app


@pytest.fixture
def page(graphs, open_page):
    page = open_page(graphs.dashboard)
    open_api(page)
    return page


# For each route, from its code: each function with its number, and who calls whom.
ROUTES = {
    "/alone": ({"alone()": "1"}, []),
    "/simple": (
        {"simple()": "1", "price()": "2", "discount()": "3"},
        [("simple()", "price()"), ("simple()", "discount()")],
    ),
    "/twice": (
        {"twice()": "1", "price()": "2·4", "discount()": "3"},
        [("twice()", "price()"), ("twice()", "discount()")],
    ),
    "/recursion": (
        {"recursion()": "1", "countdown()": "2·3+"},
        [("recursion()", "countdown()"), ("countdown()", "countdown()")],
    ),
    "/ping-pong": (
        {"ping_pong()": "1", "ping()": "2·4+", "pong()": "3·5+"},
        [("ping_pong()", "ping()"), ("ping()", "pong()"), ("pong()", "ping()")],
    ),
    "/generator": ({"generator()": "1", "numbers()": "2"}, [("generator()", "numbers()")]),
    "/outside": ({"outside()": "1", "fetch()": "2·3"}, [("outside()", "fetch()")]),
    "/handled": ({"handled()": "1", "broken()": "2"}, [("handled()", "broken()")]),
}


@pytest.mark.parametrize("path", ROUTES)
def test_the_functions_their_order_and_who_called_whom(page, path):
    numbers, links = ROUTES[path]
    run_route(page, path)
    drawn = wait_for_graph(page, [f"GET {path}", *numbers])
    assert {card["name"]: card["number"] for card in drawn["cards"][1:]} == numbers
    route_function = next(iter(numbers))
    assert sorted(map(tuple, drawn["links"])) == sorted([(f"GET {path}", route_function), *links])


@pytest.mark.parametrize(
    "path, status, values, how_many",
    [
        ("/twice", 200, {}, {"price()": 2, "discount()": 1}),
        ("/recursion", 200, {}, {"countdown()": 5}),
        ("/ping-pong", 200, {}, {"ping()": 4, "pong()": 3}),
        ("/many-calls", 200, {"times": "1000"}, {"one_step()": 1000}),
        ("/outside", 200, {}, {"fetch()": 2}),
    ],
)
def test_a_card_says_how_many_times_its_function_ran(page, path, status, values, how_many):
    run_route(page, path, status, **values)
    names = [f"GET {path}", path[1:].replace("-", "_") + "()", *how_many]
    drawn = cards_by_name(wait_for_graph(page, names))
    for name, times in how_many.items():
        text, separator, duration = drawn[name]["line"].rpartition(" · ")
        assert text == ("" if times == 1 else f"{times} ×")
        check_duration(duration, 0, float("inf"))


def test_the_card_of_the_route_has_its_status_and_its_time(page):
    run_route(page, "/refused", 418)
    route = cards_by_name(wait_for_graph(page, ["GET /refused", "refused()"]))["GET /refused"]
    status, time = route["line"].split(" · ")
    assert status == "418"
    assert time == ApiPage(page).answer_time.inner_text()


def test_only_a_function_that_calls_outside_says_external(page):
    run_route(page, "/outside")
    drawn = wait_for_graph(page, ["GET /outside", "outside()", "fetch()"])
    assert [card["name"] for card in drawn["cards"] if card["external"]] == ["fetch()"]


def test_a_function_called_through_a_library(page):
    run_route(page, "/library")
    drawn = wait_for_graph(page, ["GET /library", "library()", "pydantic", "check_size()"])
    assert [card["name"] for card in drawn["cards"] if card["library"]] == ["pydantic"]
    assert ["library()", "pydantic"] in drawn["links"] and ["pydantic", "check_size()"] in drawn["links"]


def test_a_background_task_is_on_the_graph(page):
    run_route(page, "/background")
    drawn = cards_by_name(wait_for_graph(page, ["GET /background", "background()", "send_mail()"]))
    assert (drawn["background()"]["number"], drawn["send_mail()"]["number"]) == ("1", "2")


def test_functions_that_run_at_the_same_time_share_a_number(page):
    run_route(page, "/gather")
    names = ["GET /gather", "gather()", "left()", "middle()", "right()", "wait_for_the_others()"]
    drawn = cards_by_name(wait_for_graph(page, names))
    assert len({drawn[name]["number"] for name in ["left()", "middle()", "right()"]}) == 1
    assert "3 ×" in drawn["wait_for_the_others()"]["line"]


def test_threads_that_run_at_the_same_time_share_a_number(page):
    run_route(page, "/threads")
    drawn = cards_by_name(wait_for_graph(page, ["GET /threads", "threads()", "in_a_thread()", "in_another_thread()"]))
    assert drawn["in_a_thread()"]["number"] == drawn["in_another_thread()"]["number"] == "2"
    assert "×" not in drawn["in_a_thread()"]["line"]


def test_the_colours_of_the_cards(page):
    run_route(page, "/error", 500)
    wait_for_graph(page, ["GET /error", "error()", "price()", "broken()"])
    graph = Graph(page)
    expected = {"GET /error": "red", "error()": "red", "price()": "green", "broken()": "red"}

    def outlines():
        return {name: colour(graph.card(name), "borderTopColor") for name in expected}

    # The colour changes little by little when a function ends.
    wait_until(page, outlines, lambda now: now == expected, f"the outlines {expected}")
    assert colour(graph.card("price()"), "backgroundColor") == "blue"
    red, green, blue = graph.card("GET /error").evaluate(
        "card => getComputedStyle(card).backgroundColor.match(/[\\d.]+/g).slice(0, 3).map(Number)"
    )
    assert red > blue > green, "it is not pink"


def overlaps(drawn):
    """The pairs of cards that cover each other."""
    boxes = [(card["name"], card["left"], card["top"], card["width"], card["height"]) for card in drawn["cards"]]
    return [
        (a[0], b[0])
        for i, a in enumerate(boxes)
        for b in boxes[i + 1 :]
        if min(a[1] + a[3], b[1] + b[3]) > max(a[1], b[1]) and min(a[2] + a[4], b[2] + b[4]) > max(a[2], b[2])
    ]


def test_callers_are_on_the_left_and_no_card_is_over_another(page):
    run_route(page, "/gather")
    names = ["GET /gather", "gather()", "left()", "middle()", "right()", "wait_for_the_others()"]
    drawn = wait_for_graph(page, names)
    cards = cards_by_name(drawn)
    for caller, called in drawn["links"]:
        assert cards[caller]["left"] + cards[caller]["width"] < cards[called]["left"], f"{caller} calls {called}"
    assert overlaps(drawn) == []


@pytest.mark.parametrize("count", [200, 1000])
def test_very_many_functions_are_all_there_and_in_sight(page, count):
    api = open_route(page, "GET", "/functions")
    api.field("count").fill(str(count))
    api.run.click()
    for drawn in range(100, count + 1, 100):  # however slow the drawing is, it goes on
        wait_until(page, Graph(page).cards.count, lambda cards: cards >= drawn, f"{drawn} functions drawn")
    wait_for_answer(page, 200)
    expect(api.answer_body).to_have_text(str(sum(range(count))))
    names = ["GET /functions", "functions()", *(f"step_{number:03}()" for number in range(count))]
    drawn = wait_for_graph(page, names)
    assert overlaps(drawn) == []
    numbers = {card["name"]: card["number"] for card in drawn["cards"]}
    assert (numbers["step_000()"], numbers[names[-1]]) == ("2", str(count + 1))
    wait_until_in_sight(page)


# Moving the graph


@pytest.fixture
def simple(page):
    run_route(page, "/simple")
    wait_for_graph(page, ["GET /simple", "simple()", "price()", "discount()"])
    wait_until_in_sight(page)
    return Graph(page)


def width(graph):
    return graph.read()["cards"][0]["box"]["width"]


def beside_the_cards(graph):
    area = graph.area.bounding_box()
    return area["x"] + area["width"] * 0.6, area["y"] + area["height"] * 0.85


def places(graph):
    return centers(graph.cards)


def drag(page, start, across, down):
    page.mouse.move(*start)
    page.mouse.down()
    page.mouse.move(start[0] + across / 2, start[1] + down / 2, steps=3)
    page.mouse.move(start[0] + across, start[1] + down, steps=3)
    page.mouse.up()


def test_dragging_beside_the_cards_moves_the_graph(page, simple):
    def drag_and_measure():
        before = places(simple)
        drag(page, beside_the_cards(simple), 60, -40)
        wait_until_still(page)
        return [(round(x - a), round(y - b)) for (x, y), (a, b) in zip(places(simple), before)]

    # Again if the graph was still going to its place during the first drag.
    wait_until(page, drag_and_measure, lambda steps: set(steps) == {(60, -40)}, "every card moved by 60, -40")
    simple.button("Fit").click()
    wait_until_in_sight(page)


def test_plus_minus_and_the_whole_graph(page, simple):
    first = width(simple)
    simple.button("Zoom in").click()
    bigger = wait_until(page, lambda: width(simple), lambda now: now > first * 1.02, "bigger")
    simple.button("Zoom out").click()
    wait_until(page, lambda: width(simple), lambda now: now < bigger * 0.98, "smaller")
    for _ in range(8):
        simple.button("Zoom in").click()
    wait_until(page, lambda: out_of_sight(page), lambda names: names != [], "too big to be in sight")
    simple.button("Fit").click()
    wait_until_in_sight(page)


def test_the_wheel_zooms_around_the_pointer(page, simple):
    names = [card["name"] for card in simple.read()["cards"]]

    def place():
        return places(simple)[names.index("price()")]

    def zoom_and_measure():
        """How much bigger the graph is, and how far the card went from the pointer."""
        simple.button("Fit").click()
        wait_until_in_sight(page)
        before, (x, y) = width(simple), place()
        page.mouse.move(x, y)
        page.mouse.wheel(0, -200)
        wait_until(page, lambda: width(simple), lambda now: now > before * 1.02, "bigger")
        wait_until_still(page)
        now = place()
        return abs(now[0] - x) + abs(now[1] - y)

    wait_until(page, zoom_and_measure, lambda pixels: pixels < 3, "the card is still under the pointer")
    bigger = width(simple)
    page.mouse.wheel(0, 200)
    wait_until(page, lambda: width(simple), lambda now: now < bigger * 0.98, "smaller")


def test_a_click_on_a_card_opens_its_panel_and_shows_its_links(page, simple):
    strokes = "lines => lines.map(line => getComputedStyle(line).stroke)"
    links = simple.read()["links"]
    before = simple.links.evaluate_all(strokes)
    simple.card("discount()").click()
    expect(Panel(page).title).to_have_text("discount()")

    def changed():
        now = simple.links.evaluate_all(strokes)
        return [link for link, old, new in zip(links, before, now) if old != new]

    wait_until(page, changed, lambda links: links == [["simple()", "discount()"]], "only the link of discount() stands out")
    page.mouse.click(*beside_the_cards(simple))
    expect(Panel(page).all).to_have_count(0)
    wait_until(page, changed, lambda links: links == [], "no link stands out")


def test_the_way_back_to_the_documentation(page, simple):
    api = ApiPage(page)
    expect(api.documentation).to_be_hidden()
    api.back_to_documentation.click()
    expect(api.documentation).to_be_visible()
    expect(api.open_route).to_contain_text("/simple")
    api.run.click()
    expect(api.documentation).to_be_hidden()
    wait_for_answer(page, 200)
    TopBar(page).tab("API").click()
    expect(api.documentation).to_be_visible()
