"""The panel of a function on the Map, compared with what was sent; and how the map moves."""
import pytest
from playwright.sync_api import expect

from apps import running_app
from expected import check_duration, clock_times, possible_agos
from locators import MapPage, OpenRun, Overview, RunsPage, TopBar
from looks import boxes, centers, colour, texts
from steps_api import out_of_sight, wait_until_in_sight, wait_until_still
from steps_map import open_panel, open_route_map, section_lines
from waiting import wait_for_runs, wait_until


@pytest.fixture
def app(start_app):
    return start_app("19_paths")


@pytest.fixture
def look(app, open_page):
    """Sends requests, then opens the panel of a function on the map of a route."""

    def look(requests, path, names, name, method="GET"):
        for request in requests:
            app.get(request)
        page = open_page(app.dashboard)
        wait_for_runs(Overview(page), len(app.answers))
        open_route_map(page, path, names, method)
        return open_panel(page, name)

    return look


FAIL = ("/fail/{name}", ["fail()", "check()"], "check()")


# The numbers


def test_the_four_numbers(look):
    panel = look(["/fail/ok", "/fail/KeyError", "/fail/ok", "/fail/ValueError", "/fail/ValueError"], *FAIL)
    expect(panel.file).to_contain_text("app.py")
    expect(panel.number("Calls")).to_have_text("5")
    expect(panel.number("Raised")).to_have_text("3")
    check_duration(panel.number("Median time").inner_text(), 0, float("inf"))
    expect(panel.number("Last call")).to_have_text("just now")


def test_the_four_numbers_are_written_alike(look):
    panel = look(["/fail/ok"], *FAIL)
    looks = [
        panel.number(name).evaluate("""number => {
            const {fontSize, fontWeight, color} = getComputedStyle(number.querySelector("*") || number);
            return [fontSize, fontWeight, color];
        }""")
        for name in ["Calls", "Raised", "Median time", "Last call"]
    ]
    assert looks == [looks[0]] * 4


def test_the_median_time(app, look):
    answers = [app.get(f"/slow?seconds={seconds}") for seconds in [0.4, 0.1, 0.2]]
    panel = look([], "/slow", ["slow()", "rest()"], "rest()")
    longest = sorted(answer.age for answer in answers)[1]
    check_duration(panel.number("Median time").inner_text(), 0.2, longest)


def test_the_last_call_gets_older_without_any_request(app, new_visitor):
    answer = app.get("/same-name")
    page = new_visitor().new_page()
    page.clock.install()
    page.goto(app.dashboard)
    open_route_map(page, "/same-name", ["same_name()", "load()", "load()"])
    last_call = open_panel(page, "same_name()").number("Last call")
    for jump in [0, 5 * 60, 3 * 3600, 2 * 86400]:
        page.clock.fast_forward(jump * 1000)

        def shown():
            page.clock.fast_forward(1000)  # the timers of the page go on
            return last_call.inner_text()

        wait_until(page, shown, lambda text: text in possible_agos(page, answer), f"the true age, {jump} s later")


# Time


def test_a_bar_for_each_call_higher_when_longer_and_red_when_it_raised(app, look):
    app.get("/slow?seconds=0")  # it raises
    short = app.get("/slow?seconds=0.01")
    app.get("/never")  # answered once the short one is over
    app.get(f"/slow?seconds={3 * short.age}")  # longer than the short one on any machine
    panel = look([], "/slow", ["slow()", "rest()"], "rest()")
    expect(panel.bars).to_have_count(3)
    heights = [bar["height"] for bar in boxes(panel.bars)]
    assert heights[2] > heights[1]
    assert [colour(bar, "fill") for bar in panel.bars.all()] == ["red", "blue", "blue"]


def check_call_open(page, function, returned):
    """The page Runs, one run open on its graph, with the panel of this very call."""
    expect(TopBar(page).open_tabs).to_have_text(["Runs"])
    runs = RunsPage(page)
    expect(runs.open_run).to_have_count(1)
    run = OpenRun(page, runs.open_run)
    expect(run.line).to_be_in_viewport()
    expect(run.open_tab).to_contain_text("Execution graph")
    expect(run.panel.title).to_have_text(function)
    expect(run.panel.value("Returned")).to_have_text(returned)
    expect(run.graph.marked()).to_have_text([function])


