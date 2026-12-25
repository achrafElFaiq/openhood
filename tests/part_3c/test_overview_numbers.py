"""The numbers, the routes and the lists of the Overview are those of the requests that were sent."""
import socket

import pytest
from playwright.sync_api import expect

from apps import running_app
from expected import check_duration, seconds_shown
from locators import ApiPage, Overview, TopBar
from looks import colour, texts
from waiting import wait_for_runs

# Route, how many times it is called, and the status the client gets
FAILURES = [
    ("/status/503", 5, 503),
    ("/forbidden", 4, 403),
    ("/key", 3, 500),
    ("/status/404", 2, 404),
    ("/value", 1, 500),
    ("/fine", 6, 200),
    ("/moved", 2, 307),
    ("/caught", 1, 200),
]


@pytest.fixture(scope="module")
def failures(tmp_path_factory):
    with running_app("09_failures", tmp_path_factory.mktemp("data")) as app:
        for path, times, status in FAILURES:
            assert app.get(path, times).status == status
        yield app


@pytest.fixture
def failures_page(failures, open_page):
    overview = Overview(open_page(failures.dashboard))
    wait_for_runs(overview, 24)
    return overview


@pytest.fixture(scope="module")
def calls(outside, tmp_path_factory):
    """8 outside addresses: the first is called 9 times in 2 runs, the next ones 7, 6, 5, 4, 3, 2 times and once."""
    with running_app("10_outside", tmp_path_factory.mktemp("data")) as app:
        app.get(f"/one?port={outside[0]}&times=8")
        app.get(f"/two?port={outside[0]}")
        for port, times in zip(outside[1:], [7, 6, 5, 4, 3, 2, 1]):
            app.get(f"/one?port={port}&times={times}")
        app.get("/none")
        yield app


@pytest.fixture
def calls_page(calls, open_page):
    overview = Overview(open_page(calls.dashboard))
    wait_for_runs(overview, 10)
    return overview


def test_title_version_summary_and_description(start_app, open_page):
    page = open_page(start_app("01_shop").dashboard)
    overview = Overview(page)
    expect(overview.title).to_have_text("Shop")
    for text in ["1.2", "Sells fruit.", "Orders and stock."]:
        expect(overview.head).to_contain_text(text)
    assert "shop" in page.title().lower()


def test_six_numbers(failures_page):
    expect(failures_page.numbers).to_have_count(6)
    expect(failures_page.number("Failed")).to_have_text("15")  # 5 + 4 + 3 + 2 + 1
    expect(failures_page.number("Routes run")).to_have_text("7 of 12")  # /status/503 and /status/404 are one route
    expect(failures_page.number("External")).to_have_text("0")
    expect(failures_page.last_status()).to_have_text("200")


def test_routes_are_sorted_by_failures_then_runs_then_never_run(failures_page):
    expect(failures_page.count("Routes")).to_have_text("12")
    lines = [line.split("\n") for line in texts(failures_page.routes())]
    assert [line[:4] for line in lines[:7]] == [
        ["GET", "/status/{code}", "7", "7"],
        ["GET", "/forbidden", "4", "4"],
        ["GET", "/key", "3", "3"],
        ["GET", "/value", "1", "1"],
        ["GET", "/fine", "6", "0"],
        ["GET", "/moved", "2", "0"],
        ["GET", "/caught", "1", "0"],
    ]
    never = lines[7:]
    assert {line[1] for line in never} == {"/number", "/sold-out", "/silent", "/after", "/until-the-client-leaves"}
    assert all("Never run" in line for line in never)


def test_status_of_the_last_run_of_each_route(failures_page):
    for path, status in [("/status/{code}", "404"), ("/forbidden", "403"), ("/key", "500"), ("/moved", "307")]:
        expect(failures_page.status(failures_page.route("GET", path))).to_have_text(status)


