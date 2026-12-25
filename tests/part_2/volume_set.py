"""Thousands of requests at once, several workers, the 10,000 last ones, stop and restart."""
import asyncio
import signal
from collections import Counter
from pathlib import Path

import client
import server as servers
from compare import WAIT_FOR_LIST, Entry, differences, entries

FOLDER = Path(__file__).resolve().parent / "volume"
KEPT, MORE_KEPT = 10_000, 100
CONNECTING = 50  # connections not accepted yet: a system refuses them above a limit (128 on macOS). Open ones are not limited


def names():
    return list(TESTS)


def run(name, kind="uvicorn"):
    test, options = TESTS[name]
    allow_many_connections()
    return *test(kind, **options), None


def allow_many_connections():
    """One process may open few files by default: ask for more (the servers inherit it)."""
    try:
        import resource
    except ImportError:
        return
    hard = resource.getrlimit(resource.RLIMIT_NOFILE)[1]
    wanted = 8192 if hard == resource.RLIM_INFINITY else min(8192, hard)
    resource.setrlimit(resource.RLIMIT_NOFILE, (wanted, hard))


def start(kind, workers=1, **env):
    make = lambda port: servers.server_command(kind, "app:app", port, workers)  # noqa: E731
    return servers.Server(make, FOLDER, env=env, dashboards=workers)


# --- a small client that keeps many connections open


def request_text(method, path, body=""):
    return f"{method} {path} HTTP/1.1\r\nHost: a\r\nContent-Length: {len(body)}\r\n\r\n{body}".encode()


async def exchange(reader, writer, method, path, body=""):
    """Send one request and read its answer: (status, body)."""
    writer.write(request_text(method, path, body))
    head = (await reader.readuntil(b"\r\n\r\n")).decode("latin-1").lower()
    size = int(head.split("content-length: ")[1].split("\r\n")[0])
    return int(head.split()[1]), (await reader.readexactly(size)).decode()


async def visitor(port, numbers, results, doors, method, path):
    """One connection that sends several numbers, one after the other."""
    async with doors:
        reader, writer = await asyncio.open_connection(client.HOST, port)
        servers.close_at_once(writer.get_extra_info("socket"))
        await exchange(reader, writer, "GET", "/not-a-route")  # its answer proves that the app has accepted the connection
    for n in numbers:
        body = f"body of {n}" if method == "POST" else ""
        results[n] = await exchange(reader, writer, method, path.format(n=n), body)
    writer.close()


def send_all(port, count, connections, method="POST", path="/numbers/{n}", first=1):
    """Send the numbers first, first+1... over many connections. Returns {number: (status, body)}."""

    async def everybody():
        results, doors = {}, asyncio.Semaphore(CONNECTING)
        shares = [range(first + i, first + count, connections) for i in range(connections)]
        async with asyncio.timeout(4 * servers.LIMIT):
            await asyncio.gather(*(visitor(port, share, results, doors, method, path) for share in shares))
        return results

    return asyncio.run(everybody())


# --- what must be true


def expected_answer(n):
    return (404, f'{{"detail":{n}}}') if n % 3 == 0 else (200, f'{{"n":{n},"body":"body of {n}"}}')


def expected_line(n):
    return Entry("POST", f"/numbers/{n}", "/numbers/{n}", expected_answer(n)[0])


def wrong_answers(results, count):
    problems = [f"MIXED ANSWER: number {n} received {answer}" for n, answer in results.items() if answer != expected_answer(n)]
    return problems + ([] if len(results) == count else [f"{count} sent, {len(results)} answered"])


def check_sum(server, lines, page=0):
    """listed + lost = sent, each worker counting its own lost; and what is listed is right, once."""

    def lost_by_all():
        return sum(server.read_page(page=p)["lost"] for p in range(len(server.pages)))

    servers.wait_until(lambda: len(server.read_list(page)) + lost_by_all() >= len(lines))
    listed, lost = entries(server.read_list(page)), lost_by_all()
    print(f"     dashboard {page}: {len(lines)} sent = {len(listed)} listed + {lost} lost", flush=True)
    problems = differences(sorted(set(listed) & set(lines)), listed)  # twice, invented, wrong
    if len(listed) + lost != len(lines):
        problems.append(f"WRONG SUM: expected listed + lost = {len(lines)} | {len(listed)} listed + {lost} lost = {len(listed) + lost}")
    return problems


# --- the tests


def all_together(kind, count):
    """`count` requests are inside the app at the same moment."""
    with start(kind, TOGETHER=str(count)) as server:
        results = send_all(server.port, count, count, "GET", "/together/{n}")
        problems = [f"MIXED ANSWER: {n} received {a}" for n, a in results.items() if a != (200, str(n))]
        lines = [Entry("GET", f"/together/{n}", "/together/{n}", 200) for n in range(1, count + 1)]
        return count, problems + check_sum(server, lines)


