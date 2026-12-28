"""An open run: what each tab holds, compared with what was sent, answered, raised and called."""
import json

import pytest
from playwright.sync_api import expect
from websockets.sync.client import connect

from apps import running_app
from locators import RunsPage, TopBar
from steps_api import point_at
from steps_runs import open_graph, open_run, open_runs, open_tab, words

ORDER = {"name": "Zoé <b>", "quantity": 2, "address": {"street": "Rue", "number": 3}}
SECRETS = ["pw-secret-1", "tk-secret-2", "answer-secret-42"]


@pytest.fixture(scope="module")
def shop(outside, tmp_path_factory):
    with running_app("17_every_kind", tmp_path_factory.mktemp("data")) as app:
        app.get("/nothing")
        yield app


@pytest.fixture
def visit(shop, open_page):
    """Sends a request, and opens its run."""

    def visit(method, path, tab=None, **content):
        shop.send(method, path, **content)
        return open_newest(open_page, shop, tab)

    return visit


def open_newest(open_page, app, tab=None, others=0):
    """`others` is the number of runs that were not sent with `app.send`."""
    page = open_page(app.dashboard)
    expect(TopBar(page).open_tabs).to_have_count(1)
    TopBar(page).tab("Runs").click()
    runs = RunsPage(page)
    expect(runs.chip("All")).to_have_text(f"All {len(app.answers) + others}")
    return open_run(page, runs.runs.first, tab)


def as_json(element):
    return json.loads(element.inner_text())


# Input


def test_input_is_open_first_and_holds_the_body(visit):
    run = visit("POST", "/order", json=ORDER)
    expect(run.open_tab).to_have_text("Input")
    assert as_json(run.values) == ORDER


def test_the_values_of_the_path_and_of_the_query(visit):
    run = visit("GET", "/items/a%20b?size=3&word=%C3%A9%26%2B&other=1")
    assert as_json(run.value("Path")) == {"item": "a b"}
    assert as_json(run.value("Query")) == {"size": "3", "word": "é&+", "other": "1"}
    expect(run.content.get_by_text("Body", exact=True)).to_have_count(0)


def test_a_path_that_holds_slashes(visit):
    run = visit("GET", "/strange/a/b%20%F0%9F%8D%8E")
    assert as_json(run.value("Path")) == {"word": "a/b 🍎"}
    expect(run.content.get_by_text("Body", exact=True)).to_have_count(0)  # nothing was sent in a body


def test_the_fields_of_a_form(visit):
    assert as_json(visit("POST", "/form", data={"name": "Zoé & +", "age": "4"}).values) == {"name": "Zoé & +", "age": "4"}


def test_a_file_is_described(visit):
    run = visit("POST", "/upload", data={"title": "t"}, files={"file": ("a.bin", b"\0\1\2abc")})
    expect(run.content).to_contain_text("bytes")
    expect(run.content).to_contain_text("multipart/form-data")
    open_tab(run, "Returned")
    assert as_json(run.values) == {"name": "a.bin", "size": 6, "title": "t"}


def test_nothing_was_sent_and_nothing_was_answered(visit):
    run = visit("GET", "/nothing")
    expect(run.content).to_contain_text("Nothing")
    open_tab(run, "Returned")
    expect(run.content).to_contain_text("Nothing")


def test_a_websocket(start_app, open_page):
    shop = start_app("17_every_kind")
    with connect(shop.url.replace("http", "ws") + "/talk/room1") as talk:
        talk.send("hello")
        assert talk.recv() == "HELLO"
    run = open_newest(open_page, shop, others=1)
    expect(run.line).to_contain_text("WEBSOCKET")
    assert as_json(run.value("Path")) == {"room": "room1"}
    # The path is not a body: it was not sent twice.
    body = run.content.get_by_text("Body", exact=True)
    assert body.count() == 0 or "hello" in run.value("Body").inner_text()


# Returned


