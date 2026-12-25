"""The form of a route: its fields, and what the app receives, which is exactly what was typed."""
import hashlib

import pytest
from playwright.sync_api import expect

from locators import ApiPage, Overview, RunsPage, TopBar
from steps_api import open_api, open_route, received, run_route, wait_for_answer
from waiting import wait_for_runs

STRANGE_TEXTS = {
    "accents": "éàüñ Œuvre",
    "emoji and Arabic": "🍎👩‍👩‍👧 مرحبا بالعالم",
    "spaces": "  two  spaces  ",
    "signs of an address": "a/b&c=d+e%20f?g#h;i",
    "only a percent": "100%",
    "quotes": "it's \"quoted\" \\ `done`",
    "html": "<script>window.attacked = true</script>",
    "long": "0123456789" * 1000,
}


@pytest.fixture
def forms(start_app):
    return start_app("13_forms")


@pytest.fixture
def page(forms, open_page):
    page = open_page(forms.dashboard)
    open_api(page)
    return page


# The fields


def test_each_parameter_has_its_place_type_limits_and_description(page):
    api = open_route(page, "GET", "/path/{word}/{number}")
    for text in ["required", "path", "integer", "1", "99", "Between one and ninety-nine."]:
        expect(api.row("number")).to_contain_text(text)
    api = open_route(page, "GET", "/headers")
    expect(api.row("x-token")).to_contain_text("header")
    expect(api.row("session")).to_contain_text("cookie")
    expect(api.row("session")).not_to_contain_text("required")


def test_a_field_starts_with_its_default(page):
    api = open_route(page, "GET", "/query")
    expect(api.field("count")).to_have_value("7")
    expect(api.field("needed_size")).to_have_value("large")
    expect(api.field("text")).to_have_value("")


@pytest.mark.parametrize(
    "path, name, choices, required",
    [
        ("/query", "needed_size", ["small", "large"], False),
        ("/query", "size", ["small", "large"], False),
        ("/query", "flag", ["true", "false"], False),
        ("/choices", "strict", ["true", "false"], True),
        ("/choices", "loud", ["true", "false"], False),
    ],
)
def test_an_enum_and_a_bool_are_a_list_to_choose_from(page, path, name, choices, required):
    api = open_route(page, "GET", path)
    expect(api.field(name)).to_be_visible()
    assert api.field(name).evaluate("field => field.tagName") == "SELECT", "it is a field to type in"
    options = api.field(name).locator("option").all_text_contents()
    assert sorted(option.strip() for option in options if option.strip()) == sorted(choices)
    if not required:
        assert any(not option.strip() for option in options), "no empty choice"


def test_no_parameter_and_a_websocket(page):
    expect(open_route(page, "GET", "/nothing").open_card).to_contain_text("No parameters")
    api = open_route(page, "WEBSOCKET", "/talk/{room}")
    expect(api.open_card).to_contain_text("room")
    expect(api.run).to_have_count(0)


@pytest.mark.parametrize(
    "method, path, name",
    [
        ("GET", "/bearer", "token"),
        ("GET", "/oauth", "token"),
        ("GET", "/basic", "user:password"),
        ("GET", "/key", "X-API-Key"),
        ("POST", "/form", "password"),
    ],
)
def test_a_secret_is_hidden_while_it_is_typed(page, method, path, name):
    expect(open_route(page, method, path).field(name)).to_have_attribute("type", "password")


# What the app receives


@pytest.mark.parametrize("text", STRANGE_TEXTS.values(), ids=STRANGE_TEXTS.keys())
def test_a_text_is_received_as_typed(page, forms, text):
    run_route(page, "/text", value=text)
    assert received(page, forms, 1) == [{"value": text, "given": True}]
    assert page.evaluate("window.attacked") is None


def test_every_kind_of_query_parameter(page, forms):
    api = open_route(page, "GET", "/query")
    api.field("text").fill("hello")
    api.field("words").fill("a,b c,é&")
    api.field("needed_size").select_option("small")
    api.run.click()
    wait_for_answer(page, 200)
    assert received(page, forms, 1) == [
        {"text": "hello", "optional": None, "count": 7, "words": ["a", "b c", "é&"], "size": None,
         "needed_size": "small", "flag": None}
    ]


def test_an_empty_optional_field_is_not_sent(page, forms):
    run_route(page, "/text")
    assert received(page, forms, 1) == [{"value": None, "given": False}]


def test_the_parameters_of_a_path(page, forms):
    run_route(page, "/path/{word}/{number}", word="é 🍎 100% a&b+c?d#e", number="5")
    run_route(page, "/file/{where:path}", where="a b/c+d/é.txt")
    assert received(page, forms, 2) == [{"word": "é 🍎 100% a&b+c?d#e", "number": 5}, {"where": "a b/c+d/é.txt"}]


def test_a_header_and_a_cookie(page, forms):
    run_route(page, "/headers", **{"x-token": "abc: d,e", "session": "s-1"})
    assert received(page, forms, 1) == [{"x_token": "abc: d,e", "session": "s-1"}]


@pytest.mark.parametrize(
    "path, name, typed, expected",
    [
        ("/bearer", "token", "abc.DEF-1", {"token": "abc.DEF-1"}),
        ("/oauth", "token", "abc.DEF-1", {"token": "abc.DEF-1"}),
        ("/basic", "user:password", "ann:p:w /+", {"user": "ann", "password": "p:w /+"}),
        ("/key", "X-API-Key", "k&1=2", {"key": "k&1=2"}),
    ],
)
def test_the_credentials(page, forms, path, name, typed, expected):
    run_route(page, path, **{name: typed})
    assert received(page, forms, 1) == [expected]


