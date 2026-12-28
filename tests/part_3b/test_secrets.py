"""Story 11: a secret is in none of the files, at any moment. The files are searched as bytes."""
import itertools
import json
import threading
from urllib.parse import quote

from client import get, talk
from compare import secret_problems
from framework import check, test
from server import CouldNotRun, wait_for

JSON = {"Content-Type": "application/json"}
FORM = {"Content-Type": "application/x-www-form-urlencoded"}
MARKER = "visible-marker"  # not a secret: finding it shows that the search can see what is saved


def post(port, path, body, headers=JSON):
    return get(port, path, "POST", body if isinstance(body, bytes) else json.dumps(body).encode(), headers)


WAYS = {
    "query": lambda port, n, s: get(port, f"/query/{n}?password={quote(s)}&api_key={quote(s)}"),
    "repeated_query": lambda port, n, s: get(port, f"/query/{n}?password={quote(s)}&password={quote(s)}&api_key={quote(s)}&api_key=b{quote(s)}"),
    "refused_query": lambda port, n, s: get(port, f"/query/x{n}?password={quote(s)}"),
    "json": lambda port, n, s: post(port, f"/json/{n}", {"name": MARKER, "password": s}),
    "refused_json": lambda port, n, s: post(port, f"/json/{n}", {"password": s}),
    "nested_json": lambda port, n, s: post(port, f"/deep/{n}", {"a": [{"b": {"password": s, "api_key": [s, {"c": s}]}}]}),
    "json_in_a_text": lambda port, n, s: post(port, f"/deep/{n}", {"message": json.dumps({"password": s})}),
    "json_without_a_type": lambda port, n, s: post(port, f"/any/{n}", {"password": s}, {}),
    "json_sent_as_text": lambda port, n, s: post(port, f"/any/{n}", {"password": s}, {"Content-Type": "text/plain"}),
    "json_cut_in_the_middle": lambda port, n, s: post(port, f"/any/{n}", json.dumps({"password": s}).encode()[:-2]),
    "json_after_a_long_text": lambda port, n, s: post(port, f"/any/{n}", {"text": "x" * 5000, "password": s}),
    "form": lambda port, n, s: post(port, f"/form/{n}", f"password={quote(s)}".encode(), FORM),
    "headers": lambda port, n, s: get(port, f"/headers/{n}", headers={"Authorization": f"Bearer {token(s)}", "X-Api-Key": token(s), "Cookie": f"session={token(s)}"}),
    "set_cookie_and_answer": lambda port, n, s: post(port, f"/login/{n}", {"password": token(s)}),
    "object": lambda port, n, s: post(port, f"/settings/{n}", {"api_key": s}),
    "error_message": lambda port, n, s: post(port, f"/error/{n}", {"password": token(s)}),
    "bearer_in_an_error": lambda port, n, s: post(port, f"/bearer_error/{n}", {"api_key": token(s)}),
    "websocket": lambda port, n, s: talk(port, f"/chat/{n}", [json.dumps({"password": s})]),
    "sent_from_the_dashboard": None,
}


def token(secret):
    return "".join(letter for letter in secret if letter.isalnum() and letter.isascii())


def secret_of(way, n):
    """Its own secret for each way, so that a leak says where it comes from. The odd ones have quotes and accents."""
    return f"s3cret{way.replace('_', '')}{n}" + ('"é\\🙂' if n == 1 else "end")


def files_of(data):
    contents = {}
    for path in data.rglob("*"):
        try:
            if path.is_file():
                contents[str(path.relative_to(data))] = path.read_bytes()
        except OSError:
            pass  # deleted since the list was made
    return contents


def send(server, way, n):
    secret = secret_of(way, n)
    if way == "sent_from_the_dashboard":
        server.dashboard.send("/json/{n}", f"/json/{n}", "POST", f"api_key={quote(secret)}", [*JSON.items(), ("Cookie", f"session={token(secret)}")],
                              json.dumps({"name": MARKER, "password": secret}).encode())
    else:
        WAYS[way](server.port, n, secret)
    return [secret, token(secret)]


def leaks(data, secrets_by_way):
    contents = files_of(data)
    return [f"{way}: {problem}" for way, secrets in secrets_by_way.items() for problem in secret_problems(secrets, contents)[:1]]


def make_sure_the_search_works(data):
    if not any(MARKER.encode() in content for content in files_of(data).values()):
        raise CouldNotRun("a text that is saved cannot be found in the files: searching them proves nothing")


@test()
def story_11_every_way_to_send_a_secret(bench):
    server, sent = bench.server("08_secrets").start(), {}
    for way, n in itertools.product(WAYS, (0, 1)):
        sent.setdefault(way, []).extend(send(server, way, n))
    server.dashboard.wait_for(2 * len(WAYS))
    make_sure_the_search_works(server.data)
    running = leaks(server.data, sent)
    server.stop()
    check([f"while running: {leak}" for leak in running], [f"after the stop: {leak}" for leak in leaks(server.data, sent)])


SAFE = ("query", "json", "nested_json", "form", "headers")  # the plainest ways: what is tested here is the moment


def rush_of_secrets(server):
    """Threads that send all the expected secrets."""
    def send_all():
        for n, way in itertools.product(range(80), SAFE):
            send(server, way, n)

    threads = [threading.Thread(target=send_all, daemon=True) for _ in range(3)]
    for thread in threads:
        thread.start()
    return threads


def expected_secrets():
    return {way: [secret_of(way, "")[:-3]] for way in SAFE}  # the beginning that all of them share


@test()
def story_11_at_any_moment_of_a_rush(bench):
    server = bench.server("08_secrets").start()
    threads = rush_of_secrets(server)
    found, secrets = [], expected_secrets()
    while any(thread.is_alive() for thread in threads) and not found:
        found = leaks(server.data, secrets)
    for thread in threads:
        thread.join()
    server.dashboard.wait_for(3 * 80 * len(SAFE))
    make_sure_the_search_works(server.data)
    check(found, leaks(server.data, secrets))


@test()
def story_11_after_a_kill(bench):
    server = bench.server("08_secrets").start()
    for round_ in range(3):
        threads = rush_of_secrets(server)
        seen = server.dashboard.state()["total"]
        wait_for(lambda: server.dashboard.state()["total"] > seen + 20 + 50 * round_)
        server.kill()
        for thread in threads:
            thread.join()
        make_sure_the_search_works(server.data)
        check(leaks(server.data, expected_secrets()))
        server.start()