def test_a_route_never_run_has_only_the_api_button(failures_page):
    never = failures_page.route("GET", "/silent").get_by_role("button")
    expect(never).to_have_text(["API"])
    run = failures_page.route("GET", "/fine").get_by_role("button")
    expect(run).to_have_text(["API", "Map", "Runs"])


def test_errors_are_the_six_most_frequent_and_all_are_counted(failures_page):
    # 4 statuses with no error (503, 404) or with one (403, 500), 3 classes, and 500 on two routes
    expect(failures_page.count("Errors")).to_have_text("8")
    lines = [line.split("\n") for line in texts(failures_page.errors())]
    assert [line[-1] for line in lines] == ["5", "4", "4", "3", "3", "2"]
    assert sorted(lines) == sorted(
        [
            ["503", "GET /status/{code}", "5"],
            ["403", "GET /forbidden", "4"],
            ["HTTPException 403", "GET /forbidden", "4"],
            ["500", "GET /key", "3"],
            ["KeyError", "GET /key", "3"],
            ["404", "GET /status/{code}", "2"],
        ]
    )


def test_external_lists_the_six_most_called_addresses_and_counts_all(calls_page, outside):
    expect(calls_page.number("External")).to_have_text("8")
    expect(calls_page.count("External")).to_have_text("8")
    lines = [line.split("\n") for line in texts(calls_page.external())]
    assert [(line[0], line[-1]) for line in lines] == [
        (f"localhost:{port}", calls) for port, calls in zip(outside, ["9", "7", "6", "5", "4", "3"])
    ]
    assert "2 runs" in lines[0][1]
    assert "1 run" in lines[1][1]


def test_addresses_called_as_often_are_in_the_order_of_the_calls(start_app, open_page, outside):
    app = start_app("17_every_kind")
    app.get(f"/outside?ports={','.join(map(str, outside[:5]))}")
    overview = Overview(open_page(app.dashboard))
    wait_for_runs(overview, 1)
    assert [line.split("\n")[0] for line in texts(overview.external())] == [f"localhost:{port}" for port in outside[:5]]


def test_external_line_names_functions_and_routes_under_the_pointer(calls_page):
    first, second = calls_page.external().nth(0), calls_page.external().nth(1)
    first.hover()
    for name in ["fetch()", "fetch_again()", "GET /one", "GET /two"]:
        assert name in first.get_attribute("title")
    second.hover()
    assert "fetch()" in second.get_attribute("title") and "GET /one" in second.get_attribute("title")
    assert "fetch_again()" not in second.get_attribute("title") and "/two" not in second.get_attribute("title")


def test_times_of_the_runs_and_their_median(start_app, open_page):
    app = start_app("02_pace")
    waits = [2, 0, 1]
    answers = [app.get(f"/wait?seconds={wait}") for wait in waits]
    overview = Overview(open_page(app.dashboard))
    wait_for_runs(overview, 3)
    # Of three runs, two lasted 1 s or more, and two lasted no more than the second longest time since they were sent.
    longest = sorted(answer.age for answer in answers)[1]
    check_duration(overview.number("Median time").inner_text(), 1, longest)
    check_duration(overview.route("GET", "/wait").inner_text().split("\n")[4], 1, longest)
    # With a fourth run, the median is one of the two in the middle.
    answers.append(app.get("/wait?seconds=2"))
    wait_for_runs(overview, 4)
    longest = sorted(answer.age for answer in answers)[2]
    check_duration(overview.number("Median time").inner_text(), 1, longest)


def test_one_bar_for_each_of_the_last_36_runs(start_app, open_page):
    app = start_app("02_pace")
    app.get("/fail", 4)
    app.get("/wait?seconds=wrong", 4)  # the 4 oldest runs of /wait: they have no bar
    app.get("/wait", 34)
    app.get("/wait?seconds=wrong", 2)
    overview = Overview(open_page(app.dashboard))
    wait_for_runs(overview, 44)
    bars = overview.bars(overview.route("GET", "/wait"))
    expect(bars).to_have_count(36)
    assert [colour(bar, "fill") for bar in bars.all()] == ["blue"] * 34 + ["red"] * 2
    expect(overview.bars(overview.route("GET", "/fail"))).to_have_count(4)


