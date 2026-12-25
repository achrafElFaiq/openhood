"""Keeps every run in a file of the user's own folder, and what all of them taught (schema.sql).

    a request ends -> put -> `queue`, in memory -> the writing thread -> the file

One thread writes, so a request never waits for the disk. While the file cannot be written (disk full, held by another program), the
runs stay in memory and it tries again. Whatever fails here, the app goes on without it.
"""

from __future__ import annotations

import atexit
import contextlib
import hashlib
import os
import queue
import sqlite3
import sys
import threading
import time
from pathlib import Path

from ..say import say
from .database import open_database, which_file, writing
from .fair_copy import fair_copy
from .news import KnownCode, News
from .reading import Reading
from .save import Save
from .source import Source

IN_MEMORY, HEAVY_MEMORY = 10_000, 200_000_000                    # runs waiting there at most, and their characters
GROUP = 100                                                      # runs written together, at most
LARGE_GROUP = 10_000_000                                         # characters
STOP = 8                                                         # seconds to write what is in memory when the app stops: Docker gives 10
PAUSE = 0.1                                                      # seconds between two groups: larger ones disturb the app less
TRY_AGAIN = 1                                                    # seconds, when the file cannot be written


def folder(root: Path, name: str) -> Path:
    """Out of the project, so it is never committed, copied into an image or synced with it."""
    if own := os.environ.get("OPENHOOD_DATA"):
        base = Path(own).expanduser().absolute()
    elif sys.platform == "darwin":
        base = Path.home() / "Library/Application Support/openhood"
    elif os.name == "nt":
        base = Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "openhood"
    else:
        base = Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state") / "openhood"
    return base / f"{root.name}-{hashlib.sha256(f'{root}:{name}'.encode()).hexdigest()[:10]}"