def test_the_example_of_a_json_body_can_be_sent_as_it_is(page, forms):
    open_route(page, "POST", "/order").run.click()
    wait_for_answer(page, 200)
    [order] = received(page, forms, 1)
    assert set(order) == {"name", "quantity", "price", "gift", "day", "size", "tags", "address", "note"}
    assert set(order["address"]) == {"street", "number"}
    assert 1 <= order["quantity"] <= 10


def test_the_example_of_the_app_is_used_when_there_is_one(page, forms):
    open_route(page, "POST", "/example").run.click()
    wait_for_answer(page, 200)
    assert received(page, forms, 1) == [{"city": "Fès"}]


@pytest.mark.parametrize("key", ["Control", "Meta"])
def test_a_json_body_is_sent_as_typed_with_the_keyboard(page, forms, key):
    api = open_route(page, "POST", "/raw")
    api.body.fill('{\n  "text": "é 🍎 \\n <b>&+% \\"",\n  "id": 12345678901234567890,\n  "price": 6.0,\n  "none": null\n}')
    api.body.press(f"{key}+Enter")
    wait_for_answer(page, 200)
    body = received(page, forms, 1)[0]["body"]
    assert body == {"text": 'é 🍎 \n <b>&+% "', "id": 12345678901234567890, "price": 6.0, "none": None}
    assert isinstance(body["price"], float)


def test_the_fields_of_a_form(page, forms):
    run_route(page, "/form", method="POST", name="Zoé & fils + 🍎 = 100%", password="p&w=1")
    assert received(page, forms, 1) == [{"name": "Zoé & fils + 🍎 = 100%", "password": "p&w=1", "age": 30}]


def as_file(name, content):
    return {"name": name, "mimeType": "application/octet-stream", "buffer": content}


def described(name, content):
    return [name, len(content), hashlib.sha256(content).hexdigest()]


@pytest.mark.parametrize(
    "name, content", [("été 🍎 1.bin", bytes(range(256)) * 5000), ("empty.txt", b"")], ids=["every byte", "empty"]
)
def test_a_file_is_received_byte_by_byte(page, forms, name, content):
    api = open_route(page, "POST", "/upload")
    api.field("file").set_input_files(as_file(name, content))
    api.field("title").fill("à lire")
    api.run.click()
    wait_for_answer(page, 200)
    assert received(page, forms, 1) == [{"file": described(name, content), "title": "à lire"}]


def test_several_files_when_the_route_takes_a_list(page, forms):
    api = open_route(page, "POST", "/uploads")
    api.field("files").set_input_files([as_file("a.bin", b"\r\n\x00"), as_file("b.bin", b"second")])
    api.run.click()
    wait_for_answer(page, 200)
    assert received(page, forms, 1) == [{"files": [described("a.bin", b"\r\n\x00"), described("b.bin", b"second")]}]


# Wrong values


@pytest.mark.parametrize(
    "method, path, name", [("GET", "/query", "text"), ("POST", "/form", "name"), ("POST", "/upload", "file")]
)
def test_an_empty_required_field_sends_nothing(page, forms, method, path, name):
    api = open_route(page, method, path)
    api.run.click()
    expect(api.message).to_have_text(f"{name} is required")
    run_route(page, "/nothing")  # the page had the time to send the first one
    assert received(page, forms, 1) == [{}]


def test_a_wrong_json_body_sends_nothing_and_says_why(page, forms):
    api = open_route(page, "POST", "/raw")
    api.body.fill('{"a": }')
    api.run.click()
    expect(api.message).to_contain_text("The body is not valid JSON")
    assert len(api.message.inner_text()) > len("The body is not valid JSON") + 5, "it does not say why"
    expect(api.body).to_have_value('{"a": }')
    run_route(page, "/nothing")
    assert received(page, forms, 1) == [{}]


def test_an_invalid_value_is_sent_and_the_app_refuses_it(page, forms):
    api = run_route(page, "/path/{word}/{number}", 422, word="a", number="abc")
    expect(api.answer_body).to_contain_text("int_parsing")
    api = run_route(page, "/headers", 200, **{"x-token": "a"})
    assert received(page, forms, 1) == [{"x_token": "a", "session": None}]


# What was typed stays


def test_what_was_typed_stays(page, forms):
    api = open_route(page, "GET", "/query")
    api.field("text").fill("typed <b>")
    api.field("needed_size").select_option("small")
    open_route(page, "POST", "/raw").body.fill('{"typed": 1}')
    TopBar(page).tab("Overview").click()
    expect(Overview(page).title).to_be_visible()
    open_api(page)
    expect(ApiPage(page).body).to_have_value('{"typed": 1}')
    api = open_route(page, "GET", "/query")
    expect(api.field("text")).to_have_value("typed <b>")
    expect(api.field("needed_size")).to_have_value("small")
    forms.get("/nothing")  # a request that comes from somewhere else
    TopBar(page).tab("Overview").click()
    wait_for_runs(Overview(page), 1)
    open_api(page)
    api.field("text").press("Enter")
    wait_for_answer(page, 200)
    expect(api.field("text")).to_have_value("typed <b>")
    api.back_to_documentation.click()
    expect(api.field("text")).to_have_value("typed <b>")
    expect(api.field("needed_size")).to_have_value("small")


def test_a_run_from_the_form_is_in_the_page_runs(page):
    run_route(page, "/text", value="from the form")
    TopBar(page).tab("Runs").click()
    expect(RunsPage(page).runs).to_have_count(1)
    expect(RunsPage(page).runs).to_contain_text("/text")