def test_new_lists_what_the_code_did_for_the_first_time(start_app, open_page, outside):
    app = start_app("01_shop", OUTSIDE_URL=f"http://localhost:{outside[0]}")
    app.get("/items")
    overview = Overview(open_page(app.dashboard))
    wait_for_runs(overview, 1)
    expect(overview.news().filter(has_text="price()").filter(has_text="returns number")).to_have_count(1)

    app.get("/stock")
    wait_for_runs(overview, 2)
    line = overview.news().filter(has_text="load_stock()").filter(has_text=f"calls outside localhost:{outside[0]}")
    expect(line).to_have_count(1)
    news = texts(overview.news())
    assert len(news) <= 8
    from_the_stock = [text for text in news if "stock" in text]
    assert news[: len(from_the_stock)] == from_the_stock, "the newest are not first"

    app.get("/items")  # nothing new
    wait_for_runs(overview, 3)
    assert names(texts(overview.news())) == names(news)


def names(news):
    """The lines without their time."""
    return [text.rsplit("\n", 1)[0] for text in news]


def test_what_is_a_failure_and_what_is_not(start_app, open_page):
    app = start_app("09_failures")
    for path in ["/fine", "/moved", "/caught", "/status/204"]:
        app.get(path)
    leave_before_the_answer(app)
    page = open_page(app.dashboard)
    overview = Overview(page)
    wait_for_runs(overview, 5)
    expect(overview.number("Failed")).to_have_text("0")
    expect(overview.section("Errors")).to_contain_text("No failing runs.")
    app.get("/silent")  # no answer
    wait_for_runs(overview, 6)
    expect(overview.number("Failed")).to_have_text("1")
    assert app.get("/after").status == 200  # an error nobody handled, after the answer
    wait_for_runs(overview, 7)
    expect(overview.number("Failed")).to_have_text("2")
    expect(overview.errors().filter(has_text="OSError")).to_contain_text("GET /after")


def leave_before_the_answer(app):
    host, port = app.url.removeprefix("http://").split(":")
    with socket.create_connection((host, int(port))) as client:
        client.sendall(b"GET /until-the-client-leaves HTTP/1.1\r\nHost: test\r\n\r\n")
        app.printed("(waiting for the client)")


def test_a_run_stopped_from_the_dashboard_is_not_a_failure(start_app, open_page):
    app = start_app("09_failures")
    page = open_page(app.dashboard)
    overview, api = Overview(page), ApiPage(page)
    overview.route("GET", "/until-the-client-leaves").get_by_role("button", name="API").click()
    api.run.click()
    app.printed("(waiting for the client)")
    api.stop.click()
    expect(api.answer).to_contain_text("Stopped")
    TopBar(page).tab("Overview").click()
    wait_for_runs(overview, 1)
    expect(overview.number("Failed")).to_have_text("0")
    expect(overview.section("Errors")).to_contain_text("No failing runs.")


def test_colours_of_methods_and_statuses(start_app, open_page, failures_page):
    page = open_page(start_app("06_same_path").dashboard)
    overview = Overview(page)
    for method, path, name in [
        ("GET", "/baskets", "green"),
        ("POST", "/baskets", "blue"),
        ("PUT", "/basket", "amber"),
        ("PATCH", "/basket", "amber"),
        ("DELETE", "/basket", "red"),
    ]:
        assert colour(overview.method(overview.route(method, path))) == name, method
    for path, name in [("/fine", "green"), ("/moved", "blue"), ("/forbidden", "orange"), ("/key", "red")]:
        assert colour(failures_page.status(failures_page.route("GET", path))) == name, path


def test_durations_are_written_as_in_the_spec(failures_page):
    shown = [line.split("\n")[4] for line in texts(failures_page.routes())[:7]]
    for text in shown:
        seconds_shown(text)  # fails when it is not written as a duration
