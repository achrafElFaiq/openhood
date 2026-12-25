"""What the tests of the API page do again and again: open a route, fill its form, run it, read what the app received."""
import ast
import json

from playwright.sync_api import expect

from apps import PROJECTS
from locators import WHAT_MOVES, ApiPage, Graph, TopBar, ValueBox
from waiting import wait_until


def open_api(page):
    expect(TopBar(page).open_tabs).to_have_count(1)  # the first page is there
    TopBar(page).tab("API").click()
    expect(TopBar(page).open_tabs).to_have_text(["API"])
    return ApiPage(page)


def open_route(page, method, path):
    api = ApiPage(page)
    api.route(method, path).click()
    expect(api.open_route.get_by_text(path, exact=True)).to_be_visible()
    return api


def wait_for_answer(page, status):
    """The first answer of a page. For the next ones, wait for something that the first one does not have."""
    api = ApiPage(page)
    expect(api.answer_status).to_have_text(str(status))
    expect(api.run).to_be_visible()  # it is Stop until all is drawn
    return api


def run_route(page, path, status=200, method="GET", **values):
    """Opens a route that was not run yet on this page, fills its fields, and runs it."""
    api = open_route(page, method, path)
    for name, value in values.items():
        api.field(name).fill(value)
    api.run.click()
    return wait_for_answer(page, status)


def wait_for_graph(page, names, graph=None):
    """Waits until the cards of the graph are these ones, no more and no less. Gives the graph."""
    graph = graph or Graph(page)

    def names_drawn(drawn):
        return sorted(card["name"] for card in drawn["cards"]) == sorted(names)

    return wait_until(page, graph.read, names_drawn, f"the cards {sorted(names)}")


def wait_until_still(page):
    """Waits for the end of the movements of the graph and of the list: the same places twice, with several images in between."""
    places = """moving => new Promise(done => {
        const read = () => JSON.stringify([...document.querySelectorAll(moving)].map(e => {
            const {x, y, width} = e.getBoundingClientRect();
            return [x, y, width];
        }));
        const before = read();
        let images = 0;
        const next = () => ++images < 10 ? requestAnimationFrame(next) : done(before === read());
        requestAnimationFrame(next);
    })"""
    wait_until(page, lambda: page.evaluate(places, WHAT_MOVES), bool, "a graph that does not move")


def out_of_sight(page, graph=None):
    return [card["name"] for card in (graph or Graph(page)).read()["cards"] if not card["in_sight"]]


def wait_until_in_sight(page, graph=None):
    """The graph moves for a moment before it is in its place."""
    wait_until(page, lambda: out_of_sight(page, graph), lambda names: names == [], "every card in sight")
    wait_until_still(page)


def cards_by_name(drawn):
    return {card["name"]: card for card in drawn["cards"]}


def received(page, app, count):
    """What the routes of 13_forms were given: `count` times exactly."""

    def read():
        lines = [line for line in list(app.output) if line.startswith("RECEIVED ")]
        return [json.loads(line.removeprefix("RECEIVED ")) for line in lines]

    return wait_until(page, read, lambda values: len(values) == count, f"{count} requests received")


def source_of(project, name):
    """The first line of a function in the app of a project, and its code."""
    text = (PROJECTS / project / "app.py").read_text(encoding="utf-8")
    *owner, name = name.split(".")
    tree = ast.parse(text)
    if owner:
        tree = next(node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == owner[0])
    function = next(node for node in tree.body if getattr(node, "name", None) == name)
    return function.lineno, text.split("\n")[function.lineno - 1 : function.end_lineno]


def point_at(page, panel, line, name):
    """Puts the pointer on a word of the code. The one that was there before is closed first."""
    panel.title.hover()
    expect(ValueBox(page).all).to_have_count(0)
    word = panel.word(line, name)
    word.scroll_into_view_if_needed()
    wait_until_still(page)  # a box closes when the code scrolls
    word.hover()
    value_box = ValueBox(page)
    expect(value_box.all).to_be_visible()
    return value_box
