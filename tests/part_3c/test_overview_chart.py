"""The chart of the run times: its dots, its period, and what stays when new runs come."""
import pytest
from playwright.sync_api import expect

from apps import running_app
from expected import check_duration, clock_times
from locators import ALL_RUNS, MINUS, PLUS, Overview, TopBar
from looks import box, centers, colour, from_left_to_right
from waiting import wait_for_runs, wait_until

# The first run is short: the others are then in the upper part of the chart, away from its buttons.
RUNS = ["/wait"] + ["/wait?seconds=1"] * 4 + ["/fail?seconds=1"] + ["/wait?seconds=1"] * 4


@pytest.fixture(scope="module")
def pace(tmp_path_factory):
    """A short run, then 9 of one second, one after the other. The sixth failed."""
    with running_app("02_pace", tmp_path_factory.mktemp("data")) as app:
        app.answers = [app.get(path) for path in RUNS]
        yield app


@pytest.fixture
def overview(pace, open_page):
    overview = Overview(open_page(pace.dashboard))
    wait_for_runs(overview, 10)
    expect(overview.dots()).to_have_count(10)
    return overview


def period(overview):
    """The first and the last time under the chart, in seconds."""
    times = overview.times().all_text_contents()
    first, last = (sum(int(part) * unit for part, unit in zip(time.split(":"), [3600, 60, 1])) for time in (times[0], times[-1]))
    return first, last


def length(period):
    return period[1] - period[0]


def wait_for_period(overview, is_right, what):
    return wait_until(overview.page, lambda: period(overview), is_right, what)


def zoom_in(overview, times=1):
    for _ in range(times):
        before = period(overview)
        overview.chart_button(PLUS).click()
        wait_for_period(overview, lambda now: length(now) < length(before), f"a period shorter than {before}")


def all_dots_in_plot(overview):
    plot = box(overview.plot())
    return all(
        plot["x"] <= x <= plot["x"] + plot["width"] and plot["y"] - 1 <= y <= plot["y"] + plot["height"] + 1
        for x, y in centers(overview.dots())
    )


def drag(page, start, move):
    page.mouse.move(*start)
    page.mouse.down()
    page.mouse.move(start[0] + move / 2, start[1], steps=5)
    page.mouse.move(start[0] + move, start[1], steps=5)
    page.mouse.up()


def drag_until(overview, start, move, is_right, what):
    """Drags again and again, as a user does: the page can miss a drag that starts right after another."""

    def drag_and_read():
        drag(overview.page, start, move)
        return period(overview)

    wait_until(overview.page, drag_and_read, is_right, what)


def test_one_dot_for_each_run_with_its_time_its_duration_and_its_status(overview, pace):
    dots = from_left_to_right(overview.dots())
    assert [colour(dot, "fill") for dot in dots] == ["blue"] * 5 + ["red"] + ["blue"] * 4
    for number in [1, 5, 9]:
        dots[number].hover()
        expect(overview.dot_text()).to_be_visible()
        answer = pace.answers[number]
        expect(overview.dot_text()).to_contain_text(str(answer.status))
        time, duration, _ = [part.strip() for part in overview.dot_text().inner_text().split("·")]
        assert time in clock_times(answer)
        check_duration(duration, 1, answer.age)


def test_a_longer_run_is_higher(start_app, open_page):
    app = start_app("02_pace")
    first = app.get("/wait")
    app.get("/wait?seconds=0.2")
    app.get("/fail")
    overview = Overview(open_page(app.dashboard))
    wait_for_runs(overview, 3)
    app.get(f"/wait?seconds={2 * first.age}")  # longer than the three others on any machine: they are all over
    wait_for_runs(overview, 4)
    expect(overview.dots()).to_have_count(4)
    heights = [-y for _, y in sorted(centers(overview.dots()))]
    assert heights[3] == max(heights) and heights.count(heights[3]) == 1
    assert all_dots_in_plot(overview)


def test_plus_minus_and_all(overview):
    whole = period(overview)
    zoom_in(overview)
    near = period(overview)
    assert whole[0] < near[0] and near[1] < whole[1], "it is not around the middle"
    zoom_in(overview)
    nearer = period(overview)
    overview.chart_button(MINUS).click()
    wait_for_period(overview, lambda now: length(now) > length(nearer), f"a period longer than {nearer}")
    for _ in range(6):
        overview.chart_button(MINUS).click()
    wait_for_period(overview, lambda now: now == whole, f"all the runs, {whole}, and no more")
    zoom_in(overview, 2)
    overview.chart_button(ALL_RUNS).click()
    wait_for_period(overview, lambda now: now == whole, f"all the runs, {whole}")
    expect(overview.dots()).to_have_count(10)
    assert all_dots_in_plot(overview)


def test_the_wheel_zooms_around_the_pointer(overview):
    whole = period(overview)
    pointer = sorted(centers(overview.dots()))[2]
    overview.page.mouse.move(*pointer)
    overview.page.mouse.wheel(0, -100)
    near = wait_for_period(overview, lambda now: length(now) < length(whole), f"a period shorter than {whole}")
    assert min(abs(x - pointer[0]) for x, _ in centers(overview.dots())) < 3, "the dot left the pointer"
    for _ in range(20):
        overview.page.mouse.wheel(0, 100)
    wait_for_period(overview, lambda now: now == whole, f"all the runs, {whole}, and no more")
    assert length(near) < length(whole)


