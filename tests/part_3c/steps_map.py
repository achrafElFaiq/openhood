"""What the tests of the Map do again and again."""
from playwright.sync_api import expect

from locators import MapPage, TopBar
from looks import texts
from steps_api import cards_by_name, wait_for_graph, wait_until_in_sight
from waiting import wait_until


def open_map(page):
    expect(TopBar(page).open_tabs).to_have_count(1)  # the first page is there
    TopBar(page).tab("Map").click()
    expect(TopBar(page).open_tabs).to_have_text(["Map"])
    expect(MapPage(page).open_route).to_have_count(1)
    return MapPage(page)


def open_route_map(page, path, names, method="GET"):
    """Opens the map of a route, and waits until its cards are these ones, all in sight."""
    map_page = open_map(page)
    map_page.route(method, path).click()
    expect(map_page.open_route).to_contain_text(path)
    wait_for_graph(page, [f"{method} {path}", *names], map_page.graph)
    wait_until_in_sight(page, map_page.graph)
    return map_page


def open_panel(page, name, file=None):
    """Clicks the card of a function that is on the map. `file` when two have the same name."""
    map_page = MapPage(page)
    card = map_page.graph.card(name)
    if file:
        card = card.and_(page.get_by_title(file))
    card.click()
    expect(map_page.panel.title).to_have_text(name)
    return map_page.panel


def runs_of(page):
    """What is written under each function of the map: `3 runs`."""
    drawn = cards_by_name(MapPage(page).graph.read())
    return {name: card["line"] for name, card in drawn.items() if card["line"]}


def wait_for_runs_of(page, expected):
    return wait_until(page, lambda: runs_of(page), lambda now: now == expected, f"the runs {expected}")


def words(line):
    return " ".join(line.split())


def section_lines(page, title):
    """The lines of a part of the panel, each on one line of text."""
    return [words(text) for text in texts(MapPage(page).panel.lines(title))]
