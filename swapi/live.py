"""swapi(app): the dashboard of a running FastAPI app, on its own port, in the same process.

The dashboard starts with the app (ASGI lifespan). The code is analysed in a separate process, so the app is not slowed down.
A run goes through the app itself, middleware included, on the app's own event loop.
"""

from __future__ import annotations

import asyncio
import base64
import inspect
import json
import os
import subprocess
import sys
import tempfile
import threading
import traceback
import uuid
from pathlib import Path
from urllib.parse import quote

from .recorder import Recorder, Run, error_text

KEPT = 20                                                        # runs kept in memory
BODY = 200_000                                                   # bytes of a response body shown


def swapi(app, *, port: int = 8770, host: str = "127.0.0.1", root: str | Path | None = None, enabled: bool = True) -> None:
    """Serve the dashboard of `app` while it runs. `SWAPI=0` in the environment, or enabled=False, turns it off; so does pytest."""
    if not enabled or os.environ.get("SWAPI", "1").lower() in ("0", "false", "off", "no") or _testing():
        return
    live = Live(app, _root(Path(inspect.stack()[1].filename)) if root is None else Path(root).resolve(), host, port)
    app.add_middleware(_Start, live=live)


def _testing() -> bool:
    """Started by pytest. Having pytest imported proves nothing: libraries such as scikit-learn import it too."""
    return "pytest" in Path(sys.argv[0]).parts or Path(sys.argv[0]).name in ("pytest", "py.test") or any(k in os.environ for k in ("PYTEST_VERSION", "PYTEST_CURRENT_TEST", "PYTEST_XDIST_WORKER"))


def _root(file: Path) -> Path:
    """The project's folder: the closest one above the file that looks like a project, else where the app was started."""
    file = file.resolve()
    for d in file.parents:
        if any((d / x).exists() for x in ("pyproject.toml", ".git", "setup.py", "requirements.txt")):
            return d
    return Path.cwd().resolve() if Path.cwd().resolve() in file.parents else file.parent


class _Start:
    """Outermost ASGI layer: starts the dashboard when the app has started, stops it when the app stops."""

    def __init__(self, app, live: "Live"):
        self.app, self.live = app, live

    async def __call__(self, scope, receive, send):
        if scope["type"] != "lifespan":
            self.live.start(scope.get("state"))                    # servers run without lifespan events
            return await self.app(scope, receive, send)

        async def watched(message):
            if message["type"] == "lifespan.startup.complete":
                self.live.start(scope.get("state"))
            elif message["type"].startswith("lifespan.shutdown"):
                self.live.stop()
            await send(message)
        await self.app(scope, receive, watched)