class Store(Reading):
    def __init__(self, root: Path, name: str):
        self.root, self.dir = root, folder(root, name)
        self.file, self.lost = self.dir / "runs.db", 0
        self.about: dict = {}                                    # (method, path) -> what the code says about this route
        self.source = Source(root)
        self.queue: queue.Queue = queue.Queue()
        self.runs_put = self.runs_done = 0                       # each is changed by one side only
        self.characters_put = self.characters_taken = 0
        self.code: KnownCode | None = None
        self.thread: threading.Thread | None = None
        self.changing = threading.Lock()                         # a start and the end of the thread never cross
        self.stopping = False
        self.copies: list[dict] = []                             # taken from the queue, not written yet
        self.first_try = threading.Event()                       # the file was opened, or cannot be
        self.problem: str | None = None                          # why runs are not saved now
        self.told: set[str] = set()                              # the problems already said in the terminal
        self.db = self.opened = self.save = None

    # -------------------------------------------------------------- called by the app
    def put(self, run) -> None:
        weight = _weight(run)
        if self.runs_put - self.runs_done >= IN_MEMORY or self.characters_put - self.characters_taken + weight > HEAVY_MEMORY:
            self.lost += 1
            return
        self.runs_put += 1
        self.characters_put += weight
        self.queue.put(run)

    def start(self, files) -> None:
        self.code = self.code or KnownCode(self.root, files, time.time())
        self.news = News(self.code, self.about)
        with self.changing:
            self.stopping = False
            if not self.thread or not self.thread.is_alive():    # still there when the last stop took too long
                self.thread = threading.Thread(target=self._work, daemon=True, name="openhood-runs")
                self.thread.start()
        atexit.register(self.stop)

    def stop(self) -> None:
        thread, self.stopping = self.thread, True
        atexit.unregister(self.stop)
        if not thread or not thread.is_alive():
            return
        self.queue.put(None)                                     # wakes it up
        thread.join(STOP)
        if missing := self.runs_put - self.runs_done:
            say(f"the app stopped before every run was saved: {missing} are missing")

    # -------------------------------------------------------------- the writing thread
    def _work(self) -> None:
        failed = False
        while not self._is_over(failed):
            try:
                if self.db is None:
                    self._open()
                    self.first_try.set()
                    if not self.copies:
                        self.problem = None
                self.copies = self.copies or self._take()
                self._save(self.copies)
                self.copies = []
                failed = False
                if not self.stopping:
                    time.sleep(PAUSE)
            except Exception as e:
                failed = True
                self._close()
                self._tell(e)
                self.first_try.set()
                if not self.stopping:
                    time.sleep(TRY_AGAIN)                        # the same copies again: the disk may have room, the file be free

    def _is_over(self, failed: bool) -> bool:
        """The app stops, and everything is written or cannot be. From then on, a start needs a new thread."""
        with self.changing:
            if not self.stopping or not (failed or self.queue.empty() and not self.copies):
                return False
            self._close()
            self.thread = None
            return True

    def _take(self) -> list[dict]:
        """Copies of the runs that ended. Waits for one."""
        copies: list[dict] = []
        size = 0
        while len(copies) < GROUP and size < LARGE_GROUP:
            try:
                run = self.queue.get(block=not copies and not self.stopping)
            except queue.Empty:
                break
            if run is None:                                      # the app stops
                continue
            self.characters_taken += _weight(run)
            try:
                copies.append(fair_copy(run, self.code.function_at))
                size += _weight(run)
            except Exception as e:
                self._lose(e)
            if run.source != "dashboard":                        # the page still reads those
                run.events.clear()
            run.shapes.clear()
        return copies

    def _save(self, copies: list[dict]) -> None:
        if not copies:
            return
        try:
            with writing(self.db):
                self._save_inside(copies)
                if which_file(self.file) != self.opened:
                    raise FileNotFoundError(f"{self.file} was deleted or replaced")
            self.runs_done += len(copies)
            self.problem = None
        except Exception as e:
            if _is_about_the_file(e):
                raise
            self._forget()
            if len(copies) == 1:
                return self._lose(e)
            while copies:                                        # one by one: a run that fails must not lose the others
                self._save(copies[:1])
                del copies[0]                                    # if the file fails now, only the rest is tried again

    def _save_inside(self, copies: list[dict]) -> None:
        self._add_new_files(copies)
        ids = self.save.save(copies)
        self.news.look_at(self.db, "f.first_run_id BETWEEN ? AND ?", (ids[0], ids[-1]))
        self.save.make_room()

    def _add_new_files(self, copies: list[dict]) -> None:
        """The first time a file or a route is seen since the start: what was learned before the code changed is looked at again."""
        for file in sorted({function[0] for copy in copies for function in copy["functions"]} - self.files_added):
            self.code.function_at(file, 0)
            if functions := self.code.functions_in(file):
                self.save.add_file(file, functions, time.time_ns() // 1000)
            self.news.look_at(self.db, "fn.file = ?", (file,))
            self.files_added.add(file)
        for route in {tuple(copy["route"]) for copy in copies} - self.routes_seen:
            self.news.look_at(self.db, "t.method = ? AND t.path = ?", route)
            self.routes_seen.add(route)

    # -------------------------------------------------------------- opening, and what goes wrong
    def _open(self) -> None:
        self.file, self.opened, self.db = open_database(self.dir)
        self._forget()

    def _forget(self) -> None:
        """What we know to be in the file. After a transaction that failed, it is not there."""
        self.save = Save(self.db)
        self.files_added: set[str] = set()
        self.routes_seen: set[tuple] = set()

    def _close(self) -> None:
        if self.db:
            with contextlib.suppress(sqlite3.Error):
                self.db.close()
        self.db = None

    def _lose(self, error: Exception) -> None:
        """This run cannot be saved, the next ones can."""
        self.lost += 1
        self.runs_done += 1
        self._tell(error)

    def _tell(self, error: Exception) -> None:
        self.problem = f"{type(error).__name__}: {error}"
        if self.problem not in self.told:                        # once, not at every run
            self.told.add(self.problem)
            say(f"runs are not saved: {self.problem}")


def _weight(run) -> int:
    """About how many characters it holds."""
    return run.characters + 200 * len(run.events)


def _is_about_the_file(error: Exception) -> bool:
    """Locked, full, damaged, deleted: any run would fail."""
    about_the_run = sqlite3.IntegrityError, sqlite3.DataError, sqlite3.ProgrammingError, sqlite3.InterfaceError
    return isinstance(error, (sqlite3.DatabaseError, OSError)) and not isinstance(error, about_the_run)