def test_drag_shows_an_earlier_or_a_later_period_never_past_the_runs(overview):
    page = overview.page
    whole = period(overview)
    zoom_in(overview, 2)
    near = period(overview)
    [(x, y)] = centers(overview.plot())
    start = (x, y - 60)
    drag(page, start, 200)
    earlier = wait_for_period(overview, lambda now: now[0] < near[0], f"a period before {near}")
    assert earlier[1] < near[1]
    drag_until(overview, start, 5_000, lambda now: now[0] <= whole[0], f"a period that starts with the first run, {whole[0]}")
    assert period(overview)[0] == whole[0], "the period starts before the first run"
    drag_until(overview, start, -5_000, lambda now: now[1] >= whole[1], f"a period that ends with the last run, {whole[1]}")
    assert period(overview)[1] == whole[1], "the period ends after the last run"
    assert abs(length(period(overview)) - length(near)) <= 1, "the length of the period changed"


def test_a_drag_does_not_open_the_dot_it_ends_on(start_app, open_page):
    app = start_app("02_pace")
    for path in RUNS[:8]:
        app.get(path)
    page = open_page(app.dashboard)
    overview = Overview(page)
    wait_for_runs(overview, 8)
    pointer = sorted(centers(overview.dots()))[2]
    page.mouse.move(*pointer)
    page.mouse.wheel(0, -100)
    wait_until(page, overview.dots().count, lambda count: count < 8, "zoomed")
    before = min(centers(overview.dots()), key=lambda dot: abs(dot[0] - pointer[0]))
    drag(page, before, 40)  # the dot follows the pointer, so the drag ends on it
    app.get("/wait")
    wait_for_runs(overview, 9)  # the page had the time to open the run
    expect(TopBar(page).open_tabs).to_have_text(["Overview"])


def test_a_run_that_comes_in_does_not_end_a_drag(start_app, open_page):
    app = start_app("02_pace")
    app.get("/wait?seconds=3", 4)  # 9 seconds from the first to the last: an earlier period can be read under the chart
    page = open_page(app.dashboard)
    overview = Overview(page)
    wait_for_runs(overview, 4)
    zoom_in(overview, 2)
    before, plot, answers = period(overview), box(overview.plot()), []
    middle = (plot["x"] + plot["width"] / 2, plot["y"] + plot["height"] / 2)
    page.mouse.move(*middle)
    page.mouse.down()
    page.mouse.move(middle[0] + 10, middle[1])
    app.get("/wait")
    page.on("response", lambda response: "overview" in response.url and answers.append(response.url))
    wait_until(page, lambda: len(answers), lambda count: count >= 2, "the page was told of the new run")
    page.mouse.move(middle[0] + plot["width"], middle[1], steps=5)
    wait_for_period(overview, lambda now: now[0] < before[0], f"a period before {before}: the drag goes on")
    page.mouse.up()
    wait_for_runs(overview, 5)


def test_the_period_stays_when_runs_come_and_follows_when_all_is_shown(start_app, open_page):
    app = start_app("02_pace")
    for path in RUNS[:8]:
        app.get(path)
    overview = Overview(open_page(app.dashboard))
    wait_for_runs(overview, 8)
    whole = period(overview)
    zoom_in(overview)
    near = period(overview)
    app.get("/wait?seconds=2")
    app.get("/wait")
    wait_for_runs(overview, 10)
    expect(overview.count("Run times")).to_have_text("10")
    assert period(overview) == near
    overview.chart_button(ALL_RUNS).click()
    longer = wait_for_period(overview, lambda now: now[1] > whole[1], f"a period that ends after {whole}")
    assert longer[0] <= whole[0]  # the first run is still there; the margin before it grows with the period
    app.get("/wait?seconds=2")
    app.get("/wait")
    wait_for_runs(overview, 12)
    wait_for_period(overview, lambda now: now[1] > longer[1], f"a period that ends after {longer}")
    expect(overview.dots()).to_have_count(12)


def test_the_chart_is_drawn_again_when_the_window_changes(overview):
    page = overview.page
    wide = box(overview.plot())["width"]
    page.set_viewport_size({"width": 2560, "height": 1440})
    wider = wait_until(page, lambda: box(overview.plot())["width"], lambda now: now > wide + 100, "a wider chart")
    wait_until(page, lambda: all_dots_in_plot(overview), bool, "every dot in the chart")
    page.set_viewport_size({"width": 1100, "height": 800})
    wait_until(page, lambda: box(overview.plot())["width"], lambda now: now < wider - 100, "a narrower chart")
    wait_until(page, lambda: all_dots_in_plot(overview), bool, "every dot in the chart")
    expect(overview.dots()).to_have_count(10)


def test_no_dot_is_hidden_by_the_buttons_of_the_chart(start_app, open_page):
    app = start_app("02_pace")
    app.get("/wait?seconds=4")
    # The last and the shortest are at the bottom right, where the buttons are. The scale starts at 1 s:
    # from 1.05 to 1.5 s, they are spread over the height of the buttons, on a slow machine too.
    app.get_together([f"/wait?seconds={1 + number / 20}" for number in range(1, 11)], at_once=10)
    overview = Overview(open_page(app.dashboard))
    wait_for_runs(overview, 11)
    # Another dot can be over a dot, never a button.
    seen = overview.dots().evaluate_all("""dots => dots.map(dot => {
        const {x, y, width, height} = dot.getBoundingClientRect();
        return document.elementFromPoint(x + width / 2, y + height / 2).tagName;
    })""")
    assert seen == ["circle"] * 11, "a dot is under a button: it can not be read nor clicked"
