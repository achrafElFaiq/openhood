"""Where things are on the pages. Every name that comes from the DOM is in this file, and nowhere else."""
import re

MINUS, PLUS, ALL_RUNS = "Zoom out", "Zoom in", "Fit"


class TopBar:
    def __init__(self, page):
        self.bar = page.locator("header#topbar")
        self.theme = page.get_by_title("Switch light / dark mode")
        self.close_compare = self.bar.get_by_title("Close")

    def tab(self, name):
        return self.bar.get_by_role("button", name=name)

    @property
    def open_tabs(self):
        return self.bar.locator("nav button.on")


class Overview:
    def __init__(self, page):
        self.page = page
        self.all = page.locator("#overview")
        self.title = self.all.get_by_role("heading", level=2)
        self.head = self.all.locator(".ohead")
        self.numbers = self.all.locator(".okpi")
        self.warnings = self.all.locator("details")
        self.sections = self.all.locator("section")

    def number(self, name):
        """The big text of one of the six numbers."""
        return self._number_card(name).locator("b")

    def last_status(self):
        return self._number_card("Last run").locator(".tag")

    def _number_card(self, name):
        return self.numbers.filter(has=self.page.locator(".ol", has_text=re.compile(f"^{name}")))

    def section(self, title):
        return self.sections.filter(has=self.page.get_by_role("heading", name=re.compile(f"^{title}")))

    def count(self, title):
        """The number next to the title of a section."""
        return self.section(title).get_by_role("heading").locator("span")

    def all_button(self, title):
        return self.section(title).get_by_role("button", name="All", exact=True)

    # The lines of the four lists

    def routes(self):
        return self.section("Routes").locator(".ort:not(.oh)")

    def routes_scroll(self):
        return self.section("Routes").locator(".ob")

    def route(self, method, path):
        return (
            self.routes()
            .filter(has=self.page.get_by_text(method, exact=True))
            .filter(has=self.page.get_by_text(path, exact=True))
        )

    def method(self, route):
        return route.locator(".tag").first

    def status(self, route):
        return route.locator(".lt .tag")

    def bars(self, route):
        return route.locator("svg rect")

    def errors(self):
        return self.section("Errors").locator(".obl")

    def external(self):
        return self.section("External").locator(".obl")

    def news(self):
        return self.section("New").locator(".onf")

    # The chart

    def dots(self):
        return self.section("Run times").locator("svg circle")

    def plot(self):
        """The area of the chart where the dots are."""
        return self.section("Run times").locator("svg rect.pa")

    def dot_text(self):
        """What is shown when the pointer is on a dot."""
        return self.section("Run times").locator(".otip")

    def times(self):
        """The times written under the chart, from left to right."""
        return self.section("Run times").locator("svg text").filter(has_text=re.compile(r"^\d+:\d\d"))

    def chart_button(self, title):
        return self.section("Run times").get_by_title(title, exact=True)


class ApiPage:
    """The routes, the form of the one that is open, and its answer."""

    def __init__(self, page):
        self.page = page
        self.list = page.locator("#tree")
        self.filter = page.get_by_placeholder("Filter routes")
        self.route_lines = self.list.locator(".rr")
        self.headings = self.list.locator(".rg")  # the tags, then Schemas
        self.back_to_documentation = page.get_by_role("button", name="Route details")
        self.open_card = self.list.locator("section.ropen")
        self.open_route = self.open_card.locator(".rr")
        self.run = self.open_card.get_by_title("Run", exact=True)
        self.stop = self.open_card.get_by_title("Stop", exact=True)
        self.message = page.locator("#s-runmsg")
        self.documentation = self.open_card.locator(".rdoc")
        self.fields = self.open_card.locator("form label")
        self.body = self.open_card.locator("textarea")
        self.answer = page.locator("#runout")
        self.answer_status = self.answer.locator("em")
        self.answer_time = self.answer.locator("small")
        self.answer_body = self.answer.locator("pre").first

    def route(self, method, path):
        return self.route_lines.filter(has=self.page.get_by_text(method, exact=True)).filter(
            has=self.page.get_by_text(path, exact=True)
        )

    def summary(self, route):
        return route.locator(".sum")

    def source(self, route):
        """The function and the file of a route."""
        return route.locator(".src")

    def row(self, name):
        """All that is about one parameter: its name, its type, its limits, its field."""
        return self.open_card.locator("form .rf").filter(has=self.page.locator("label", has_text=re.compile(f"^{re.escape(name)}")))

    def field(self, name):
        return self.row(name).locator("input, select, textarea")

    def schema(self, name):
        """A model of the list Schemas, at the bottom."""
        return self.list.locator(".schemas > details").filter(
            has=self.page.locator("summary.sr b").get_by_text(name, exact=True)
        )

    def fields_of(self, schema):
        return schema.locator("> .kids > details, > .kids > .fr")

    def field_of(self, schema, name):
        return self.fields_of(schema).filter(has=self.page.locator("b", has_text=re.compile(f"^{name}"))).first


