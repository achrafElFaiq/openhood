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
    """The functions that a run called."""

    def __init__(self, page):
        self.page = page
        self.area = page.locator("#canvas")
        self.world = page.locator("#world")
        self.cards = self.world.locator(".card")
        self.links = page.locator("#edges path.ln")

    def card(self, name):
        return self.cards.filter(has=self.page.get_by_text(name, exact=True))

    def button(self, title):
        return self.page.locator("#rightctl").get_by_title(title, exact=True)

    def read(self):
        """All the graph in one step. A link is (caller, called), found with the ends of its line."""
        return self.page.evaluate(READ_GRAPH)


WHAT_MOVES = "#world, #world .card, #tree .rr"  # the graph, its cards, and the lines of the list

READ_GRAPH = """() => {
    const area = document.querySelector("#canvas").getBoundingClientRect();
    const cards = [...document.querySelectorAll("#world .card")].map(card => ({
        name: card.querySelector(".nm") ? card.querySelector(".nm").textContent : card.innerText.split("\\n").pop(),
        library: card.classList.contains("libbox"),
        number: (card.querySelector(".num") || {textContent: ""}).textContent,
        line: card.dataset.t || "",
        external: card.innerText.includes("External"),
        left: card.offsetLeft, top: card.offsetTop, width: card.offsetWidth, height: card.offsetHeight,
        box: (({x, y, width, height}) => ({x, y, width, height}))(card.getBoundingClientRect()),
        in_sight: (box => {
            const inside = box.left >= area.left && box.right <= area.right && box.top >= area.top && box.bottom <= area.bottom;
            if (box.height < 4) return inside;  // too small to be under the pointer
            const seen = document.elementFromPoint(box.x + box.width / 2, box.y + box.height / 2);
            return inside && seen !== null && card.contains(seen);
        })(card.getBoundingClientRect()),
    }));
    const at = (x, y) => (cards.find(card => x >= card.left - 8 && x <= card.left + card.width + 8
        && y >= card.top - 8 && y <= card.top + card.height + 8) || {name: "nothing"}).name;
    const links = [...document.querySelectorAll("#edges g")].map(link => {
        const start = link.querySelector("path.ln").getPointAtLength(0);
        const [x, y] = link.querySelector("path.head").getAttribute("d").match(/-?[\\d.]+/g).map(Number);
        return [at(start.x, start.y), at(x, y)];
    });
    return {cards, links};
}""".replace("\\\\", "\\")


class Panel:
    """The panel of a function, on the right."""

    def __init__(self, page):
        self.page = page
        self.all = page.locator("#side.open")
        self.title = self.all.get_by_role("heading", level=2)
        self.place = self.all.locator("#s-sub")  # the time of the run, the file and the lines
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
    def __init__(self, page):
        self.open_route = page.locator("#mapv .rr.sel")


class RunsPage:
    def __init__(self, page):
        self.filter = page.locator("#runs .ihead .ichip.on")
        self.picked_route = page.locator("#runs .rpick button").first
        self.runs = page.locator("#runs .runrow[data-run-id]")
        self.open_run = page.locator("#runs .runrow.open")

    def compare(self, run):
        return run.get_by_role("button", name="Compare")
