"""The top bar: the pages, the theme, and the page Compare that comes and goes."""
import pytest
from playwright.sync_api import expect

from locators import Overview, RunsPage, TopBar
from looks import is_dark
from waiting import wait_for_runs, wait_until


def wait_for_theme(page, dark):
    wait_until(page, lambda: is_dark(page), lambda now: now == dark, "dark" if dark else "light")


def test_each_tab_opens_its_page(start_app, open_page):
    page = open_page(start_app("01_shop").dashboard)
    top_bar = TopBar(page)
    expect(top_bar.open_tabs).to_have_text(["Overview"])
    expect(Overview(page).title).to_be_visible()
    expect(top_bar.tab("Compare")).to_be_hidden()
    for name in ["API", "Map", "Runs"]:
        top_bar.tab(name).click()
        expect(top_bar.open_tabs).to_have_text([name])
        expect(Overview(page).title).to_be_hidden()
    top_bar.tab("Overview").click()
    expect(top_bar.open_tabs).to_have_text(["Overview"])
    expect(Overview(page).title).to_be_visible()


@pytest.mark.parametrize("theme", ["light", "dark"])
def test_the_theme_is_first_that_of_the_system_then_the_one_chosen(start_app, new_visitor, theme):
    app = start_app("01_shop")
    visitor = new_visitor(theme=theme)
    page = visitor.new_page()
    page.goto(app.dashboard)
    system_is_dark = theme == "dark"
    wait_for_theme(page, system_is_dark)
    TopBar(page).theme.click()
    wait_for_theme(page, not system_is_dark)
    page.reload()
    expect(Overview(page).title).to_be_visible()
    wait_for_theme(page, not system_is_dark)
    page.close()
    next_visit = visitor.new_page()
    next_visit.goto(app.dashboard)
    expect(Overview(next_visit).title).to_be_visible()
    wait_for_theme(next_visit, not system_is_dark)


def test_compare_is_there_only_after_two_runs_were_compared(start_app, open_page):
    app = start_app("01_shop")
    app.get("/items", 2)
    page = open_page(app.dashboard)
    top_bar, runs_page = TopBar(page), RunsPage(page)
    wait_for_runs(Overview(page), 2)
    top_bar.tab("Runs").click()
    runs_page.compare(runs_page.runs.nth(0)).click()
    expect(top_bar.tab("Compare")).to_be_hidden()
    runs_page.compare(runs_page.runs.nth(1)).click()
    expect(top_bar.tab("Compare")).to_be_visible()
    top_bar.tab("Overview").click()
    expect(top_bar.open_tabs).to_have_text(["Overview"])
    top_bar.close_compare.click()
    expect(top_bar.tab("Compare")).to_be_hidden()
    expect(top_bar.open_tabs).to_have_text(["Overview"])