class Graph:
    """The functions that a run called: on the API page, or in a part of another page (see OpenRun and CompareHalf)."""

    def __init__(self, page, area="#canvas", buttons="#rightctl"):
        self.page = page
        self.place = area
        self.area = page.locator(area)
        self.cards = self.area.locator(".card")
        self.links = self.area.locator("path.ln")
        self.buttons = page.locator(buttons)

    def card(self, name):
        return self.cards.filter(has=self.page.get_by_text(name, exact=True))

    def marked(self):
        """The cards whose panel is open."""
        return self.area.locator(".card.sel .nm")

    def button(self, title):
        return self.buttons.get_by_title(title, exact=True)

    def read(self):
        """All the graph in one step. A link is (caller, called), found with the ends of its line."""
        return self.page.evaluate(READ_GRAPH, self.place)


# The graphs, their cards, the panels, and the lines of the lists.
WHAT_MOVES = "#side, .xside, #world, #world .card, .xw, .xw .card, #tree .rr, #runs .runrow"

READ_GRAPH = """place => {
    const area = document.querySelector(place);
    if (!area) return {cards: [], links: []};
    const edge = area.getBoundingClientRect();
    const cards = [...area.querySelectorAll(".card")].map(card => ({
        name: card.querySelector(".nm") ? card.querySelector(".nm").textContent : card.innerText.split("\\n").pop(),
        library: card.classList.contains("libbox"),
        number: (card.querySelector(".num") || {textContent: ""}).textContent,
        line: card.dataset.t || "",
        external: card.innerText.includes("External"),
        left: card.offsetLeft, top: card.offsetTop, width: card.offsetWidth, height: card.offsetHeight,
        box: (({x, y, width, height}) => ({x, y, width, height}))(card.getBoundingClientRect()),
        in_sight: (box => {
            const inside = box.left >= edge.left && box.right <= edge.right && box.top >= edge.top && box.bottom <= edge.bottom;
            if (box.height < 4) return inside;  // too small to be under the pointer
            const seen = document.elementFromPoint(box.x + box.width / 2, box.y + box.height / 2);
            return inside && seen !== null && card.contains(seen);
        })(card.getBoundingClientRect()),
    }));
    const at = point => {
        const near = cards.find(({box, width}) => {
            const margin = 8 * box.width / width;
            return point.x >= box.x - margin && point.x <= box.x + box.width + margin
                && point.y >= box.y - margin && point.y <= box.y + box.height + margin;
        });
        return near ? near.name : "nothing";
    };
    const links = [...area.querySelectorAll("path.ln, .xw > svg > path:not(.head)")].map(line => {
        const place = line.getScreenCTM();
        const [x, y] = (line.matches(".ln") ? line.parentElement.querySelector("path.head") : line.nextElementSibling).getAttribute("d").match(/-?[\\d.]+/g).map(Number);
        return [at(line.getPointAtLength(0).matrixTransform(place)), at(new DOMPoint(x, y).matrixTransform(place))];
    });
    return {cards, links};
}"""


