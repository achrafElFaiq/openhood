"""The Map: its routes, and what is on the map of a route, from all its runs together."""
import pytest
from playwright.sync_api import expect

from apps import running_app
from locators import ApiPage, MapPage, Overview, TopBar
from looks import colour, texts
from steps_api import open_api, open_route, wait_for_graph, wait_until_in_sight
from steps_map import open_map, open_panel, open_route_map, runs_of, wait_for_runs_of
from test_api_graph import ROUTES, overlaps
from waiting import wait_for_runs

MORE_ROUTES = {
    **{path: (list(numbers), links) for path, (numbers, links) in ROUTES.items()},
    "/library": (
        ["library()", "pydantic", "check_size()"],
        [("library()", "pydantic"), ("pydantic", "check_size()")],
    ),
    "/gather": (
        ["gather()", "left()", "middle()", "right()", "wait_for_the_others()"],
        [("gather()", name) for name in ["left()", "middle()", "right()"]]
        + [(name, "wait_for_the_others()") for name in ["left()", "middle()", "right()"]],
    ),
}


@pytest.fixture(scope="module")
def graphs(outside, tmp_path_factory):
    with running_app("14_graph", tmp_path_factory.mktemp("data"), OUTSIDE_URL=f"http://localhost:{outside[0]}") as app:
        for path in [*MORE_ROUTES, "/background", "/many-calls?times=100", "/functions?count=200", "/twice"]:
            app.get(path)
        yield app


@pytest.fixture
def graph_page(graphs, open_page):
    page = open_page(graphs.dashboard)
    wait_for_runs(Overview(page), len(graphs.answers))
    return page


@pytest.fixture
def paths_app(start_app):
    return start_app("19_paths")


def visit(open_page, app):
    page = open_page(app.dashboard)
    wait_for_runs(Overview(page), len(app.answers))
    return page


# The routes


def test_the_routes_are_grouped_as_on_the_api_page(start_app, open_page):
    app = start_app("12_documented")
    page = open_page(app.dashboard)
    map_page = open_map(page)
    expect(map_page.routes).to_have_count(48)
    assert [heading.split("\n")[0] for heading in texts(map_page.headings)] == ["zoo", "admin", "many models", "No tag"]
    paths = [line.split("\n")[:2] for line in texts(map_page.routes)]
    assert paths[:7] == [
        ["GET", "/animals"],
        ["POST", "/animals"],
        ["GET", "/animals/old"],
        ["GET", "/secret"],
        ["GET", "/admin/stats"],
        ["GET", "/from-a-library"],
        ["GET", "/wide"],
    ]
    assert paths[-1] == ["GET", "/unsorted"]


def test_the_map_opens_on_the_first_route_that_has_runs(paths_app, open_page):
    paths_app.get("/wide")
    paths_app.get("/same-name")  # before /wide in the list
    page = visit(open_page, paths_app)
    map_page = open_map(page)
    expect(map_page.open_route).to_contain_text("/same-name")
    wait_for_graph(page, ["GET /same-name", "same_name()", "load()", "load()"], map_page.graph)
    wait_until_in_sight(page, map_page.graph)


def test_the_map_opens_on_the_route_last_opened_on_the_api_page(paths_app, open_page):
    paths_app.get("/same-name")
    paths_app.get("/road/left")
    page = visit(open_page, paths_app)
    open_api(page)
    open_route(page, "GET", "/wide")
    open_route(page, "GET", "/road/{word}")
    map_page = open_map(page)
    expect(map_page.open_route).to_contain_text("/road/{word}")
    wait_for_graph(page, ["GET /road/{word}", "road()", "left()"], map_page.graph)
    open_api(page)
    expect(ApiPage(page).open_route).to_contain_text("/road/{word}")


