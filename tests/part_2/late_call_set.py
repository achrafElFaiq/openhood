"""openhood(app) after the start of the app must raise an error that says so, and leave the app as it was."""
import json
from pathlib import Path

import client
import server as servers

FOLDER = Path(__file__).resolve().parent / "late_call"


def names():
    return ["late_call_lifespan", "late_call_request"]


def run(name, kind="uvicorn"):
    moment = name.removeprefix("late_call_")
    make = lambda port: servers.server_command(kind, "app:app", port)  # noqa: E731
    server = servers.Server(make, FOLDER, env={"MOMENT": moment}, dashboards=0)
    if moment == "lifespan":
        return 0, in_the_lifespan(server), None
    with server:
        error = json.loads(client.send(server.port, "GET", "/late").body)["error"]
        again = client.send(server.port, "GET", "/late").status
        return 2, says_what_to_do(error or "") + ([] if again == 200 else [f"the app answers {again} afterwards"]), None


def in_the_lifespan(server):
    try:
        with server:
            return ["expected an error at the start | the app started without a word"]
    except RuntimeError as refused:
        return says_what_to_do(str(refused))


def says_what_to_do(message):
    """The error must name openhood(app), and say to call it before the start."""
    words = [word for word in ("openhood", "before", "start") if word not in message.lower()]
    return [f"the error does not say {', '.join(words)} | it says: {message}"] if words else []