class Panel:
    """The panel of a function, on the right of a graph."""

    def __init__(self, page, panel="#side.open", place="#s-sub", title_level=2):
        self.page = page
        self.all = page.locator(panel)
        self.title = self.all.get_by_role("heading", level=title_level)
        self.place = self.all.locator(place)  # the time of the run, the file and the lines
        self.back = self.all.get_by_title("Back")
        self.close = self.all.get_by_title("Close")
        self.lines = self.section("Code").locator("pre .l")
        self.lines_that_ran = self.section("Code").locator("pre .l.hit")
        self.call_buttons = self.section("Execution").get_by_role("button")

    def section(self, title):
        return self.all.locator("section").filter(
            has=self.page.get_by_role("heading", name=re.compile(f"^{title}"), level=4)
        )

    def fact(self, name):
        """A line of Execution: Time, Ran, Function calls, External calls, Error."""
        return self.section("Execution").locator(".fr").filter(has=self.page.get_by_text(name, exact=True)).locator("span")

    def value(self, title):
        return self.section(title).locator("pre")

    def first_line_number(self):
        """The number written beside the first line of the code."""
        return int(self.section("Code").locator("pre").evaluate("code => code.style.getPropertyValue('--start')")) + 1

    def word(self, line, name):
        """A variable or a call, on a line of the code (the first line is 0)."""
        return self.lines.nth(line).get_by_text(name, exact=True).first


class ValueBox:
    """The box that opens when the pointer is on a variable or on a call."""

    def __init__(self, page):
        self.all = page.locator("#vtip.on")
        self.name = self.all.locator("b").first
        self.values = self.all.locator("pre")
        self.passes = self.all.get_by_role("button")
        self.chosen_pass = self.all.locator("button.on")


class MapPage:
    """All that a route did so far. The number of runs of a card is its `line` in `graph.read()`."""

    def __init__(self, page):
        self.page = page
        self.all = page.locator("#mapv")
        self.routes = self.all.locator(".rr")
        self.headings = self.all.locator(".rg")
        self.open_route = self.all.locator(".rr.sel")
        self.nothing = self.all.get_by_text("No runs.")
        self.graph = Graph(page, "#mapv .xg", "#mapv .xctl")
        self.panel = MapPanel(page)

    def route(self, method, path):
        return self.routes.filter(has=self.page.get_by_text(method, exact=True)).filter(
            has=self.page.get_by_text(path, exact=True)
        )

    def error_tag(self, card):
        return self.graph.card(card).locator(".erx")

    def address_tag(self, card):
        return self.graph.card(card).locator(".ext")

    def titles(self):
        """What is under the pointer on each card of a function: its full name, then its file."""
        return self.page.evaluate("""() => [...document.querySelectorAll("#mapv .card[title]")].map(card => card.title.split("\\n"))""")

    def read_shapes(self):
        """The box of each card, of each tag and of each arrow, in one step."""
        return self.page.evaluate(READ_SHAPES)


READ_SHAPES = """() => {
    const box = element => (({x, y, width, height}) => ({x, y, width, height}))(element.getBoundingClientRect());
    const cards = [...document.querySelectorAll("#mapv .card")];
    return {
        cards: cards.map(box),
        tags: cards.flatMap((card, number) => [...card.querySelectorAll(".erx, .ext")].map(tag => ({card: number, ...box(tag)}))),
        arrows: [...document.querySelectorAll("#mapv .xw > svg > path")].map(box),
        drawing: box(document.querySelector("#mapv .xw > svg")),
        area: box(document.querySelector("#mapv .xg")),
    };
}"""


class MapPanel:
    """The panel of a function on the Map: its numbers, then one section for each part."""

    def __init__(self, page):
        self.page = page
        self.all = page.locator("#mapv .mpanel")
        self.title = self.all.get_by_role("heading", level=5)
        self.file = self.all.locator("header small")
        self.close = self.all.get_by_title("Close")
        self.bars = self.section("Time").locator("svg rect")

    def number(self, name):
        """Calls, Raised, Median time or Last call, at the top."""
        return self.all.locator(".mtile").filter(has=self.page.get_by_text(name, exact=True)).locator("b")

    def section(self, title):
        return self.all.locator("section").filter(
            has=self.page.get_by_role("heading", name=re.compile(rf"^{title}\s*[\d,]*$"), level=4)
        )

    def lines(self, title):
        return self.section(title).locator(".mfd, .obl, .mrun")

    def line(self, title, text):
        return self.lines(title).filter(has=self.page.get_by_text(text, exact=True))

    def more(self, title):
        """All, or Less."""
        return self.section(title).get_by_role("button")

    def detail(self, title):
        """What opens under an error: Message, Line, Handled in."""
        return self.section("Errors").get_by_text(title, exact=True).locator("xpath=following-sibling::pre[1]")


