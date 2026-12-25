"""The list of the routes and of the schemas, on the API page: what it shows, the filter, opening and closing."""
import pytest
from playwright.sync_api import expect

from apps import running_app
from locators import ApiPage, Overview
from looks import box, colour
from steps_api import open_api, open_route, run_route, wait_until_still
from waiting import wait_for_runs


@pytest.fixture(scope="module")
def documented(tmp_path_factory):
    with running_app("12_documented", tmp_path_factory.mktemp("data")) as app:
        yield app


@pytest.fixture
def page(documented, open_page):
    page = open_page(documented.dashboard)
    open_api(page)
    expect(ApiPage(page).route_lines).to_have_count(48)
    return page


def lines(api):
    return [line.split("\n") for line in api.route_lines.all_inner_texts()]


def test_each_route_shows_its_method_path_summary_function_and_file(page):
    api = ApiPage(page)
    shown = [[part for part in line if part] for line in lines(api)]
    assert shown[:7] == [
        ["GET", "/animals", "Every animal we have.", "list_animals() · app.py"],  # the first line of its description
        ["POST", "/animals", "add_animal() · app.py"],  # a summary that only repeats the name of the function is left out
        ["GET", "/animals/old", "Do not use", "old_animals() · app.py"],
        ["GET", "/secret", "secret_door() · app.py"],
        ["GET", "/admin/stats", "Figures of the day", "stats() · app.py"],
        ["GET", "/from-a-library", shown[5][2], "get_swagger_ui_oauth2_redirect_html() · fastapi.openapi.docs"],
        ["GET", "/wide", "wide() · app.py"],
    ]


def test_routes_are_grouped_by_tag_in_the_order_of_the_app(page):
    headings = [heading.split("\n") for heading in ApiPage(page).headings.all_inner_texts()]
    assert [[part for part in heading if part] for heading in headings[:4]] == [
        ["zoo", "Animals and their cages.", "4"],
        ["admin", "For <b>staff</b> only.", "3"],
        ["many models", "40"],
        ["No tag", "1"],
    ]
    assert headings[4][0] == "Schemas"
    assert lines(ApiPage(page))[-1][1] == "/unsorted"


def test_no_heading_when_no_route_has_a_tag(start_app, open_page):
    page = open_page(start_app("06_same_path").dashboard)
    api = open_api(page)
    expect(api.route_lines).to_have_count(5)
    assert not any("No tag" in text for text in api.headings.all_inner_texts())


def test_a_deprecated_route_and_a_hidden_one_say_so(page):
    open_route(page, "GET", "/animals/old")
    expect(ApiPage(page).open_card).to_contain_text("deprecated")
    open_route(page, "GET", "/secret")
    expect(ApiPage(page).open_card).to_contain_text("hidden in Swagger")
    expect(ApiPage(page).open_card).not_to_contain_text("deprecated")


@pytest.mark.parametrize(
    "text, paths",
    [
        ("/ANIMALS/o", ["/animals/old"]),
        ("post", ["/animals"]),
        ("zoo", ["/animals", "/animals", "/animals/old", "/secret"]),
        ("fastapi.openapi", ["/from-a-library"]),
        ("figures OF", ["/admin/stats"]),
    ],
    ids=["path", "method", "tag", "file", "summary"],
)
def test_the_filter_finds_a_route_whatever_the_case(page, text, paths):
    api = ApiPage(page)
    api.filter.fill(text)
    expect(api.route_lines).to_have_count(len(paths))
    assert [line[1] for line in lines(api)] == paths
    api.filter.fill("")
    expect(api.route_lines).to_have_count(48)


def test_the_filter_finds_schemas_and_says_when_nothing_matches(page):
    api = ApiPage(page)
    api.filter.fill("model07")
    expect(api.schema("Model07")).to_be_visible()
    expect(api.schema("Model08")).to_have_count(0)
    expect(api.list).to_contain_text("Nothing matches.")  # no route does
    api.filter.fill("<b>nowhere</b>")
    expect(api.list).to_have_text("Nothing matches.")
    api.filter.fill("")
    expect(api.route_lines).to_have_count(48)


def test_a_click_opens_a_route_and_closes_the_other_one(page):
    api = open_route(page, "GET", "/animals")
    expect(api.open_route).to_have_count(1)
    api = open_route(page, "POST", "/animals")
    expect(api.open_route).to_have_count(1)
    expect(api.open_route).to_contain_text("POST")
    api.route("POST", "/animals").click()
    expect(api.open_route).to_have_count(0)


def test_the_documentation_of_a_route(page):
    api = open_route(page, "GET", "/animals")
    expect(api.documentation).to_contain_text("Second paragraph with details.")
    api = open_route(page, "POST", "/animals")
    for text in ["201", "Successful Response", "409", "This animal is already here", "422"]:
        expect(api.documentation).to_contain_text(text)


