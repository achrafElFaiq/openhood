"""Story 10: when the file cannot be written, the app works, the dashboard says why, and saving goes on when the problem is gone."""
import os
import shutil

from client import flood, get
from compare import different, list_problems
from framework import Prepared, Skip, check, databases, locked, test
from server import LIMIT, happens, wait_for


def hellos(first, count=20):
    return [f"/hello/{n}" for n in range(first, first + count)]


OLD, DURING, AFTER, LAST = hellos(0), hellos(100), hellos(200), hellos(300)
BEFORE = Prepared(lambda bench: use(bench.server("06_trouble").start(), OLD).stop())


def use(server, paths):
    """Send the first requests of an app, and wait until they are saved."""
    check(send(server, paths))
    server.dashboard.wait_for(len(paths))
    return server


def send(server, paths):
    """The app answers as always (its answer is known), whatever happens to the file."""
    replies = flood(server.port, paths, connections=5)
    expected = {path: b'"hello %d %s"' % (int(path.split("/")[2]), b"." * 200) for path in paths}
    return different("answers of the app", expected, {reply.path: reply.body for reply in replies})


def missing(server, paths):
    return list_problems(paths, [request for request in server.dashboard.requests() if request["path"] in set(paths)])


def is_saved(server, paths, limit=LIMIT):
    """The dashboard may not be able to read a damaged file: that is not 'saved'."""
    return happens(lambda: not missing(server, paths), limit)


def not_said_problems(server, paths):
    """Either the requests are saved, or `failed` says why they are not."""
    happens(lambda: server.dashboard.state()["failed"] or not missing(server, paths))
    failed = server.dashboard.state()["failed"]
    return [] if failed or not missing(server, paths) else [f"expected `failed` to say why, got {failed!r}; {missing(server, paths)}"]


def goes_on_problems(server, repair=lambda: None, old=()):
    """The problem is gone: requests are saved again, at the latest after a restart."""
    repair()
    answers = send(server, AFTER)
    saved = is_saved(server, AFTER, limit=2)
    server.stop()
    server.start()
    answers += send(server, LAST)
    is_saved(server, LAST)
    lasting = list(old) + (AFTER if saved else []) + LAST
    return answers + missing(server, lasting) + different("failed, once the problem is gone", None, server.dashboard.state()["failed"])


def trouble_problems(server, repair=lambda: None, old=()):
    return send(server, DURING) + not_said_problems(server, DURING) + goes_on_problems(server, repair, old)


def server_with_old_requests(bench, **options):
    BEFORE.copy_to(bench.folder)
    return bench.server("06_trouble", **options)


def needs_a_normal_user():
    if os.geteuid() == 0:
        raise Skip("root can write everywhere")


# ---------------------------------------------------------------- the folder

@test()
def story_10_a_folder_that_cannot_be_written(bench):
    needs_a_normal_user()
    data = bench.folder / "data"
    data.mkdir(mode=0o500)
    check(trouble_problems(bench.server("06_trouble").start(), lambda: data.chmod(0o700)))


@test()
def story_10_saved_requests_become_read_only(bench):
    needs_a_normal_user()
    server = server_with_old_requests(bench)
    [file] = databases(server.data)
    file.chmod(0o400), file.parent.chmod(0o500)
    check(trouble_problems(server.start(), lambda: (file.parent.chmod(0o700), file.chmod(0o600)), OLD))


@test()
def story_10_the_folder_is_a_file(bench):
    data = bench.folder / "data"
    data.write_text("I am a file")
    check(trouble_problems(bench.server("06_trouble").start(), data.unlink))


@test()
def story_10_the_file_is_a_folder(bench):
    server = server_with_old_requests(bench)
    [file] = databases(server.data)
    file.unlink(), file.mkdir()
    check(trouble_problems(server.start(), file.rmdir))


@test()
def story_10_a_relative_folder(bench):
    """Not a trouble: OPENHOOD_DATA is relative to where the app was started."""
    relative = os.path.relpath(bench.folder / "data", bench.server("06_trouble").project)
    server = bench.server("06_trouble", env={"OPENHOOD_DATA": relative}).start()
    check(send(server, DURING), not_said_problems(server, DURING), goes_on_problems(server, old=DURING))


@test()
def story_10_a_folder_with_a_strange_name(bench):
    """Not a trouble either: these characters mean something in addresses and in SQL."""
    server = bench.server("06_trouble", data=bench.folder / "it's 100%41 ?mode=ro&x#y; é🙂").start()
    check(send(server, DURING), not_said_problems(server, DURING), goes_on_problems(server, old=DURING))
    check([] if databases(server.data) else [f"expected the requests to be in {server.data}, got no file there"])


# ---------------------------------------------------------------- a damaged file

def damaged_at_start(bench, damage):
    server = server_with_old_requests(bench)
    [file] = databases(server.data)
    damage(file)
    check(trouble_problems(server.start(), repair=lambda: None if is_saved(server, DURING, 0.1) else file.unlink(missing_ok=True)))


