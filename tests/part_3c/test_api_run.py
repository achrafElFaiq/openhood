"""Running a route from the API page: the answer, stopping, running again, an app that stops, two pages."""
import json
import re

import pytest
from playwright.sync_api import expect

from apps import running_app
from expected import check_duration
from locators import ApiPage, Graph, Overview, TopBar
from looks import centers, colour
from steps_api import cards_by_name, open_api, open_route, run_route, wait_for_answer, wait_for_graph
from waiting import wait_for_runs, wait_until

STRANGE = "é ñ 🍎 مرحبا <b>bold</b> & \"quotes\" 'more' \\ end"
ATTACK = "<img src=x onerror='window.attacked = true'><script>window.attacked = true</script>"


@pytest.fixture(scope="module")
def answers(tmp_path_factory):
    with running_app("16_answers", tmp_path_factory.mktemp("data")) as app:
        yield app


@pytest.fixture
def answers_page(answers, open_page):
    page = open_page(answers.dashboard)
    open_api(page)
    return page


@pytest.fixture
def graph_app(start_app):
    return start_app("14_graph")


@pytest.fixture
def graph_page(graph_app, open_page):
    page = open_page(graph_app.dashboard)
    open_api(page)
    return page


# The answer


def test_a_json_answer_is_laid_out(answers_page):
    api = run_route(answers_page, "/json")
    text = api.answer_body.inner_text()
    assert json.loads(text) == {"name": "x", "list": [1, 2], "empty": {}, "none": None, "yes": True, "text": STRANGE}
    assert '\n  "name": "x"' in text


def test_the_numbers_of_an_answer_are_those_that_were_sent(answers_page):
    text = run_route(answers_page, "/numbers").answer_body.inner_text()
    wrong = [part for part in ['"price": 6.0', '"id": 12345678901234567890', '"z": 1', '"a": 2'] if part not in text]
    assert wrong == [], f"not as sent, the page shows {text}"


@pytest.mark.parametrize(
    "path, text",
    [
        ("/text", "first line\n  second line\n\n" + STRANGE),
        ("/html", ATTACK + "<h1>Title</h1>"),
        ("/stream", "".join(f"part {number}\n" for number in range(5))),
    ],
)
def test_a_text_is_shown_as_it_is(answers_page, path, text):
    assert run_route(answers_page, path).answer_body.text_content() == text
    assert answers_page.evaluate("window.attacked") is None


@pytest.mark.parametrize(
    "path, status, text", [("/empty", 204, "No body"), ("/moved", 307, "No body"), ("/image", 200, "image/png")]
)
def test_an_answer_without_text_is_described(answers_page, path, status, text):
    expect(run_route(answers_page, path, status).answer).to_contain_text(text)


def test_an_answer_of_a_megabyte_is_whole_or_says_that_it_is_cut(answers_page):
    api = run_route(answers_page, "/megabyte")
    text = api.answer.text_content()
    assert "start xxx" in text
    whole = "xxx end" in text
    says_so = re.search(r"character|byte|\bMB\b|\bcut\b|truncated|\bmore\b", text.replace("x" * 100, ""))
    run_route(answers_page, "/text")  # the page stays usable
    assert whole or says_so, "the end is missing, and nothing says it"


def test_only_an_answer_over_the_limit_says_how_much_is_shown(start_app, open_page):
    app = start_app("17_every_kind")
    page = open_page(app.dashboard)
    open_api(page)
    around = len(app.get("/big?size=0").text)
    api = run_route(page, "/big", size=str(200_000 - around))
    expect(api.answer_body).to_contain_text(" end")
    expect(api.answer).not_to_contain_text("bytes")
    api.field("size").fill(str(1_000_000 - around))
    api.run.click()
    expect(api.answer).to_contain_text("bytes")
    assert re.search(r"200,000\D+1,000,000 bytes", api.answer.text_content())


def test_a_big_json_leaves_the_page_usable(answers_page):
    expect(run_route(answers_page, "/big-json").answer).to_contain_text("yyyy")
    expect(run_route(answers_page, "/text").answer_body).to_contain_text("second line")


def test_the_middleware_of_the_app_is_part_of_the_run(answers_page):
    api = run_route(answers_page, "/guarded", 403, word="forbidden")
    expect(api.answer_body).to_have_text("stopped by the middleware")


def test_the_error_the_app_raised_is_under_the_answer(answers_page):
    api = run_route(answers_page, "/attack", 500)
    expect(api.answer).to_contain_text("Internal Server Error")
    expect(api.answer).to_contain_text(f"ValueError: {ATTACK}")
    assert answers_page.evaluate("window.attacked") is None


def test_the_colour_of_each_status(answers_page):
    for path, status, name in [("/text", 200, "green"), ("/moved", 307, "blue"), ("/attack", 500, "red")]:
        assert colour(run_route(answers_page, path, status).answer_status) == name
    api = run_route(answers_page, "/guarded", 403, word="forbidden")
    assert colour(api.answer_status) == "orange"


# Running, stopping, running again