def test_example_value_or_schema(page):
    api = open_route(page, "GET", "/animals")
    example = api.documentation.get_by_text('"children"')
    schema = api.documentation.get_by_text("array<Animal-Output>").first
    expect(example).to_be_visible()
    expect(schema).to_be_hidden()
    api.documentation.get_by_role("button", name="Schema").click()
    expect(schema).to_be_visible()
    expect(example).to_be_hidden()
    api.documentation.get_by_role("button", name="Example Value").click()
    expect(example).to_be_visible()
    expect(schema).to_be_hidden()


def test_a_schema_opens_its_fields_and_the_models_inside_also_itself(page):
    api = ApiPage(page)
    animal = api.schema("Animal-Output")
    animal.locator("summary").first.click()
    expect(api.fields_of(animal)).to_have_count(4)
    cage = api.field_of(animal, "cage")
    cage.locator("summary").first.click()
    expect(cage).to_contain_text("In metres.")
    for _ in range(3):  # an animal has children, which are animals
        animal = api.field_of(animal, "children")
        animal.locator("summary").first.click()
        expect(api.fields_of(animal)).to_have_count(4)


def test_show_more_and_show_less_under_a_long_list(page):
    api = open_route(page, "GET", "/wide")
    api.documentation.get_by_role("button", name="Schema").click()
    last = api.documentation.get_by_text("field_120", exact=False).last
    more = api.documentation.get_by_role("button", name="Show")
    expect(more).to_be_visible()
    shown = api.documentation.locator(".fr:visible").count()
    expect(more).to_have_text(f"Show {120 - shown} more")
    more.click()
    expect(last).to_be_visible()
    expect(more).to_have_text("Show less")
    expect(api.documentation.locator(".fr:visible")).to_have_count(120)
    more.click()
    expect(more).to_have_text(f"Show {120 - shown} more")
    expect(api.documentation.locator(".fr:visible")).to_have_count(shown)


def test_the_list_stays_where_it_was_when_a_request_comes(start_app, open_page):
    app = start_app("04_many_routes")
    page = open_page(app.dashboard)
    api = open_api(page)
    open_route(page, "GET", "/route/200")
    line = api.route("GET", "/route/201")
    line.scroll_into_view_if_needed()
    wait_until_still(page)
    before = box(line)
    app.get("/route/200", 3)
    other = page.context.new_page()  # another page shows them: this one had the time to hear of them
    other.goto(app.dashboard)
    wait_for_runs(Overview(other), 3)
    wait_until_still(page)
    assert box(line) == before
    expect(api.open_route).to_contain_text("/route/200")


def test_300_routes_are_all_listed(start_app, open_page):
    page = open_page(start_app("04_many_routes").dashboard)
    api = open_api(page)
    expect(api.route_lines).to_have_count(300)
    api = open_route(page, "GET", "/route/300")
    expect(api.open_route).to_be_in_viewport()


def test_an_app_without_any_route(start_app, open_page):
    page = open_page(start_app("03_no_route").dashboard)
    expect(open_api(page).list).to_contain_text("Nothing matches.")


def test_the_routes_still_work_without_the_openapi_document(start_app, open_page):
    page = open_page(start_app("15_broken_document").dashboard)
    api = open_api(page)
    expect(page.get_by_text("the document is <b>broken</b>")).to_be_visible()
    run_route(page, "/hello/{name}", name="Zoé", times="2")
    expect(api.answer_body).to_have_text('"hello Zoé hello Zoé "')


def test_strange_names_are_shown_as_written(start_app, open_page):
    page = open_page(start_app("05_strange_texts").dashboard)
    api = open_api(page)
    for path in ["/<b>bold</b>", "/🍎/مرحبا بالعالم", "/\"quotes\"&'more'", "/long/".ljust(300, "p"), "/été"]:
        open_route(page, "GET", path)
        expect(api.open_route).to_have_count(1)
    api.filter.fill("<B>bold")
    expect(api.route_lines).to_have_count(1)
    assert page.evaluate("window.attacked") is None


def test_colours_of_the_methods(start_app, open_page):
    page = open_page(start_app("06_same_path").dashboard)
    api = open_api(page)
    for method, path, name in [
        ("GET", "/baskets", "green"),
        ("POST", "/baskets", "blue"),
        ("PUT", "/basket", "amber"),
        ("PATCH", "/basket", "amber"),
        ("DELETE", "/basket", "red"),
    ]:
        # In white on its colour, or in its colour on white.
        tag = api.route(method, path).get_by_text(method, exact=True)
        assert name in {colour(tag, "color"), colour(tag, "backgroundColor")}, method
