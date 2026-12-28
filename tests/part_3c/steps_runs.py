"""What the tests of the pages Runs and Compare do again and again."""
from playwright.sync_api import expect

from locators import CompareHalf, OpenRun, RunsPage, TopBar
from steps_api import wait_for_graph, wait_until_in_sight


def open_runs(page, count):
    """Opens the page Runs and waits until it has this many lines."""
    expect(TopBar(page).open_tabs).to_have_count(1)  # the first page is there
    TopBar(page).tab("Runs").click()
    expect(TopBar(page).open_tabs).to_have_text(["Runs"])
    runs = RunsPage(page)
    expect(runs.runs).to_have_count(count)
    expect(runs.all).to_be_visible()  # a list of before can be there, still hidden
    return runs


def open_run(page, line, tab=None):
    """Opens the run of a line, and one of its tabs."""
    run = OpenRun(page, line)
    run.line.click()
    expect(run.all).to_be_visible()
    return open_tab(run, tab) if tab else run


def open_tab(run, tab):
    run.tab(tab).click()
    expect(run.open_tab).to_contain_text(tab)
    return run


def open_graph(page, line, names):
    """Opens a run on its graph, and waits until all its cards are in sight."""
    run = open_run(page, line, "Execution graph")
    wait_for_graph(page, names, run.graph)
    run.graph.area.scroll_into_view_if_needed()
    wait_until_in_sight(page, run.graph)
    return run


def compare(page, first, second):
    """From the lines of two runs to the page Compare. Gives its two halves."""
    runs = RunsPage(page)
    runs.compare(first).click()
    expect(runs.compare(second)).to_have_text("Compare with")
    runs.compare(second).click()
    expect(TopBar(page).open_tabs).to_contain_text(["Compare"])
    return CompareHalf(page, 0), CompareHalf(page, 1)


def words(element):
    """The text of an element on one line, with one space between the words."""
    return " ".join(element.inner_text().split())