class Live:
    def __init__(self, app, root: Path, host: str, port: int):
        self.app, self.root, self.host, self.port = app, root, host, port
        self.site = self.httpd = self.loop = self.recorder = None
        self.state: dict = {}
        self.runs: dict[str, tuple[Run, object]] = {}

    # -------------------------------------------------------------- start and stop
    def start(self, state: dict | None) -> None:
        if self.httpd:
            return
        from .server import Site, listen
        self.loop, self.state = asyncio.get_running_loop(), state or {}
        self.site = Site(live=self)
        try:
            self.httpd = listen(self.site, self.host, self.port)
        except OSError as e:
            self.httpd = True
            return print(f"[swapi] dashboard not started: {e}", file=sys.stderr, flush=True)
        print(f"[swapi] http://{self.host}:{self.httpd.server_address[1]}", flush=True)
        threading.Thread(target=self._analyse, daemon=True, name="swapi-analysis").start()

    def stop(self) -> None:
        if self.httpd not in (None, True):
            threading.Thread(target=lambda h=self.httpd: (h.shutdown(), h.server_close()), daemon=True).start()

    def _analyse(self) -> None:
        from .frameworks.live import actual
        from .memory import settle
        out = Path(tempfile.mkdtemp(prefix="swapi-")) / "map.json"
        try:
            p = subprocess.run([sys.executable, "-m", "swapi", str(self.root), "--python", sys.executable, "--dump", str(out)], capture_output=True, text=True, cwd=out.parent,
                               env={**os.environ, "PYTHONPATH": os.pathsep.join([str(Path(__file__).parents[1]), os.environ.get("PYTHONPATH", "")]).strip(os.pathsep)})
            if p.returncode:
                raise RuntimeError((p.stderr or p.stdout).strip()[-2000:])
            data = json.loads(out.read_text())
            data["api"] = actual(self.app, self.root, data["api"], data["model"])
            try:
                settle(data["graph"], self.root, self.app, self.state)
            except Exception as e:                                  # the map from the code alone still stands
                print(f"[swapi] objects of the app not read: {type(e).__name__}: {e}", file=sys.stderr, flush=True)
            self.recorder = Recorder({str(self.root / f["file"]): f["file"] for f in data["model"]["files"]})
            self.site.load(**data)
        except Exception as e:
            self.site.failed = f"{type(e).__name__}: {e}"
            print(f"[swapi] analysis failed: {self.site.failed}", file=sys.stderr, flush=True)
        finally:
            out.unlink(missing_ok=True)
            out.parent.rmdir()

    def openapi(self) -> dict:
        try:
            return self.app.openapi()
        except Exception as e:
            return {"error": error_text(e)}

    # -------------------------------------------------------------- runs
    def run(self, req: dict) -> str:
        """Send one request through the app and record it. Returns the run's id at once."""
        rid, run = uuid.uuid4().hex, Run(req.get("route", ""))
        while len(self.runs) >= KEPT:
            self.runs.pop(next(iter(self.runs)))
        self.runs[rid] = run, asyncio.run_coroutine_threadsafe(self._call(run, req), self.loop)
        return rid

    def events(self, rid: str, since: int) -> dict | None:
        if rid not in self.runs:
            return None
        run = self.runs[rid][0]
        done = run.done                                           # read first: nothing is added after it
        return {"events": run.events[since:], "done": done, "dropped": run.dropped}

    def cancel(self, rid: str) -> None:
        if rid in self.runs:
            self.runs[rid][1].cancel()

    async def _call(self, run: Run, req: dict) -> None:
        body, over = base64.b64decode(req.get("body") or ""), asyncio.Event()
        path, query = req["path"], req.get("query", "")
        headers = [(k.lower().encode("latin-1"), v.encode("latin-1")) for k, v in req.get("headers", [])]
        have = {k for k, _ in headers}
        headers += [x for x in ((b"host", b"localhost"), (b"accept", b"*/*"), (b"user-agent", b"swapi"), *([(b"content-length", str(len(body)).encode())] if body else [])) if x[0] not in have]
        scope = {"type": "http", "asgi": {"version": "3.0", "spec_version": "2.3"}, "http_version": "1.1", "method": req["method"], "scheme": "http", "path": path,
                 "raw_path": quote(path, safe="/:@!$&'()*+,;=~-._").encode(), "query_string": query.encode(), "root_path": "", "headers": headers,
                 "client": ("127.0.0.1", 0), "server": ("localhost", 80), "state": dict(self.state)}
        given, sent = False, {"status": None, "headers": [], "body": b"", "size": 0}

        async def receive():
            nonlocal given
            if not given:
                given = True
                return {"type": "http.request", "body": body, "more_body": False}
            await over.wait()
            return {"type": "http.disconnect"}

        async def send(m):
            if m["type"] == "http.response.start":
                sent.update(status=m["status"], headers=[(k.decode("latin-1"), v.decode("latin-1")) for k, v in m.get("headers", [])])
                run.add("status", status=m["status"])
            elif m["type"] == "http.response.body":
                chunk = bytes(m.get("body", b""))
                sent["size"] += len(chunk)
                sent["body"] += chunk[:max(0, BODY - len(sent["body"]))]
                if not m.get("more_body"):
                    over.set()

        error = None
        try:
            self.recorder.begin(run)
            try:
                await self.app(scope, receive, send)
            except asyncio.CancelledError:
                error = {"text": "Stopped", "trace": ""}
            except BaseException as e:                              # the server would log it and answer 500
                error = {"text": error_text(e), "trace": "".join(traceback.format_exception(e))[-20000:]}
            run.add("response", ms=run.ms(), status=sent["status"], headers=sent["headers"], size=sent["size"], error=error, **_text(sent))
            self.recorder.end(run)
        except Exception as e:                                      # the recorder could not start
            run.add("response", ms=run.ms(), status=None, headers=[], size=0, body="", error={"text": error_text(e), "trace": ""})
            run.done = True


def _text(sent: dict) -> dict:
    kind = next((v for k, v in sent["headers"] if k.lower() == "content-type"), "")
    if sent["body"] and not any(x in kind for x in ("json", "text", "xml", "javascript", "form", "yaml")):
        return {"body": f"<{sent['size']:,} bytes, {kind or 'no content type'}>"}
    return {"body": sent["body"].decode("utf-8", "replace")}