def start_and_hold(page, app, gate):
    """Runs a route that does not end until the app is asked to open this gate."""
    api = ApiPage(page)
    if api.open_route.filter(has_text="/wait/{gate}").count() == 0:
        open_route(page, "GET", "/wait/{gate}")
    api.field("gate").fill(gate)
    api.run.click()
    app.printed(f"(holding {gate}\n)")
    expect(api.stop).to_be_visible()
    return api


def test_a_run_can_be_followed_then_ends(graph_page, graph_app):
    api = start_and_hold(graph_page, graph_app, "one")
    drawn = cards_by_name(wait_for_graph(graph_page, ["GET /wait/{gate}", "wait()", "price()", "hold()"]))
    assert "running" in drawn["hold()"]["line"] and "running" in drawn["GET /wait/{gate}"]["line"]
    assert "running" not in drawn["price()"]["line"]
    wait_for_outline(graph_page, "price()", "green")
    graph_app.get("/open/one")
    wait_for_answer(graph_page, 200)
    expect(api.answer_body).to_have_text('"one"')
    assert not any("running" in card["line"] for card in Graph(graph_page).read()["cards"])
    wait_for_outline(graph_page, "hold()", "green")


def test_a_function_that_is_running_has_an_orange_outline(graph_page, graph_app):
    start_and_hold(graph_page, graph_app, "blue")
    wait_for_graph(graph_page, ["GET /wait/{gate}", "wait()", "price()", "hold()"])
    try:
        wait_for_outline(graph_page, "hold()", "orange")
    finally:
        graph_app.get("/open/blue")


def wait_for_outline(page, name, wanted):
    card = Graph(page).card(name)
    wait_until(page, lambda: colour(card, "borderTopColor"), lambda now: now == wanted, f"{name} has a {wanted} outline")


def test_a_run_can_be_stopped(graph_page, graph_app):
    api = start_and_hold(graph_page, graph_app, "two")
    api.stop.click()
    expect(api.answer).to_contain_text("Stopped")
    expect(api.run).to_be_visible()
    route = wait_until(
        graph_page,
        lambda: cards_by_name(Graph(graph_page).read())["GET /wait/{gate}"]["line"],
        lambda line: "running" not in line,
        "the run is over on the graph",
    )
    assert "not finished" in route
    graph_app.get("/open/two")


def test_a_new_run_replaces_the_graph(graph_page):
    run_route(graph_page, "/simple")
    wait_for_graph(graph_page, ["GET /simple", "simple()", "price()", "discount()"])
    run_route(graph_page, "/error", 500)
    wait_for_graph(graph_page, ["GET /error", "error()", "price()", "broken()"])
    api = run_route(graph_page, "/cart/{quantity}", quantity="2")
    expect(api.answer_body).to_contain_text("3")  # 2 at 3 each, half price
    api.field("quantity").fill("10")
    api.run.click()
    expect(api.answer_body).to_contain_text("15")
    expect(api.run).to_be_visible()
    names = ["GET /cart/{quantity}", "cart()", "__init__()", "total()", "price()", "discount()"]
    drawn = wait_for_graph(graph_page, names)
    assert not any("×" in card["line"] for card in drawn["cards"]), "the first run is still counted"


def test_two_runs_started_quickly_show_the_last_one(graph_page, graph_app):
    api = start_and_hold(graph_page, graph_app, "first")
    api.stop.click()
    expect(api.run).to_be_visible()
    api.field("gate").fill("second")
    api.run.click()
    graph_app.printed("(holding second\n)")
    graph_app.get("/open/first")  # the first one ends while the second one is on the graph
    graph_app.get("/open/second")
    expect(api.answer_body).to_have_text('"second"')
    expect(api.run).to_be_visible()
    drawn = wait_for_graph(graph_page, ["GET /wait/{gate}", "wait()", "price()", "hold()"])
    assert not any("×" in card["line"] or "not finished" in card["line"] for card in drawn["cards"])


def test_a_route_run_while_another_one_runs_has_its_own_graph(graph_page, graph_app):
    start_and_hold(graph_page, graph_app, "slow")
    run_route(graph_page, "/simple")
    wait_for_graph(graph_page, ["GET /simple", "simple()", "price()", "discount()"])
    graph_app.get("/open/slow")  # the slow one ends after the quick one
    TopBar(graph_page).tab("Overview").click()
    wait_for_runs(Overview(graph_page), 3)  # the page had the time to hear of its end
    open_api(graph_page)
    drawn = wait_for_graph(graph_page, ["GET /simple", "simple()", "price()", "discount()"])
    assert not any("×" in card["line"] for card in drawn["cards"])


def test_each_method_of_a_path_runs_its_own_function(start_app, open_page):
    page = open_page(start_app("06_same_path").dashboard)
    open_api(page)
    for method, function in [("PUT", "replace_basket()"), ("PATCH", "change_basket()"), ("DELETE", "empty_basket()")]:
        run_route(page, "/basket", method=method)
        wait_for_graph(page, [f"{method} /basket", function])