@pytest.mark.parametrize("part", ["Time", "Last calls"])
def test_a_click_on_a_call_opens_it_on_the_runs_page(look, part):
    panel = look(["/wide", "/wide"], "/wide", WIDE, "last_step()")
    page = panel.page
    if part == "Time":
        panel.bars.nth(8 + 2).click()  # the third call of the second run
    else:
        panel.lines("Last calls").nth(3).click()  # the newest is first: the 8th, 7th, 6th, 5th
    check_call_open(page, "last_step()", "3" if part == "Time" else "5")


# Receives and Returns


def test_every_kind_of_value_an_argument_held(look):
    panel = look(["/items/none", "/items/word"], "/items/{name}", ["read_item()", "load()", "show()"], "show()")
    assert section_lines(panel.page, "Receives") == ["found null · text", "note null · text"]


def test_an_argument_with_fields_says_how_many_and_opens(app, look):
    app.send("POST", "/order", json={"name": "x", "quantity": 2, "address": {"street": "s"}})
    panel = look([], "/order", ["make_order()", "bill()"], "bill()", "POST")
    options = panel.line("Receives", "options")
    expect(options).to_contain_text("2 fields")
    expect(panel.line("Receives", "order")).to_contain_text("Order")
    expect(panel.lines("Receives")).to_have_count(2)
    options.click()
    expect(panel.lines("Receives")).to_have_count(4)
    assert section_lines(panel.page, "Receives")[2:] == ["color text", "size number"]
    options.click()
    expect(panel.lines("Receives")).to_have_count(2)
    panel.line("Receives", "order").click()
    for name in ["name", "quantity"]:
        expect(panel.line("Receives", name)).to_be_visible()


def test_what_a_function_returned_and_a_generator(look):
    panel = look(["/stream"], "/stream", ["stream()", "pieces()"], "pieces()")
    assert section_lines(panel.page, "Returns") == ["value stream"]
    open_panel(panel.page, "stream()")
    assert section_lines(panel.page, "Returns") == ["value number"]


def test_what_it_returned_on_another_route_is_not_there(look):
    """For this route alone: its runs, not those of other routes."""
    panel = look(["/items/word", "/items/list", "/shared/number"], "/shared/{name}", ["shared()", "load()"], "load()")
    assert section_lines(panel.page, "Returns") == ["value number"]


# Neighbours


def test_the_neighbours_on_another_route_are_not_there(look):
    """For this route alone. `check()` is called by fail() too, on another route."""
    panel = look(["/fail/ok", "/handled"], "/handled", ["handled()", "check()"], "check()")
    assert section_lines(panel.page, "Called by") == ["handled()"]


WIDE = ["wide()", "last_step()"] + [f"{name}()" for name in ["one", "two", "three", "four", "five", "six", "seven", "eight"]]


def test_the_neighbours_and_a_click_on_one(look):
    panel = look(["/road/right"], "/road/{word}", ["road()", "right()", "deeper()"], "right()")
    assert section_lines(panel.page, "Calls") == ["deeper()"]
    assert section_lines(panel.page, "Called by") == ["road()"]
    panel.line("Calls", "deeper()").click()
    expect(panel.title).to_have_text("deeper()")
    expect(panel.section("Calls")).to_have_count(0)  # it calls nothing
    expect(MapPage(panel.page).graph.marked()).to_have_text(["deeper()"])
    panel.line("Called by", "right()").click()
    expect(panel.title).to_have_text("right()")


def test_each_of_two_neighbours_with_the_same_name_opens_its_own_panel(look):
    panel = look(["/same-name"], "/same-name", ["same_name()", "load()", "load()"], "same_name()")
    expect(panel.lines("Calls")).to_have_text(["load()", "load()"])
    files = set()
    for number in range(2):
        panel.lines("Calls").nth(number).click()
        expect(panel.title).to_have_text("load()")
        files.add(panel.file.inner_text())
        panel.line("Called by", "same_name()").click()
        expect(panel.title).to_have_text("same_name()")
    assert len(files) == 2


