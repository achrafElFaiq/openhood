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
    def __init__(self, page):
        self.open_route = page.locator("#tree section.ropen .rr")
        self.route_lines = page.locator("#tree .rr")
        self.run = page.locator("#tree section.ropen").get_by_title("Run", exact=True)
        self.stop = page.locator("#tree section.ropen").get_by_title("Stop", exact=True)
        self.answer = page.locator("#runout")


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