def test_a_refused_request(visit):
    run = visit("POST", "/order", json={"name": "x"})
    assert as_json(run.values) == {"name": "x"}
    open_tab(run, "Returned")
    detail = as_json(run.values)["detail"]
    assert [error["loc"] for error in detail] == [["body", "quantity"], ["body", "address"]]
    expect(run.tab("Execution graph")).to_be_disabled()


def test_json_is_laid_out_with_the_numbers_as_they_were_sent(visit):
    run = visit("GET", "/numbers", "Returned")
    assert run.values.inner_text() == '{\n  "price": 6.0,\n  "id": 12345678901234567890\n}'


@pytest.mark.parametrize(
    "path, text",
    [
        ("/text", "first line\n  second <b>line</b>"),
        ("/html", "<script>window.attacked = true</script><h1>Title</h1>"),
        ("/stream", "".join(f"part {number}\n" for number in range(5))),
        ("/crash", "Internal Server Error"),
    ],
)
def test_a_text_is_shown_as_it_was_answered(visit, path, text):
    run = visit("GET", path, "Returned")
    assert run.values.text_content() == text
    assert run.page.evaluate("window.attacked") is None


def test_an_image_is_described(visit):
    expect(visit("GET", "/image", "Returned").content).to_contain_text("70 bytes, image/png")


def test_a_wrong_json_is_shown_as_it_was_sent(visit):
    sent = '{"a": tru<b>, "é": }'
    run = visit("POST", "/json", content=sent.encode(), headers={"content-type": "application/json"})
    expect(run.values).to_have_text(sent)


@pytest.mark.parametrize("size", [100_000, 200_000, 1_000_000])
def test_a_body_is_whole_up_to_200000_bytes_then_says_what_is_missing(visit, size):
    sent = '{"text":"' + "x" * (size - 11) + '"}'
    run = visit("POST", "/json", content=sent.encode(), headers={"content-type": "application/json"})
    assert run.page.evaluate("document.documentElement.scrollWidth <= innerWidth"), "the page got wider"
    check_long(run.values.text_content(), sent)
    open_tab(run, "Returned")
    assert run.page.evaluate("document.documentElement.scrollWidth <= innerWidth"), "the page got wider"
    check_long(run.values.text_content(), '{"received":' + sent + "}")


def check_long(shown, whole):
    """The first 200,000 bytes, then how many are missing."""
    missing = len(whole) - 200_000
    if missing <= 0:
        assert json.loads(shown) == json.loads(whole)
    else:
        start, _, end = shown.rpartition("…")
        assert start.rstrip() == whole[:200_000]
        assert end.strip() == f"+{missing:,} bytes"


def test_strange_and_long_values(visit):
    word = "<script>window.attacked=1</script>🍎مرحبا\"&'" + "w" * 2000
    run = visit("POST", "/json", json={word: [word]})
    assert as_json(run.values) == {word: [word]}
    open_tab(run, "Returned")
    assert as_json(run.values) == {"received": {word: [word]}}
    assert run.page.evaluate("window.attacked") is None
    assert run.page.evaluate("document.documentElement.scrollWidth <= innerWidth"), "the page got wider"


# Errors


def test_an_error_nobody_handled_opens_with_its_line(visit):
    run = visit("GET", "/crash?word=%3Cb%3Ethis", "Errors")
    assert words(run.entries) == "ValueError cannot use <b>this Not handled"
    expect(run.tab("Errors")).to_have_text("Errors 1")
    run.entries.click()
    expect(run.value("Message")).to_have_text("cannot use <b>this")
    expect(run.value("Line")).to_have_text('raise ValueError(f"cannot use {word}")')
    expect(run.value("Raised in")).to_have_text("broken()")
    expect(run.content.get_by_text("Handled in", exact=True)).to_have_count(0)


def test_an_error_that_was_handled_says_where(visit):
    run = visit("GET", "/handled", "Errors")
    assert words(run.entries) == "ValueError cannot use that Handled"
    run.entries.click()
    expect(run.value("Raised in")).to_have_text("broken()")
    expect(run.value("Handled in")).to_have_text("handled()")


def test_an_error_sent_as_an_answer(visit):
    run = visit("GET", "/refused", "Errors")
    for text in ["HTTPException", "already here", "Sent as answer"]:
        expect(run.entries).to_contain_text(text)