def test_a_route_without_runs_says_so(paths_app, open_page):
    paths_app.get("/wide")
    page = visit(open_page, paths_app)
    map_page = open_map(page)
    expect(map_page.nothing).to_have_count(0)
    map_page.route("GET", "/never").click()
    expect(map_page.nothing).to_be_visible()
    expect(map_page.graph.area).to_be_hidden()
    map_page.route("GET", "/wide").click()
    expect(map_page.nothing).to_have_count(0)
    expect(map_page.graph.card("wide()")).to_be_visible()


def test_an_app_without_any_run_nor_route(start_app, open_page):
    page = open_page(start_app("03_no_route").dashboard)
    expect(TopBar(page).open_tabs).to_have_count(1)
    TopBar(page).tab("Map").click()
    expect(TopBar(page).open_tabs).to_have_text(["Map"])
    expect(MapPage(page).routes).to_have_count(0)
    expect(MapPage(page).graph.cards).to_have_count(0)


# What is on the map


@pytest.mark.parametrize("path", MORE_ROUTES)
def test_the_functions_that_ran_and_who_called_whom_once_each(graph_page, path):
    names, links = MORE_ROUTES[path]
    map_page = open_route_map(graph_page, path, names)
    drawn = map_page.graph.read()
    assert sorted(map(tuple, drawn["links"])) == sorted([(f"GET {path}", names[0]), *links])
    assert overlaps(drawn) == []
    assert [card["name"] for card in drawn["cards"] if card["library"]] == (["pydantic"] if path == "/library" else [])


def test_the_full_name_and_the_file_are_under_the_pointer(graph_page):
    map_page = open_route_map(graph_page, "/library", ["library()", "pydantic", "check_size()"])
    assert sorted(map_page.titles()) == [["Basket.check_size()", "app.py"], ["library()", "app.py"]]


def test_a_background_task_is_on_the_map(graph_page):
    open_route_map(graph_page, "/background", ["background()", "send_mail()"])


def test_the_route_is_pink(graph_page):
    map_page = open_route_map(graph_page, "/simple", ["simple()", "price()", "discount()"])
    assert colour(map_page.graph.card("price()"), "backgroundColor") == "blue"
    red, green, blue = map_page.graph.card("GET /simple").evaluate(
        "card => getComputedStyle(card).backgroundColor.match(/[\\d.]+/g).slice(0, 3).map(Number)"
    )
    assert red > blue > green, "it is not pink"


@pytest.mark.parametrize("path, names", [("/recursion", ["recursion()", "countdown()"]), ("/ping-pong", ["ping_pong()", "ping()", "pong()"])])
def test_the_arrows_that_go_back_are_whole(graph_page, path, names):
    shapes = open_route_map(graph_page, path, names).read_shapes()
    assert len(shapes["arrows"]) == 2 * (len(names) + 1)  # a line and a head for each call
    drawing = shapes["drawing"]
    for arrow in shapes["arrows"]:
        for start, size in [("x", "width"), ("y", "height")]:
            assert arrow[start] >= drawing[start] - 1, "an arrow is cut"
            assert arrow[start] + arrow[size] <= drawing[start] + drawing[size] + 1, "an arrow is cut"


def test_the_paths_of_all_the_runs_are_together(paths_app, open_page):
    for word in ["left", "left", "right", "nowhere"]:
        paths_app.get(f"/road/{word}")
    page = visit(open_page, paths_app)
    map_page = open_route_map(page, "/road/{word}", ["road()", "left()", "right()", "deeper()"])
    assert sorted(map_page.graph.read()["links"]) == sorted(
        [["GET /road/{word}", "road()"], ["road()", "left()"], ["road()", "right()"], ["right()", "deeper()"]]
    )
    assert runs_of(page) == {"road()": "4 runs", "left()": "2 runs", "right()": "1 run", "deeper()": "1 run"}


def test_a_function_called_100_times_in_a_run_counts_one_run(graph_page):
    open_route_map(graph_page, "/many-calls", ["many_calls()", "one_step()"])
    assert runs_of(graph_page) == {"many_calls()": "1 run", "one_step()": "1 run"}
    expect(open_panel(graph_page, "one_step()").number("Calls")).to_have_text("100")


