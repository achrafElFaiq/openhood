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
import sys
import threading
import uuid
from collections import Counter
from pathlib import Path
from urllib.parse import quote
from weakref import WeakSet

from .project import ProjectFiles
from .read_app import read_app, read_openapi
from .frameworks.served import Routes
from .recording.recorder import Recorder
from .recording.run import Run
from .say import say
from .storage.source import code_of
from .storage.store import Store
from .watcher import put_around, readable, watch

KEPT = 20                                                        # runs kept in memory
OPEN_AFTER = 0.3                                                 # seconds between the start of the app and the dashboard


_apps_watched = WeakSet()                                        # the apps given to openhood()
_apps: Counter = Counter()                                       # (file, module) -> how many apps it gave


def openhood(app, *, port: int = 8770, host: str = "127.0.0.1", root: str | Path | None = None) -> None:
    """Serve the dashboard of `app` while it runs, and save each call of its routes on this machine.
    Does nothing under pytest."""
    if _testing():
        return
    if app in _apps_watched:
        return say("openhood(app) was already called on this app: this call is ignored")
    if root is not None and not _is_folder(root):
        raise ValueError(f"openhood(app, root=...): not a folder: {root!r}")
    caller = inspect.stack()[1]
    file = Path(caller.filename).resolve()
    folder = _root(file) if root is None else Path(root).resolve()
    name = _name_of_runs(file, caller.frame.f_globals.get("__name__"))
    live = Live(app, folder, Store(folder, name), host, port)
    put_around(app, lambda inside: _Start(inside, live))
    _apps_watched.add(app)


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
        self.is_started = self.stopped = False
        self.closing: threading.Thread | None = None             # frees the port of the dashboard
        self.routes: Routes | None = None
        self.files = ProjectFiles(root)
        self.state: dict = {}
        self.runs: dict[str, tuple[Run, object]] = {}
        self.reading = threading.Lock()                          # the page asks several things at once

    # -------------------------------------------------------------- start and stop
    def start(self, state: dict | None) -> None:
        """Called at each request too: some servers do not say that they start. An app can start again after it stopped."""
        self.loop = asyncio.get_running_loop()                   # a test client has a new one for each request
        if self.is_started:
            return
        self.is_started, self.stopped, self.state = True, False, state or {}
        try:
            self._follow()
        except Exception as e:
            say(f"runs are not followed: {type(e).__name__}: {e}")

    def open(self) -> None:
        """Open the dashboard. The app takes its own port first: it could be the same."""
        if self.httpd or self.stopped:
            return
        if self.closing:
            self.closing.join(2)
        from .dashboard.server import listen
        try:
            self.httpd = listen(self, self.host, self.port)
        except Exception as e:                                      # port taken by the system, not a number, too high...
            self.httpd = True
            return say(f"dashboard not started: {e}")
        host = f"[{self.host}]" if ":" in self.host else self.host
        say(f"http://{host}:{self.httpd.server_address[1]}", "stdout")

    def stop(self) -> None:
        self.is_started, self.stopped = False, True
        if self.httpd not in (None, True):
            self.closing = threading.Thread(target=lambda h=self.httpd: (h.shutdown(), h.server_close()), daemon=True)
            self.closing.start()
        self.httpd = None
        self.store.stop()

    def _follow(self) -> None:
        self.recorder = self.recorder or Recorder(self.files)
        self.routes = Routes(self.app)
        self.store.about = self.routes.about()
        self.store.start(self.files)

    async def watch(self, run: Run, app, scope, receive, send) -> None:
        await watch(run, app, scope, receive, send, self.recorder, self.hand_over)

    def about(self) -> dict:
        with self.reading:
            return {"project": self.root.name, **read_app(self.app, self.files)}

    def openapi(self) -> dict:
        with self.reading:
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
        if run.secrets.values:
            events = run.secrets.mask_data(json.loads(json.dumps(events, ensure_ascii=False, default=str)))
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
            run.add("response", ms=run.ms(), status=None, headers=[], size=0, error={"text": str(e), "trace": ""}, **readable(run.answer))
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

    def hand_over(self, watched) -> None:
        """Give the run to be saved, when the request was for a route a user can call: not /docs."""
        if self.routes is None:
            return
        run, route = watched.run, self.routes.of(watched)
        if route is None:
            return
        run.served = watched.arrived.get("method", "WEBSOCKET"), route.path
        run.about = self.store.about[run.served] = route.about
        self.store.put(run)