def flood(kind, workers, count, connections):
    """Requests as fast as possible on many connections."""
    with start(kind, workers) as server:
        problems = wrong_answers(send_all(server.port, count, connections), count)
        lines = [expected_line(n) for n in range(1, count + 1)]
        for page in range(workers):  # any dashboard shows everything
            problems += [f"[dashboard {page}] {p}" for p in check_sum(server, lines, page)]
        return count, problems


def quiet(kind, workers, count):
    """Few requests on several workers: nothing may be lost."""
    with start(kind, workers) as server:
        problems = wrong_answers(send_all(server.port, count, 30), count)
        lines = [expected_line(n) for n in range(1, count + 1)]
        for page in range(workers):
            servers.wait_until(lambda: len(server.read_list(page)) >= count, WAIT_FOR_LIST)
            problems += [f"[dashboard {page}] {p}" for p in differences(lines, entries(server.read_list(page)))]
        return count, problems


def ten_thousand(kind, more):
    """More than 10,000 requests, slowly enough to lose none: the last 10,000 are kept."""
    with start(kind) as server:
        sent = []
        while len(sent) < KEPT + more:
            first = len(sent) + 1
            send_all(server.port, 200, 1, first=first)
            sent += [expected_line(n) for n in range(first, first + 200)]
            last = sent[-1].path
            servers.wait_until(lambda: server.read_page()["runs"][:1] and server.read_page()["runs"][0]["path"] == last, WAIT_FOR_LIST)
        lost = server.read_page()["lost"]
        listed = entries(server.read_list())
        problems = differences(sent[-len(listed):], listed)
        if not KEPT <= len(listed) <= KEPT + MORE_KEPT:
            problems.append(f"WRONG NUMBER KEPT: expected the last {KEPT}, or up to {MORE_KEPT} more | listed the last {len(listed)}")
        return len(sent), problems + ([f"LOST {lost}"] if lost else [])


def restart(kind, workers, how, count):
    """Stop right after the last answer, start again twice: everything is there once, and the list goes on."""
    at_the_end = count + 1
    env = {"CALL_AT_THE_END": str(at_the_end)} if workers == 1 else {}
    killed_workers = workers > 1 and kind in servers.KILLS_ITS_WORKERS
    with start(kind, workers, **env) as server:
        problems = wrong_answers(send_all(server.port, count, 10), count)
        if killed_workers:
            servers.wait_until(lambda: len(server.read_list()) >= count, WAIT_FOR_LIST)
        if not server.stop(how):
            problems.append("the server did not stop by itself")
        lines = [expected_line(n) for n in range(1, count + 1 + len(env))]
        server.env = {}
        server.start()
        problems += [f"[after a restart] {p}" for p in differences(lines, entries(server.read_list()))]
        send_all(server.port, 50, 5, first=1001)
        if killed_workers:
            servers.wait_until(lambda: len(server.read_list()) >= count + 50, WAIT_FOR_LIST)
        server.stop(how)
        server.start()
        lines += [expected_line(n) for n in range(1001, 1051)]
        problems += [f"[after two restarts] {p}" for p in differences(lines, entries(server.read_list()))]
        ids = [run["id"] for run in server.read_list()]
        if any(times > 1 for times in Counter(ids).values()) or ids != sorted(ids):
            problems.append("the ids do not grow")
        return count + 50 + len(env), problems


def killed(kind, count):
    """What is already listed is still there after the server is killed."""
    with start(kind) as server:
        send_all(server.port, count, 10)
        lines = [expected_line(n) for n in range(1, count + 1)]
        servers.wait_until(lambda: len(server.read_list()) >= count, WAIT_FOR_LIST)
        before = differences(lines, entries(server.read_list()))
        server.stop(signal.SIGKILL)
        server.start()
        return count, before + [f"[after a kill] {p}" for p in differences(lines, entries(server.read_list()))]


TESTS = {
    "2000_at_the_same_moment": (all_together, {"count": 2000}),
    "flood_1_worker": (flood, {"workers": 1, "count": 6000, "connections": 200}),
    "flood_3_workers": (flood, {"workers": 3, "count": 9000, "connections": 300}),
    "quiet_3_workers": (quiet, {"workers": 3, "count": 300}),
    "last_10000": (ten_thousand, {"more": 400}),
    "restart": (restart, {"workers": 1, "how": signal.SIGTERM, "count": 300}),
    "restart_with_ctrl_c": (restart, {"workers": 1, "how": signal.SIGINT, "count": 300}),
    "restart_3_workers": (restart, {"workers": 3, "how": signal.SIGTERM, "count": 300}),
    "killed": (killed, {"count": 300}),
}