def test_an_unfolded_error_stays_the_same_when_another_becomes_more_frequent(app, look):
    panel = look(["/fail/ValueError", "/fail/ValueError", "/fail/KeyError"], "/fail/{name}", ["fail()", "check()"], "check()")
    panel.lines("Errors").first.click()  # the most frequent
    message = panel.detail("Message").inner_text()
    assert message.startswith("ValueError")
    for _ in range(3):
        app.get("/fail/KeyError")
    expect(panel.lines("Errors").first).to_contain_text("KeyError")
    assert panel.detail("Message").inner_text() == message


def test_a_long_list_shows_5_lines_then_all_then_less(look):
    panel = look(["/wide"], "/wide", WIDE, "wide()")
    expect(panel.lines("Calls")).to_have_count(5)
    expect(panel.more("Calls")).to_have_text("All")
    panel.more("Calls").click()
    expect(panel.lines("Calls")).to_have_count(8)
    assert sorted(section_lines(panel.page, "Calls")) == sorted(name for name in WIDE if name not in {"wide()", "last_step()"})
    panel.more("Calls").click()
    expect(panel.lines("Calls")).to_have_count(5)
    open_panel(panel.page, "last_step()")
    for part in ["Called by", "Last calls"]:
        expect(panel.lines(part)).to_have_count(5)
        panel.more(part).click()
        expect(panel.lines(part)).to_have_count(8)


def test_a_part_with_nothing_in_it_is_not_there(look):
    panel = look(["/same-name"], "/same-name", ["same_name()", "load()", "load()"], "same_name()")
    for part in ["Receives", "External calls", "Errors"]:
        expect(panel.section(part)).to_have_count(0)
    for part in ["Time", "Returns", "Calls", "Called by", "Last calls"]:
        expect(panel.section(part)).to_have_count(1)
    expect(panel.more("Calls")).to_have_count(0)  # two lines only


# Outside, errors, last calls


def test_the_outside_addresses_with_their_calls(look, outside):
    ports = [f"localhost:{port}" for port in outside[:2]]
    panel = look(
        [f"/outside?times=3&ports={outside[0]}", f"/outside?ports={outside[0]},{outside[1]}"],
        "/outside", ["outside()", "fetch()"], "fetch()",
    )
    assert section_lines(panel.page, "External calls") == [f"{ports[0]} 4", f"{ports[1]} 1"]


def test_the_errors_and_what_became_of_them(look):
    panel = look(["/fail/KeyError", "/fail/ValueError", "/fail/ValueError"], *FAIL)
    assert section_lines(panel.page, "Errors") == ["ValueError not handled 2", "KeyError not handled 1"]
    panel.line("Errors", "ValueError").click()
    expect(panel.detail("Message")).to_have_text("ValueError <b>was raised</b>")
    expect(panel.detail("Line")).to_have_text('raise ERRORS[name](f"{name} <b>was raised</b>")')
    expect(panel.section("Errors").get_by_text("Handled in", exact=True)).to_have_count(0)
    panel.line("Errors", "ValueError").click()
    expect(panel.section("Errors").get_by_text("Message", exact=True)).to_have_count(0)


def test_an_error_handled_and_one_sent_as_answer(look):
    panel = look(["/handled", "/road/nowhere"], "/handled", ["handled()", "check()"], "check()")
    assert section_lines(panel.page, "Errors") == ["ValueError handled 1"]
    panel.line("Errors", "ValueError").click()
    expect(panel.detail("Handled in")).to_have_text("handled()")
    open_route_map(panel.page, "/road/{word}", ["road()"])
    open_panel(panel.page, "road()")
    expect(panel.lines("Errors")).to_contain_text(["HTTPException"])
    expect(panel.lines("Errors")).to_contain_text(["sent as answer"])


