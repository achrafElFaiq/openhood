"""openhood(app): the dashboard of a running FastAPI app, on its own port, in the same process.

The dashboard opens just after the app has started (ASGI lifespan).
A run goes through the app itself, middleware included, on the app's own event loop.
"""

from __future__ import annotations

import asyncio
import base64
import inspect
import json
import os
import re
import sys
import threading
import traceback
import uuid
from collections import Counter
from pathlib import Path
from urllib.parse import quote

from .recording import network
from .project import ProjectFiles
from .read_app import is_fastapi_page, read_app, read_openapi
from .recording.recorder import Recorder, error_text
from .recording.run import Run
from .recording.values import hide
from .say import say
from .storage.source import code_of
from .storage.store import Store

KEPT = 20                                                        # runs kept in memory
OPEN_AFTER = 0.3                                                 # seconds between the start of the app and the dashboard
BODY = 200_000                                                   # bytes of a body kept


_apps: Counter = Counter()                                       # (file, module) -> how many apps it gave


def openhood(app, *, port: int = 8770, host: str = "127.0.0.1", root: str | Path | None = None) -> None:
    """Serve the dashboard of `app` while it runs, and save each call of its routes on this machine.
    Does nothing under pytest."""
    if _testing():
        return
    if any(m.cls is _Start for m in app.user_middleware):
        return say("openhood(app) was already called on this app: this call is ignored")
    if root is not None and not _is_folder(root):
        raise ValueError(f"openhood(app, root=...): not a folder: {root!r}")
    caller = inspect.stack()[1]
    file = Path(caller.filename).resolve()
    folder = _root(file) if root is None else Path(root).resolve()
    name = _name_of_runs(file, caller.frame.f_globals.get("__name__"))
    app.add_middleware(_Start, live=Live(app, folder, Store(folder, name), host, port))


def _is_folder(root) -> bool:
    try:
        return root != "" and isinstance(root, (str, os.PathLike)) and Path(root).is_dir()
    except (OSError, ValueError):                                  # a name too long, or with a null character
        return False


def _name_of_runs(file: Path, module: str | None) -> str:
    """One file of runs per app: the first app of a file has its name, the next ones a number after it.
    `python main.py` can load main.py twice, as `__main__` and as `main`: it is the same app."""
    _apps[file, module] += 1
    return str(file) if _apps[file, module] == 1 else f"{file}#{_apps[file, module]}"


def _testing() -> bool:
    """Run by pytest: it says so in the environment while it runs, and before it did,
         its runner is among the callers of this code.
    Having pytest imported proves nothing: a library can import it, and that alone loads all of its modules."""
    if any(k in os.environ for k in ("PYTEST_VERSION", "PYTEST_CURRENT_TEST", "PYTEST_XDIST_WORKER")):
        return True
    frame = sys._getframe()
    while frame:
        if frame.f_globals.get("__name__", "").startswith("_pytest."):
            return True
        frame = frame.f_back
    return False


def _root(file: Path) -> Path:
    """The project's folder: the closest one above the file that looks like a project, else where the app was started.
    A backend can have its own requirements.txt and run code that is next to it: the folder is then the one that holds both."""
    file, has = file.resolve(), lambda d, *names: any((d / x).exists() for x in names)
    for d in file.parents:
        if has(d, "pyproject.toml", ".git", "setup.py", "requirements.txt"):
            return _wider(d)
    return Path.cwd().resolve() if Path.cwd().resolve() in file.parents else file.parent


def _wider(near: Path) -> Path:
    """`near`, or the folder above it that also holds the project code already imported. Never above the repository, nor the user's own folder."""
    top = None
    for d in near.parents if not (near / ".git").exists() else ():
        if d == Path.home() or d in Path.home().parents:
            break
        if (d / ".git").exists() or any((d / x).exists() for x in ("pyproject.toml", "setup.py")):
            top = d
            break
    if top is None:
        return near
    for name, m in list(sys.modules.items()):
        path = getattr(m, "__file__", None)
        if not isinstance(path, str) or not path.endswith(".py") or name.split(".")[0] == "openhood":
            continue
        path = Path(path).resolve()
        if (path.is_relative_to(top) and not path.is_relative_to(near)
            and not any(p.startswith(".") or p in ("site-packages", "dist-packages") for p in path.relative_to(top).parts)):
            return top
    return near


