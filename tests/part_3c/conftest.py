"""What the tests share: the browser, the pages (watched for errors), the apps."""
import pytest
from playwright.sync_api import expect, sync_playwright

from apps import LIMIT, Relay, outside_servers, running_app
from expected import TIME_ZONE

expect.set_options(timeout=LIMIT * 1000)


def pytest_configure(config):
    config.addinivalue_line("markers", "app_stops: the app is stopped, so the browser may report lost connections")


@pytest.fixture(scope="session")
def browser():
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        yield browser
        browser.close()


@pytest.fixture
def new_visitor(browser, request):
    """Gives browsers that never opened the dashboard. Every error of their pages fails the test at its end."""
    contexts, errors = [], []

    def note(error):
        lost_connection = "net::ERR_" in error
        if not (lost_connection and request.node.get_closest_marker("app_stops")):
            errors.append(error)

    def make(width=1440, height=900, theme="light"):
        context = browser.new_context(
            viewport={"width": width, "height": height}, color_scheme=theme, locale="en-US", timezone_id=TIME_ZONE
        )
        contexts.append(context)
        context.set_default_timeout(LIMIT * 1000)
        context.on("console", lambda message: message.type == "error" and note(message.text))
        context.on("weberror", lambda error: note(str(error.error)))
        return context

    yield make
    for context in contexts:
        context.close()
    assert errors == [], "errors in the console of the browser"


@pytest.fixture
def open_page(new_visitor):
    """Opens a dashboard in a new browser."""

    def open_page(address, **visitor):
        page = new_visitor(**visitor).new_page()
        page.goto(address)
        return page

    return open_page


@pytest.fixture
def start_app(tmp_path):
    """Starts projects, each with its own data folder. They are stopped at the end of the test."""
    started = []

    def start(project, **settings):
        context = running_app(project, tmp_path / str(len(started)), **settings)
        app = context.__enter__()
        started.append(context)
        return app

    yield start
    for context in started:
        context.__exit__(None, None, None)


@pytest.fixture
def relay():
    relay = Relay()
    yield relay
    relay.stop()


@pytest.fixture(scope="module")
def outside():
    """The ports of 8 servers that play the outside world. Largest first: a list sorted by port is never in the order of the calls."""
    with outside_servers(8) as ports:
        yield sorted(ports, reverse=True)