def test_a_function_of_two_routes_has_its_own_numbers_on_each_map(paths_app, open_page):
    for path in ["/items/a", "/items/b", "/items/c", "/shared/a"]:
        paths_app.get(path)
    page = visit(open_page, paths_app)
    for path, names, runs in [("/items/{name}", ["read_item()", "load()", "show()"], "3"), ("/shared/{name}", ["shared()", "load()"], "1")]:
        open_route_map(page, path, names)
        assert runs_of(page)["load()"].startswith(f"{runs} run")
        expect(open_panel(page, "load()").number("Calls")).to_have_text(runs)


def test_two_functions_with_the_same_name_in_two_files(paths_app, open_page):
    paths_app.get("/same-name")
    page = visit(open_page, paths_app)
    map_page = open_route_map(page, "/same-name", ["same_name()", "load()", "load()"])
    assert sorted(map_page.titles()) == [["load()", "prices.py"], ["load()", "stock.py"], ["same_name()", "app.py"]]
    for file, kind in [("prices.py", "number"), ("stock.py", "text")]:
        panel = open_panel(page, "load()", file)
        expect(panel.file).to_contain_text(file)
        expect(panel.lines("Returns")).to_contain_text([kind])


def test_the_error_classes_of_a_function(paths_app, open_page):
    for name in ["ok", "KeyError", "KeyError"]:
        paths_app.get(f"/fail/{name}")
    page = visit(open_page, paths_app)
    map_page = open_route_map(page, "/fail/{name}", ["fail()", "check()"])
    expect(map_page.error_tag("check()")).to_have_text("KeyError")
    expect(map_page.error_tag("fail()")).to_have_count(0)  # it let the error go through, it did not raise it
    assert colour(map_page.error_tag("check()"), "backgroundColor") == "red"
    for name in ["TypeError", "ValueError"]:
        paths_app.get(f"/fail/{name}")
    expect(map_page.error_tag("check()")).to_contain_text("+2")
    title = map_page.error_tag("check()").get_attribute("title")
    for name in ["KeyError", "TypeError", "ValueError"]:
        assert name in title


def test_the_addresses_a_function_called(paths_app, open_page, outside):
    paths_app.get(f"/outside?times=3&ports={outside[0]}")
    page = visit(open_page, paths_app)
    map_page = open_route_map(page, "/outside", ["outside()", "fetch()"])
    expect(map_page.address_tag("fetch()")).to_have_text(f"localhost:{outside[0]}")
    expect(map_page.address_tag("outside()")).to_have_count(0)
    assert colour(map_page.address_tag("fetch()"), "backgroundColor") == "amber"
    paths_app.get(f"/outside?ports={outside[1]}")
    expect(map_page.address_tag("fetch()")).to_contain_text("+1")


def cover(a, b):
    return min(a["x"] + a["width"], b["x"] + b["width"]) - max(a["x"], b["x"]) > 1 and (
        min(a["y"] + a["height"], b["y"] + b["height"]) - max(a["y"], b["y"]) > 1
    )


def test_no_card_over_the_tag_of_another(start_app, open_page, outside):
    app = start_app("19_paths")
    app.get(f"/tags?port={outside[0]}")
    page = visit(open_page, app)
    names = ["tags()", *(f"tagged_{number}()" for number in range(6))]
    shapes = open_route_map(page, "/tags", names).read_shapes()
    assert len(shapes["tags"]) == 12
    for tag in shapes["tags"]:
        for number, card in enumerate(shapes["cards"]):
            assert number == tag["card"] or not cover(tag, card)
        for other in shapes["tags"]:
            assert other is tag or not cover(tag, other)


def test_200_functions_are_all_on_the_map(graph_page):
    names = ["functions()", *(f"step_{number:03}()" for number in range(200))]
    drawn = open_route_map(graph_page, "/functions", names).graph.read()
    assert overlaps(drawn) == []
    assert len(drawn["links"]) == 201