def overwrite(file, start, length):
    with open(file, "r+b") as content:
        content.seek(start)
        content.write(b"\xa5" * length)


@test()
def story_10_a_damaged_header(bench):
    damaged_at_start(bench, lambda file: overwrite(file, 0, 100))


@test()
def story_10_a_damaged_middle(bench):
    damaged_at_start(bench, lambda file: overwrite(file, 4096, file.stat().st_size - 8192))


@test()
def story_10_a_damaged_end(bench):
    damaged_at_start(bench, lambda file: overwrite(file, file.stat().st_size * 2 // 3, file.stat().st_size // 3))


@test()
def story_10_a_truncated_file(bench):
    damaged_at_start(bench, lambda file: os.truncate(file, file.stat().st_size // 2))


@test()
def story_10_an_empty_file(bench):
    damaged_at_start(bench, lambda file: os.truncate(file, 0))


@test()
def story_10_a_file_that_is_something_else(bench):
    damaged_at_start(bench, lambda file: file.write_text("this is a text\n" * 1000))


@test()
def story_10_damaged_while_running(bench):
    server = server_with_old_requests(bench).start()
    [file] = databases(server.data)
    overwrite(file, 0, file.stat().st_size)
    check(trouble_problems(server, repair=lambda: None if is_saved(server, DURING, 0.1) else delete(file.parent)))


# ---------------------------------------------------------------- deleted while running

def delete(folder):
    shutil.rmtree(folder, ignore_errors=True)


@test()
def story_10_the_file_is_deleted_while_running(bench):
    server = server_with_old_requests(bench).start()
    [file] = databases(server.data)
    file.unlink()
    check(trouble_problems(server))


@test()
def story_10_the_folder_is_deleted_while_running(bench):
    server = server_with_old_requests(bench).start()
    delete(server.data)
    check(trouble_problems(server))


@test()
def story_10_the_folder_is_deleted_between_two_starts(bench):
    server = server_with_old_requests(bench).start()
    server.stop()
    delete(server.data)
    server.start()
    check(send(server, DURING), [] if is_saved(server, DURING) else missing(server, DURING))


# ---------------------------------------------------------------- locked by another program

@test()
def story_10_locked_for_a_moment(bench):
    """The answers come while the file is locked: a request does not wait for the disk."""
    server = server_with_old_requests(bench).start()
    with locked(server.data):
        answers = send(server, DURING)
    server.dashboard.wait_for(len(OLD + DURING))
    check(answers, missing(server, OLD + DURING), different("lost", 0, server.dashboard.state()["lost"]))


@test()
def story_10_locked_against_reading_too(bench):
    server = server_with_old_requests(bench).start()
    with locked(server.data, "EXCLUSIVE"):
        send(server, DURING)
        check(not_said_problems(server, DURING))
    server.dashboard.wait_for(len(OLD + DURING))
    check(missing(server, OLD + DURING))


@test()
def story_10_locked_until_it_is_said(bench):
    server = server_with_old_requests(bench).start()
    with locked(server.data, "IMMEDIATE"):
        answers = send(server, DURING)
        said = happens(lambda: server.dashboard.state()["failed"])
    listed = server.dashboard.wait_for(len(OLD + DURING))
    state = server.dashboard.state()
    check(answers, [] if said else ["expected `failed` to say that the file is locked, got null for 20 s"],
          different("listed + lost", len(OLD + DURING), len(listed) + state["lost"]), different("lost", 0, state["lost"]), goes_on_problems(server, old=OLD))


@test(slow=True)
def story_10_locked_during_the_start(bench):
    server = server_with_old_requests(bench)
    with locked(server.data):
        server.start()
        answers = send(server, DURING)
        said = not_said_problems(server, DURING)
    check(answers, said, goes_on_problems(server, old=OLD))


# ---------------------------------------------------------------- the disk is full

@test(slow=True)
def story_10_the_disk_is_full_from_the_first_start(bench):
    server = bench.server("06_trouble").start(FILE_LIMIT="8000")
    check(trouble_problems(server))


@test()
def story_10_the_disk_becomes_full(bench):
    """/space gives the space back to the running app: from then on nothing more may be missing without being counted."""
    server = bench.server("06_trouble").start(FILE_LIMIT="400000")
    sent = 0
    while sent < 6000 and not server.dashboard.state()["failed"]:
        check(send(server, hellos(1000 + sent, 200)))
        sent += 200
        wait_for(lambda: server.dashboard.state()["failed"] or server.dashboard.state()["total"] >= sent)
    check([] if server.dashboard.state()["failed"] else ["expected `failed` to say that the disk is full, got null"])
    get(server.port, "/space", "POST")
    listed, state = server.dashboard.wait_for(sent + 1), server.dashboard.state()
    check(different("listed + lost", sent + 1, len(listed) + state["lost"]), different("lost", 0, state["lost"]), goes_on_problems(server))