def test_the_last_calls_newest_first(app, look):
    answers = [app.get(path) for path in ["/fail/ok", "/fail/KeyError"]]
    panel = look([], *FAIL)
    expect(panel.lines("Last calls")).to_have_count(2)
    newest, oldest = (line.split("\n") for line in texts(panel.lines("Last calls")))
    assert newest[0] in clock_times(answers[1]) and "KeyError" in newest
    assert oldest[0] in clock_times(answers[0])
    check_duration(oldest[-1], 0, answers[0].age)


# Opening, closing, moving


@pytest.fixture(scope="module")
def road_app(tmp_path_factory):
    with running_app("19_paths", tmp_path_factory.mktemp("data")) as app:
        app.get("/road/left")
        app.get("/road/right")
        yield app


@pytest.fixture
def road(road_app, open_page):
    page = open_page(road_app.dashboard)
    wait_for_runs(Overview(page), 2)
    return open_route_map(page, "/road/{word}", ["road()", "left()", "right()", "deeper()"])


def beside(map_page, across=0.3, down=0.88):
    area = map_page.graph.area.bounding_box()
    return area["x"] + area["width"] * across, area["y"] + area["height"] * down


def test_the_three_ways_to_close_the_panel(road):
    page = road.page
    for close in [
        lambda: road.graph.card("right()").click(),
        lambda: road.panel.close.click(),
        lambda: page.mouse.click(*beside(road)),
    ]:
        open_panel(page, "right()")
        expect(road.graph.marked()).to_have_text(["right()"])
        wait_until_in_sight(page, road.graph)
        close()
        expect(road.panel.all).to_have_count(0)
        expect(road.graph.marked()).to_have_count(0)
        wait_until_in_sight(page, road.graph)


def test_another_card_changes_the_panel_and_the_route_has_none(road):
    open_panel(road.page, "right()")
    open_panel(road.page, "left()")
    expect(road.graph.marked()).to_have_text(["left()"])
    road.panel.close.click()
    wait_until_in_sight(road.page, road.graph)
    road.graph.card("GET /road/{word}").click()
    open_panel(road.page, "road()")


def width(map_page):
    return map_page.graph.read()["cards"][0]["box"]["width"]


def test_wheel_plus_minus_and_the_whole_map(road):
    page, before = road.page, width(road)
    steps = [
        (lambda: road.graph.button("Zoom in").click(), 1),
        (lambda: road.graph.button("Zoom out").click(), -1),
        (lambda: page.mouse.wheel(0, -120), 1),
        (lambda: page.mouse.wheel(0, 120), -1),
    ]
    page.mouse.move(*beside(road))
    for number, (step, way) in enumerate(steps):
        if number == 2:
            page.mouse.move(*beside(road))
        step()
        wait_until(page, lambda: width(road), lambda now: (now - before) * way > before * 0.02, "bigger, then smaller")
        wait_until_still(page)
        before = width(road)
    for _ in range(8):
        road.graph.button("Zoom in").click()
    wait_until(page, lambda: out_of_sight(page, road.graph), lambda names: names != [], "too big to be in sight")
    road.graph.button("Fit").click()
    wait_until_in_sight(page, road.graph)


def test_dragging_moves_the_map(road):
    page = road.page
    wait_until_still(page)
    before = centers(road.graph.cards)
    x, y = beside(road)
    page.mouse.move(x, y)
    page.mouse.down()
    page.mouse.move(x + 50, y - 60, steps=5)
    page.mouse.up()
    wait_until_still(page)
    moved = {(round(a - c), round(b - d)) for (a, b), (c, d) in zip(centers(road.graph.cards), before)}
    assert moved == {(50, -60)}


def test_very_fast_clicks_break_nothing(road):
    for _ in range(3):
        for name in ["road()", "left()", "right()", "deeper()"]:
            x, y = centers(road.graph.card(name))[0]
            road.page.mouse.click(x, y, click_count=2)
    road.page.keyboard.press("Escape")
    road.route("GET", "/never").click()
    road.route("GET", "/road/{word}").dblclick()
    expect(road.graph.card("road()")).to_be_visible()
    expect(road.nothing).to_have_count(0)
