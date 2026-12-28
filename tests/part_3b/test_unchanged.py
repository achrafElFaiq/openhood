"""The app is not changed: same answers with and without OpenHood, also when saving has trouble."""
import signal

from client import get
from compare import answer_problems, different
from framework import check, databases, locked, test
from shapes import SHAPES

STRANGE = ["/value/surrogate", "/value/unprintable", "/error/surrogate", "/error/huge_message", "/error/speechless", "/status/999", "/refuse/600", "/status/204",
           "/answer/not_a_type", "/answer/text_that_is_not", "/answer/json_surrogate", "/calls/3000", "/down/100000", "/names/3", "/text/%00%FF?q=%ED%A0%80",
           "/normal/x", "/nowhere"]


def answers_of_shapes(server):
    return {name: get(server.port, shape.url, shape.method, shape.body or None, dict(shape.headers)) for name, shape in SHAPES.items()}


def answers_to_strange(server):
    return {path: get(server.port, path) for path in STRANGE}


def without(bench, project):
    return bench.server(project, env={"WITHOUT_OPENHOOD": "1"}).start()


@test(servers=2)
def the_app_answers_the_same(bench):
    check(answer_problems(answers_of_shapes(without(bench, "01_shapes")), answers_of_shapes(bench.server("01_shapes").start())))


@test(servers=2)
def the_app_answers_the_same_to_strange_requests(bench):
    check(answer_problems(answers_to_strange(without(bench, "07_strange")), answers_to_strange(bench.server("07_strange").start())))


@test(servers=2)
def story_10_the_app_answers_the_same_while_the_file_is_locked(bench):
    server = bench.server("01_shapes").start()
    get(server.port, "/shop")
    server.dashboard.wait_for(1)
    with locked(server.data):
        during = answers_of_shapes(server)
    check(answer_problems(answers_of_shapes(without(bench, "01_shapes")), during))


@test(servers=2)
def story_10_the_app_answers_the_same_when_nothing_can_be_saved(bench):
    expected = answers_of_shapes(without(bench, "01_shapes"))
    (bench.folder / "a_file").write_text("not a folder")
    check(answer_problems(expected, answers_of_shapes(bench.server("01_shapes", data=bench.folder / "a_file").start())))
    server = bench.server("01_shapes").start()
    get(server.port, "/shop")
    server.dashboard.wait_for(1)
    [file] = databases(server.data)
    file.write_bytes(b"\xa5" * file.stat().st_size)
    check(answer_problems(expected, answers_of_shapes(server)))


@test(servers=2)
def the_app_stops_with_the_same_exit_code(bench):
    problems = []
    for number in (signal.SIGTERM, signal.SIGINT):
        codes = []
        for env in ({"WITHOUT_OPENHOOD": "1"}, {}):
            server = bench.server("01_shapes", env=env).start()
            get(server.port, "/shop")
            server.stop(number)
            codes.append(server.process.returncode)
        problems += different(f"exit code after {number.name}", *codes)
    check(problems)
