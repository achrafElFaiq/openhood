"""The watcher: sees each request go into the app and its answer come out, and changes nothing.

    request  ->  OpenHood  ->  the app's middlewares  ->  AtTheRoutes  ->  the route
"""

from __future__ import annotations

import asyncio
import traceback
from contextvars import ContextVar

from starlette.middleware import Middleware

from .recording.details import addresses
from .recording.details.errors import error_text, note_error_that_left_the_app
from .recording.details.hide_secrets import hide
from .say import say

BODY = 200_000                                                   # bytes of a body kept

_watched: ContextVar["Watched | None"] = ContextVar("openhood_watched", default=None)      # the request being handled


def put_around(app, first_layer) -> None:
    """Put `first_layer` around the whole app, outside every middleware, wherever openhood(app) is written."""
    if app.middleware_stack is not None:
        raise RuntimeError("openhood(app) must be called before the app starts")
    build = app.build_middleware_stack

    def build_with_openhood():
        app.user_middleware.append(Middleware(AtTheRoutes))        # the last one: the closest to the routes
        try:
            return first_layer(build())
        finally:
            app.user_middleware.pop()
    app.build_middleware_stack = build_with_openhood


class AtTheRoutes:
    """Notes the request as the routes receive it: a middleware can have changed it."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if watched := _watched.get():
            watched.at_routes, watched.sent_to_routes = scope, dict(scope)
        await self.app(scope, receive, send)


async def watch(run, app, scope, receive, send, recorder, hand_over) -> None:
    """Pass one request to the app, note what goes in and what comes out, then hand the run over."""
    watched = Watched(run, scope, receive, send)
    quietly(watched.arrives)
    quietly(watched.follow, recorder)
    token = _watched.set(watched)
    try:
        await app(scope, watched.receive, watched.send)
    except asyncio.CancelledError:
        run.stopped, watched.error = True, {"text": "Stopped", "trace": ""}
        raise
    except Exception as error:
        quietly(watched.crashes, error)
        raise
    finally:
        _watched.reset(token)
        quietly(watched.ends)
        run.done = True
        quietly(hand_over, watched)


def quietly(step, *args) -> None:
    """Run one step of OpenHood: if it fails, the app must not notice."""
    try:
        step(*args)
    except Exception as error:
        say(f"a request was not fully recorded: {type(error).__name__}: {error}")


class Watched:
    """One request, from its arrival to its end."""

    def __init__(self, run, scope, receive, send):
        self.run, self.scope, self.app_receive, self.app_send = run, scope, receive, send
        self.arrived = dict(scope)                                 # as it came: the app changes its own
        self.at_routes: dict | None = None                         # what the routes received, and what they added to it
        self.sent_to_routes: dict | None = None                    # the same, before they added anything
        self.recorder = self.error = None
        self.answered = scope["type"] != "http"                    # the whole answer was sent
        self.visitor_left = False
        self.live = run.source == "dashboard"                      # shown while it runs: its secrets are hidden at once

    # -------------------------------------------------------------- what passes through
    async def receive(self):
        message = await self.app_receive()
        quietly(self.comes_in, message)
        return message

    async def send(self, message):
        quietly(self.goes_out, message)
        try:
            await self.app_send(message)
        except OSError:                                            # the server says that nobody reads the answer
            self.visitor_left = True
            raise

    # -------------------------------------------------------------- the steps, in order
    def arrives(self) -> None:
        server = self.scope.get("server")
        if server and server[1] and not self.live:
            addresses.ports_of_the_app.add(server[1])
        headers = [(name.decode("latin-1").lower(), value.decode("latin-1")) for name, value in self.scope.get("headers", [])]
        cookies = [cookie for name, value in headers if name == "cookie" for cookie in value.split(";")]
        self.run.request.update(
            query=self.scope.get("query_string", b"").decode("latin-1"),
            type=next((value for name, value in headers if name == "content-type"), ""),
            names={name for name, _ in headers} | {cookie.split("=")[0].strip().lower().replace("_", "-") for cookie in cookies},
            headers=headers)
        self.hide_secrets()

    def follow(self, recorder) -> None:
        """From here, note the functions that run (block 3a)."""
        if not recorder:
            return
        try:
            recorder.begin(self.run)
            self.recorder = recorder
        except Exception as error:                                 # no free slot: the request itself is still kept
            self.run.add("status", status=None)
            say(f"functions not followed: {error}")

    def comes_in(self, message) -> None:
        if message["type"] == "http.request":
            keep(self.run.request, message.get("body", b""))
            self.hide_secrets()
        elif message["type"] == "http.disconnect":
            self.visitor_left = not self.answered

    def goes_out(self, message) -> None:
        answer, kind = self.run.answer, message["type"]
        if kind == "http.response.start":
            headers = [(bytes(name).decode("latin-1"), bytes(value).decode("latin-1")) for name, value in message.get("headers", [])]
            answer.update(status=message["status"], headers=headers,
                          type=next((value for name, value in headers if name.lower() == "content-type"), ""))
        elif kind == "http.response.body":
            keep(answer, message.get("body", b""))
            self.answered = self.answered or not message.get("more_body")
        elif kind == "websocket.accept":
            answer["status"] = 101
        elif kind == "websocket.close" and answer["status"] is None:      # refused: what the server answers
            answer["status"] = 403
        elif kind == "websocket.http.response.start":
            answer["status"] = message["status"]

    def crashes(self, error) -> None:
        trace = "".join(traceback.format_exception(error))[-20000:] if self.live else ""
        self.error = {"text": hide(error_text(error)), "trace": hide(trace)}
        if self.run.answer["status"] is None:                      # what the server answers
            self.run.answer["status"] = 500
        if self.recorder:
            note_error_that_left_the_app(self.run, error)

    def ends(self) -> None:
        run = self.run
        run.took = run.ms()
        run.stopped = run.stopped or self.visitor_left and not self.answered
        values = (self.at_routes or self.scope).get("path_params") or {}
        run.request["params"] = {str(name): str(value) for name, value in values.items()}
        self.hide_secrets()                                        # the values in the path are known now
        if self.live:
            run.add("response", ms=run.took, status=run.answer["status"], headers=run.answer["headers"], size=run.answer["size"],
                    error=self.error, **readable(run.answer))
        if self.recorder:
            self.recorder.end(run)

    def hide_secrets(self) -> None:
        if self.live:
            self.run.secrets.add_exchange(self.run.request, self.run.answer)


def keep(side: dict, chunk) -> None:
    """Add a piece of a body, up to BODY."""
    side["size"] += len(chunk)
    if len(side["body"]) < BODY:
        side["body"] += bytes(chunk[:BODY - len(side["body"])])


def readable(sent: dict) -> dict:
    """A body as text, or its size when it is not text."""
    kind = next((value for name, value in sent["headers"] if name.lower() == "content-type"), "")
    if sent["body"] and not any(x in kind for x in ("json", "text", "xml", "javascript", "form", "yaml")):
        return {"body": f"<{sent['size']:,} bytes, {kind or 'no content type'}>"}
    kept = len(sent["body"])
    return {"body": sent["body"].decode("utf-8", "replace"), **({"kept": kept} if kept < sent["size"] else {})}