def test_every_error_of_a_run_is_there(visit):
    run = visit("GET", "/five-errors", "Errors")
    expect(run.entries).to_have_count(5)
    for entry, name in zip(run.entries.all(), ["ValueError", "KeyError", "TypeError", "IndexError", "LookupError"]):
        expect(entry).to_contain_text(name)
        expect(entry).to_contain_text("Handled")


# External calls


def test_each_outside_address_with_its_function_and_how_many_times(visit, outside):
    run = visit("GET", f"/outside?times=3&ports={outside[0]},{outside[1]}", "External calls")
    expect(run.tab("External calls")).to_contain_text("6")
    assert [words(entry) for entry in run.entries.all()] == [
        f"localhost:{port} fetch() × 3" for port in outside[:2]
    ]


# New


def test_what_a_run_did_for_the_first_time_then_nothing(start_app, open_page, outside):
    app = start_app("17_every_kind")
    app.get("/nothing")
    expected = {
        "/crash": ["crash() calls broken()", "broken() fails with ValueError", "broken() receives word text"],
        "/handled": ["handled() calls broken()", "handled() handles ValueError", "handled() returns text"],
        f"/outside?ports={outside[0]}": [f"fetch() calls outside localhost:{outside[0]}", "outside() calls fetch()"],
    }
    for path, facts in expected.items():
        app.get(path)
        run = open_newest(open_page, app, "New")
        shown = words(run.content)
        assert [fact for fact in facts if fact not in shown] == [], shown
        app.get(path)
        expect(open_newest(open_page, app).tab("New")).to_be_disabled()
    app.send("POST", "/order", json={"name": "x"})
    shown = words(open_newest(open_page, app, "New").content)
    assert "POST /order refuses" in shown and "quantity" in shown and "address" in shown


# The tabs


def test_a_tab_with_nothing_cannot_be_clicked(visit):
    run = visit("GET", "/text")
    for name in ["Errors", "External calls"]:
        expect(run.tab(name)).to_be_disabled()
        expect(run.tab(name)).to_contain_text("0")
    expect(run.tab("Execution graph")).to_be_enabled()


def test_a_secret_is_hidden_everywhere(shop, open_page):
    shop.send("POST", "/login?token=tk-secret-2", json={"user": "ann", "password": "pw-secret-1", "token": "tk-secret-2"})
    page = open_page(shop.dashboard)
    expect(TopBar(page).open_tabs).to_have_count(1)
    TopBar(page).tab("Runs").click()
    expect(RunsPage(page).chip("All")).to_have_text(f"All {len(shop.answers)}")
    line = RunsPage(page).runs.first
    run = open_run(page, line)
    seen = [page.content()]
    assert as_json(run.value("Body")) == {"user": "ann", "password": "•••", "token": "•••"}
    open_tab(run, "Returned")
    assert as_json(run.values) == {"user": "ann", "token": "•••"}
    seen.append(page.content())
    run.line.click()
    run = open_graph(page, line, ["POST /login", "login()", "check_password()"])
    for card, name in [("login()", "credentials"), ("check_password()", "password")]:
        run.graph.card(card).click()
        expect(run.panel.title).to_have_text(card)
        expect(point_at(page, run.panel, 0, name).all).to_contain_text("•••")
        seen.append(page.content())
    assert [secret for secret in SECRETS if any(secret in text for text in seen)] == []


def test_100_runs_at_the_same_moment_open_on_their_own_content(start_app, open_page):
    app = start_app("17_every_kind")
    app.get_together([f"/items/{number}?size={number}" for number in range(100)], at_once=50)
    page = open_page(app.dashboard)
    runs = open_runs(page, 100)
    for number in [0, 37, 99]:
        run = open_run(page, runs.run_of(f"/items/{number}"))
        assert as_json(run.value("Path")) == {"item": str(number)}
        open_tab(run, "Returned")
        assert as_json(run.values) == {"item": str(number), "size": number, "word": ""}
        run.line.click()