class _Start:
    """Outermost ASGI layer: starts the dashboard when the app has started, stops it when the app stops."""

    def __init__(self, app, live: "Live"):
        self.app, self.live = app, live

    async def __call__(self, scope, receive, send):
        if scope["type"] != "lifespan":
            self.live.start(scope.get("state"))                    # servers run without lifespan events
            self.live.open()
            # a run of the dashboard is already followed
            if scope["type"] not in ("http", "websocket") or "openhood.run" in scope:
                return await self.app(scope, receive, send)
            return await self.live.watch(Run(), self.app, scope, receive, send)

        async def watched(message):
            if message["type"] == "lifespan.startup.complete":
                self.live.start(scope.get("state"))
            elif message["type"].startswith("lifespan.shutdown"):
                await asyncio.to_thread(self.live.stop)
            await send(message)
            if message["type"] == "lifespan.startup.complete":
                asyncio.get_running_loop().call_later(OPEN_AFTER, self.live.open)
        await self.app(scope, receive, watched)


class Live:
    def __init__(self, app, root: Path, store: Store, host: str, port: int):
        self.app, self.root, self.store, self.host, self.port = app, root, store, host, port
        self.httpd = self.loop = self.recorder = None
        self.stopped = False
        self.served: dict | None = None                          # endpoint -> its routes
        self.files = ProjectFiles(root)
        self.state: dict = {}
        self.runs: dict[str, tuple[Run, object]] = {}

    # -------------------------------------------------------------- start and stop
    def start(self, state: dict | None) -> None:
        if self.loop:
            return
        self.loop, self.state = asyncio.get_running_loop(), state or {}
        try:
            self._follow()
        except Exception as e:
            say(f"runs are not followed: {type(e).__name__}: {e}")

    def open(self) -> None:
        """Open the dashboard. The app takes its own port first: it could be the same."""
        if self.httpd or self.stopped:
            return
        from .dashboard.server import listen
        try:
            self.httpd = listen(self, self.host, self.port)
        except Exception as e:                                      # port taken by the system, not a number, too high...
            self.httpd = True
            return say(f"dashboard not started: {e}")
        host = f"[{self.host}]" if ":" in self.host else self.host
        say(f"http://{host}:{self.httpd.server_address[1]}", "stdout")

    def stop(self) -> None:
        self.stopped = True
        if self.httpd not in (None, True):
            threading.Thread(target=lambda h=self.httpd: (h.shutdown(), h.server_close()), daemon=True).start()
        self.store.stop()

    def _follow(self) -> None:
        self.recorder = Recorder(self.files)
        self._routes()
        self.store.start(self.files)

    def _routes(self) -> None:
        from .frameworks.served import own
        self.served = own(self.app)
        self.store.about = {(m, p): about for routes in self.served.values() for m, p, about in routes}

    def about(self) -> dict:
        return {"project": self.root.name, **read_app(self.app, self.files)}

    def openapi(self) -> dict:
        openapi, problem = read_openapi(self.app)
        return {"error": problem} if problem else openapi

    # -------------------------------------------------------------- runs
    def run(self, req: dict) -> str:
        """Send one request through the app and record it. Returns the run's id at once."""
        rid, run = uuid.uuid4().hex, Run(req.get("route", ""), "dashboard")
        while len(self.runs) >= KEPT:
            self.runs.pop(next(iter(self.runs)))
        self.runs[rid] = run, asyncio.run_coroutine_threadsafe(self._call(run, req), self.loop)
        return rid

    def events(self, rid: str, since: int) -> dict | None:
        if rid not in self.runs:
            return None
        run = self.runs[rid][0]
        done = run.done                                           # read first: nothing is added after it
        events = run.events[since:]
        if run.hidden:
            events = json.loads(run.mask(json.dumps(events, ensure_ascii=False, default=str)))
        return {"events": events, "done": done, "dropped": run.dropped}

    def code(self, file: str, name: str, line: int) -> dict | None:
        """The code of a function that ran. Only the project's files are read."""
        path = self.root / file
        return code_of(path, name, line) if self.files[str(path)] == file else None

    def cancel(self, rid: str) -> None:
        if rid in self.runs:
            self.runs[rid][1].cancel()

    def _scope(self, req: dict, body: bytes) -> dict:
        """The request as a server would give it to the app."""
        path, query = req["path"], req.get("query", "")
        try:
            headers = [(k.lower().encode("latin-1"), v.encode("latin-1")) for k, v in req.get("headers", [])]
        except UnicodeEncodeError as e:
            raise ValueError(f"A header cannot hold the character {e.object[e.start]}") from None
        have = {k for k, _ in headers}
        headers += [x for x in ((b"host", b"localhost"), (b"accept", b"*/*"), (b"user-agent", b"openhood"),
                                *([(b"content-length", str(len(body)).encode())] if body else [])) if x[0] not in have]
        return {"type": "http", "asgi": {"version": "3.0", "spec_version": "2.3"}, "http_version": "1.1",
                 "method": req["method"], "scheme": "http", "path": path,
                 "raw_path": quote(path, safe="/:@!$&'()*+,;=~-._").encode(), "query_string": query.encode(), "root_path": "",
                 "headers": headers,
                 "client": ("127.0.0.1", 0), "server": ("localhost", 80), "state": dict(self.state), "openhood.run": False}

    async def _call(self, run: Run, req: dict) -> None:
        try:
            body = base64.b64decode(req.get("body") or "")
            scope = self._scope(req, body)
        except Exception as e:                                      # nothing was sent: the page is told why
            run.add("response", ms=run.ms(), status=None, headers=[], size=0, error={"text": str(e), "trace": ""}, **_text(run.answer))
            run.done = True
            return
        over, given = asyncio.Event(), False

        async def receive():
            nonlocal given
            if not given:
                given = True
                return {"type": "http.request", "body": body, "more_body": False}
            await over.wait()
            return {"type": "http.disconnect"}

        async def send(m):
            if m["type"] == "http.response.start":
                run.add("status", status=m["status"])
            elif m["type"] == "http.response.body" and not m.get("more_body"):
                over.set()

        try:
            await self.watch(run, self.app, scope, receive, send)
        except BaseException:                                       # told in the run; the server would log it and answer 500
            pass

    async def watch(self, run: Run, app, scope, receive, send) -> None:
        """Pass one call to the app unchanged, and keep what goes in, what comes out and what runs between."""
        if (server := scope.get("server")) and server[1] and run.source == "http":
            network.SERVING.add(server[1])
        ask, answer, error = run.request, run.answer, None
        # as it came: the app changes its own
        asked = {k: scope[k] for k in ("type", "method", "path", "root_path", "headers") if k in scope}
        ask.update(path=scope.get("path", ""), query=scope.get("query_string", b"").decode("latin-1"),
                   type=next((v.decode("latin-1") for k, v in scope.get("headers", []) if k == b"content-type"), ""),
                   names={k.decode("latin-1").lower()
                          for k, _ in scope.get("headers", [])} | {c.split("=")[0].strip().lower().replace("_", "-")
                                                                   for k, v in scope.get("headers", []) if k == b"cookie"
                                                                   for c in v.decode("latin-1").split(";")})

        ask["headers"] = [(k.decode("latin-1").lower(), v.decode("latin-1")) for k, v in scope.get("headers", [])]
        if run.source == "dashboard":                               # shown while it runs; the others are hidden when they are saved
            run.hide_sent()

        visitor = {"left": False, "ended": scope["type"] != "http"}

        def keep(side, chunk) -> None:
            side["size"] += len(chunk)
            if len(side["body"]) < BODY:
                side["body"] += bytes(chunk[:BODY - len(side["body"])])

        async def reading():
            m = await receive()
            if m["type"] == "http.disconnect":
                visitor["left"] = not visitor["ended"]
            if m["type"] == "http.request":
                keep(ask, m.get("body", b""))
                if run.source == "dashboard":
                    run.hide_sent()
            return m

        async def sending(m):
            if m["type"] == "http.response.start":
                headers = [(bytes(k).decode("latin-1"), bytes(v).decode("latin-1")) for k, v in m.get("headers", [])]
                answer.update(status=m["status"], headers=headers,
                              type=next((v for k, v in headers if k.lower() == "content-type"), ""))
            elif m["type"] == "http.response.body":
                keep(answer, m.get("body", b""))
                visitor["ended"] = visitor["ended"] or not m.get("more_body")
            elif m["type"] == "websocket.accept":
                answer["status"] = 101
            elif m["type"] == "websocket.close" and answer["status"] is None:      # refused: what the server answers
                answer["status"] = 403
            elif m["type"] == "websocket.http.response.start":
                answer["status"] = m["status"]
            try:
                await send(m)
            except OSError:                                        # the server says that nobody reads the answer
                visitor["left"] = True
                raise

        follow = self.recorder
        if follow:
            try:
                follow.begin(run)
            except Exception as e:                                  # no free slot: the call itself is still kept
                follow = None
                run.add("status", status=None)
                say(f"functions not followed: {e}")
        try:
            await app(scope, reading, sending)
        except asyncio.CancelledError:
            run.stopped, error = True, {"text": "Stopped", "trace": ""}
            raise
        except Exception as e:
            error = {"text": hide(error_text(e)), "trace": hide("".join(traceback.format_exception(e))[-20000:])
                     if run.source == "dashboard" else ""}
            if answer["status"] is None:                            # what the server answers
                answer["status"] = 500
            if follow:
                follow.escaped(run, e)
            raise
        finally:
            run.took = run.ms()
            run.stopped = run.stopped or visitor["left"] and not visitor["ended"]
            ask["params"] = {str(k): str(v) for k, v in (scope.get("path_params") or {}).items()}
            if run.source == "dashboard":
                run.hide_sent()                                     # the values in the path are known now
                run.add("response", ms=run.took, status=answer["status"], headers=answer["headers"], size=answer["size"],
                        error=error, **_text(answer))
            if follow:
                follow.end(run)
            run.done = True
            try:
                self._save(run, {**asked, "endpoint": scope.get("endpoint")})
            except Exception as e:
                say(f"a call was not saved: {type(e).__name__}: {e}")

    def _save(self, run: Run, scope) -> None:
        """Only the calls of the routes a user can call: not /docs."""
        if self.served is None:
            return
        method, path, end = scope.get("method", "WEBSOCKET"), scope.get("path", ""), scope["endpoint"]
        # answered before it reached its route, or by a middleware that gave the app a copy of the request
        if id(end) not in self.served:
            from .frameworks.served import routed
            end, params = routed(self.app, scope)
            run.request["params"] = run.request["params"] or params
            if end is not None and id(end) not in self.served and not is_fastapi_page(end):
                self._routes()                                      # a route added while the app runs
                self.served.setdefault(id(end), [])                 # looked for once
        found = [(p, about, m) for m, p, about in self.served.get(id(end), []) if m in (method, "ANY")]
        if len(found) > 1:                                          # one function behind several routes
            found = [x for x in found if re.search(re.sub(r"\\{[^{}]*\\}", lambda m: ".+" if ":path" in m[0] else "[^/]+", re.escape(x[0])) + "/?$", path)] or found
        if found:
            path, run.about, method = found[0]
            run.served = method, path
            self.store.put(run)


def _text(sent: dict) -> dict:
    kind = next((v for k, v in sent["headers"] if k.lower() == "content-type"), "")
    if sent["body"] and not any(x in kind for x in ("json", "text", "xml", "javascript", "form", "yaml")):
        return {"body": f"<{sent['size']:,} bytes, {kind or 'no content type'}>"}
    return {"body": sent["body"].decode("utf-8", "replace")}