class RunsPage:
    """The list of the runs. `read` gives the columns of each line, and the data that is under the pointer."""

    def __init__(self, page):
        self.page = page
        self.all = page.locator("#runs")
        self.filter = self.all.locator(".ihead .ichip.on")
        self.picker = self.all.locator(".rpick")  # the list of the routes
        self.picked_route = self.picker.get_by_role("button").first
        self.choices = self.picker.get_by_role("option")
        self.runs = self.all.locator(".runrow[data-run-id]")
        self.open_run = self.all.locator(".runrow.open")
        self.older = self.all.get_by_role("button", name="Older runs")
        self.nothing = self.all.get_by_text("No runs.")
        self.names = self.runs.locator(".pill2:not(.others) > span")  # of the errors and of the outside addresses

    def chip(self, name):
        return self.all.locator(".ihead").get_by_role("button", name=re.compile(rf"^{name}\s*[\d,]*$"))

    def choice(self, path):
        return self.choices.filter(has=self.page.get_by_text(path, exact=True))

    def run_of(self, called):
        """The run of one path, as it was called: `/items/4`."""
        return self.runs.filter(has=self.page.get_by_title(called, exact=True))

    def compare(self, run):
        """The last button of a line: Compare, Compare with or Cancel."""
        return run.get_by_role("button")

    def errors_of(self, run):
        """The labels of the column Errors of a line."""
        return run.locator("> *").nth(5).locator(".pill2")

    def read(self):
        """All the lines in one step: between two steps the page can replace them by new ones."""
        return self.page.evaluate(READ_RUNS)


READ_RUNS = """() => [...document.querySelectorAll("#runs .runrow[data-run-id]")].map(line => {
    const [time, route, input, status, returned, errors, external, duration] = line.children;
    const names = cell => [...cell.querySelectorAll(".pill2")].map(pill => pill.innerText.replace(/\\s+/g, " "));
    return {
        time: time.innerText, method: route.children[0].innerText, route: route.children[1].innerText,
        called: route.children[1].title, input: input.innerText, input_data: input.title, status: status.innerText,
        returned: returned.innerText, returned_data: returned.title, errors: names(errors), external: names(external),
        duration: duration.innerText, button: line.querySelector("button").innerText,
    };
})"""


class OpenRun:
    """What opens under the line of a run. It stays on this run when others come above."""

    def __init__(self, page, line):
        run = f"#runs .runrow[data-run-id='{line.get_attribute('data-run-id')}']"
        self.page = page
        self.line = page.locator(run)
        self.all = page.locator(f"{run} + .rd2")
        self.tabs = self.all.locator(".rmenu").get_by_role("button")
        self.open_tab = self.all.locator(".rmenu").get_by_role("button", pressed=True)
        self.content = self.all.locator(".rmenu + *")
        self.values = self.content.locator("pre")
        self.entries = self.content.locator(".fr")  # the lines of Errors, External calls and New
        self.graph = Graph(page, f"{run} + .rd2 .xg", f"{run} + .rd2 .xctl")
        self.panel = Panel(page, f"{run} + .rd2 .xside", "header small", title_level=5)

    def tab(self, name):
        return self.tabs.filter(has_text=re.compile(f"^{name}"))

    def value(self, title):
        """The data under a small title: Path, Query, Body, Message, Line, Raised in, Handled in."""
        return self.content.get_by_text(title, exact=True).locator("xpath=following-sibling::pre[1]")


class CompareHalf:
    """One of the two runs of the Compare page: 0 is on top."""

    def __init__(self, page, half):
        place = f"#cmpv .chalf[data-half='{half}']"
        self.all = page.locator(place)
        self.head = self.all.locator(".chead")
        self.graph = Graph(page, f"{place} .xg", f"{place} .xctl")
        self.panel = Panel(page, f"{place} .xside", "header small", title_level=5)
