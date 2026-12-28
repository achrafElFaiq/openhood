"""Waits for something to become true. An expired wait fails and says what was seen last."""
import time

from playwright.sync_api import expect

from apps import LIMIT


def wait_until(page, read, is_right, what):
    """Reads again and again until the value is right. Gives the right value."""
    end = time.monotonic() + LIMIT
    while time.monotonic() < end:
        value = read()
        if is_right(value):
            return value
        page.wait_for_timeout(50)
    raise AssertionError(f"after {LIMIT} s, still not: {what}. Last seen: {value!r}")


def wait_for_runs(overview, count):
    """A run is saved when the page counts it."""
    expect(overview.number("Runs")).to_have_text(f"{count:,}")