def test_another_request_during_a_run_is_not_on_its_graph(graph_page, graph_app):
    api = start_and_hold(graph_page, graph_app, "three")
    graph_app.get_together(["/simple", "/error", "/recursion", "/open/other"] * 5)
    graph_app.get("/open/three")
    wait_for_answer(graph_page, 200)
    expect(api.answer_body).to_have_text('"three"')
    drawn = wait_for_graph(graph_page, ["GET /wait/{gate}", "wait()", "price()", "hold()"])
    assert not any("×" in card["line"] for card in drawn["cards"])


def test_two_pages_on_the_same_app_do_not_disturb_each_other(graph_app, open_page):
    first, second = (open_page(graph_app.dashboard) for _ in range(2))
    for page in [first, second]:
        open_api(page)
    held = start_and_hold(first, graph_app, "mine")
    run_route(second, "/simple")
    wait_for_graph(second, ["GET /simple", "simple()", "price()", "discount()"])
    wait_for_graph(first, ["GET /wait/{gate}", "wait()", "price()", "hold()"])
    graph_app.get("/open/mine")
    wait_for_answer(first, 200)
    expect(held.answer_body).to_have_text('"mine"')
    wait_for_graph(first, ["GET /wait/{gate}", "wait()", "price()", "hold()"])
    wait_for_graph(second, ["GET /simple", "simple()", "price()", "discount()"])
    expect(ApiPage(second).open_route).to_contain_text("/simple")


def test_a_graph_stays_when_other_requests_come_and_when_the_page_changes(graph_page, graph_app):
    api = run_route(graph_page, "/simple")
    names = ["GET /simple", "simple()", "price()", "discount()"]
    wait_for_graph(graph_page, names)
    graph_app.get("/recursion", 3)
    TopBar(graph_page).tab("Overview").click()
    wait_for_runs(Overview(graph_page), 4)
    open_api(graph_page)
    wait_for_graph(graph_page, names)
    expect(api.answer_status).to_have_text("200")


def test_very_fast_clicks_on_run_break_nothing(graph_page):
    api = open_route(graph_page, "GET", "/simple")
    x, y = centers(api.run)[0]
    graph_page.mouse.click(x, y, click_count=9)  # each one starts a run or stops it
    expect(api.run).to_be_visible()
    api.route("GET", "/recursion").click()
    api.run.click()
    expect(api.answer_body).to_have_text('"zero"')
    wait_for_graph(graph_page, ["GET /recursion", "recursion()", "countdown()"])


def test_the_time_of_the_answer(start_app, open_page):
    page = open_page(start_app("02_pace").dashboard)
    open_api(page)
    api = run_route(page, "/wait", seconds="1")
    check_duration(api.answer_time.inner_text(), 1, float("inf"))


@pytest.mark.app_stops
def test_the_app_stops_during_a_run_and_comes_back(graph_app, open_page, relay):
    relay.point_to(graph_app)
    page = open_page(relay.address)
    open_api(page)
    api = start_and_hold(page, graph_app, "lost")
    names = ["GET /wait/{gate}", "wait()", "price()", "hold()"]
    wait_for_graph(page, names)
    graph_app.stop(at_once=True)
    relay.cut()
    expect(api.answer).to_contain_text(re.compile("connection", re.IGNORECASE))
    expect(api.answer).to_contain_text("lost")
    expect(api.run).to_be_visible()
    expect(api.field("gate")).to_have_value("lost")
    drawn = cards_by_name(wait_for_graph(page, names))
    assert not any("running" in card["line"] for card in drawn.values())
    assert "not finished" in drawn["hold()"]["line"] and "not finished" in drawn["wait()"]["line"]
    graph_app.start()
    relay.point_to(graph_app)
    run_route(page, "/simple")
    wait_for_graph(page, ["GET /simple", "simple()", "price()", "discount()"])


@pytest.mark.app_stops
def test_the_route_is_not_finished_when_the_app_stops_during_its_run(graph_app, open_page, relay):
    relay.point_to(graph_app)
    page = open_page(relay.address)
    open_api(page)
    api = start_and_hold(page, graph_app, "lost")
    names = ["GET /wait/{gate}", "wait()", "price()", "hold()"]
    wait_for_graph(page, names)
    graph_app.stop(at_once=True)
    relay.cut()
    expect(api.run).to_be_visible()
    assert "not finished" in cards_by_name(wait_for_graph(page, names))["GET /wait/{gate}"]["line"]


def test_a_tab_clicked_while_the_page_loads_opens(graph_app, new_visitor):
    page = new_visitor().new_page()
    waiting = []
    let_through = []

    def hold(request):
        request.continue_() if let_through else waiting.append(request)

    page.route("**/api/**", hold)  # the page waits for its first data
    page.goto(graph_app.dashboard)
    TopBar(page).tab("API").click()
    wait_until(page, lambda: len(waiting), lambda count: count > 0, "the page asked for its data")
    let_through.append(True)
    for request in waiting:
        request.continue_()
    expect(ApiPage(page).route_lines.first).to_be_visible()
    expect(TopBar(page).open_tabs).to_have_text(["API"])
