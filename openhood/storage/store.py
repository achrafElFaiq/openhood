"""Every run, kept in a SQLite file of the user's own folder, and what all of them taught (schema.sql).

One thread writes, so a request never waits for the disk. Whatever fails here, the app goes on without it.
"""

from __future__ import annotations

import ast
import atexit
import contextlib
import hashlib
import os
import queue
import re
import sqlite3
import sys
import threading
import time
from pathlib import Path

from ..parse import parse
from ..say import say
from .declared import Declared, types_of
from .reading import Reading
from .save import Save
from .source import Source, functions_of, places, read

VERSION = 8
CHANGES = {2: ["ALTER TABLE external_call ADD COLUMN times INTEGER NOT NULL DEFAULT 1 CHECK (times >= 1)"],
           3: ["ALTER TABLE run ADD COLUMN input_label TEXT", "ALTER TABLE run ADD COLUMN output_label TEXT"],
           4: ["ALTER TABLE fact ADD COLUMN declared INTEGER NOT NULL DEFAULT 0 CHECK (declared IN (0, 1))"],
           5: ["""UPDATE OR IGNORE fact SET type = coalesce((SELECT max(c.via_package) FROM call c
                    JOIN function_version v ON v.id = c.version_id AND v.function_id = fact.callee_id
                    JOIN call p ON p.run_id = c.run_id AND p.step = c.parent_step JOIN function_version w ON w.id = p.version_id
                    AND w.function_id = fact.function_id), '') WHERE kind = 'call' AND function_id IS NOT NULL"""],
           6: ["ALTER TABLE call ADD COLUMN detail_id INTEGER REFERENCES payload(id) ON DELETE RESTRICT",
               "CREATE INDEX call_detail ON call(detail_id) WHERE detail_id IS NOT NULL"],
           7: ["ALTER TABLE error ADD COLUMN line INTEGER"],
           8: ["""CREATE TABLE call_version (fact_id INTEGER NOT NULL REFERENCES fact(id) ON DELETE CASCADE,
                    version_id INTEGER NOT NULL REFERENCES function_version(id) ON DELETE CASCADE, PRIMARY KEY (fact_id, version_id)) STRICT, WITHOUT ROWID""",
               "INSERT INTO call_version SELECT id, version_id FROM fact WHERE kind = 'call' AND version_id IS NOT NULL"]}      # what brings a file to each version
KEEP, WAITING = 10_000, 1000                                     # runs kept, runs waiting to be written
GROUP = 100                                                      # runs written together, at most
STOP = 8                                                         # seconds to write what is waiting when the app stops: Docker gives 10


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
        self.failed: str | None = None                           # why no run can be saved
        self.opened = threading.Event()                          # the file can be read
        self.problem: str | None = None                          # why the last run was not saved
        self.queue: queue.Queue = queue.Queue(WAITING)
        self.source = Source(root)
        self.read: set[str] = set()                              # files whose functions are written
        self.judged: set[tuple] = set()                          # routes whose facts were compared with the code
        self.lines: dict[tuple[str, int], tuple[int, int]] = {}  # (file, first line) -> (function, version)
        self.thread = None
        self.ended = False                                       # the last run was taken
        self.told: str | None = None                             # the last problem said in the terminal
        # what the source says; (method, path) -> what it says about a route
        self.code, self.about = Declared(self._files_of), {}

    # -------------------------------------------------------------- called by the app
    def put(self, run) -> None:
        try:
            if not self.failed:
                self.queue.put_nowait(run)
        except queue.Full:
            self.lost += 1

    def start(self, files) -> None:
        self.files, self.started, self.ended = files, time.time(), False
        self.thread = threading.Thread(target=self._work, daemon=True, name="openhood-runs")
        self.thread.start()
        atexit.register(self.stop)

    def stop(self) -> None:
        """Write what is waiting before the app ends."""
        thread, self.thread = self.thread, None
        if not thread or not thread.is_alive():
            return
        end = time.monotonic() + STOP
        with contextlib.suppress(queue.Full):
            self.queue.put(None, timeout=STOP)                   # after the runs that wait
        thread.join(max(0, end - time.monotonic()))
        if thread.is_alive():
            say(f"the app stopped before every run was saved: about {self.queue.qsize()} are missing")

    # -------------------------------------------------------------- the writing thread
    def _work(self) -> None:
        try:
            db = self._open()
        except Exception as e:
            self.failed = f"{type(e).__name__}: {e}"
            return say(f"runs are not saved: {self.failed}")
        finally:
            self.opened.set()
        room = 1                                                 # the first run makes room for the next ones
        while runs := self._waiting(room):
            self._save(db, runs)
            room -= len(runs)
            if not room:
                self._make_room(db)
                room = GROUP
        db.close()

    def _waiting(self, most: int) -> list:
        """Wait for a run, then take those that wait behind it. Nothing: the app stops."""
        runs = [] if self.ended else [self.queue.get()]
        while runs and runs[-1] is not None and len(runs) < most and not self.queue.empty():
            runs.append(self.queue.get())
        if runs and runs[-1] is None:
            self.ended = True
            runs.pop()
        return runs

    def _save(self, db, runs: list) -> None:
        """Write these runs together: the disk, which is slow, is waited for once."""
        try:
            if not self.file.exists():
                raise FileNotFoundError(f"{self.file} was deleted while the app was running: restart the app")
            for run in runs:
                self._note(db, run)
            with _writing(db):
                for run in runs:
                    Save(self, db, run)
            self.problem = None
        except Exception as e:
            if len(runs) > 1:                                      # one by one: a run that fails must not lose the others
                for run in runs:
                    self._save(db, [run])
                return
            self.lost += 1
            self.problem = f"{type(e).__name__}: {e}"
            if self.told != (told := type(e).__name__):            # once, not at every run
                self.told = told
                say(f"a run was not saved: {self.problem}")
        for run in runs:
            if run.source != "dashboard":                          # the page still reads those
                run.events.clear()
            run.shapes.clear()

    def _make_room(self, db) -> None:
        try:
            self._prune(db)
        except Exception as e:
            self.problem = f"{type(e).__name__}: {e}"
            say(f"old runs were not deleted: {self.problem}")

    def _open(self):
        if sqlite3.sqlite_version_info < (3, 37):
            raise RuntimeError(f"SQLite 3.37 is needed, this Python has {sqlite3.sqlite_version}")
        self.dir.mkdir(parents=True, exist_ok=True, mode=0o700)
        if os.environ.get("OPENHOOD_DATA") and not (self.dir / ".gitignore").exists():
            (self.dir / ".gitignore").write_text("*\n")
        for _ in range(2):
            if not self.file.exists():
                os.close(os.open(self.file, os.O_CREAT | os.O_RDWR, 0o600))
            db = sqlite3.connect(self.file, timeout=5, isolation_level=None)
            try:
                if db.execute("PRAGMA quick_check").fetchone()[0] != "ok":
                    raise sqlite3.DatabaseError("damaged")
                v = sqlite3.sqlite_version_info                    # older ones can damage a WAL file written by two processes
                safe = v >= (3, 51, 3) or (3, 50, 7) <= v < (3, 51) or (3, 44, 6) <= v < (3, 45)
                db.execute(f"PRAGMA journal_mode={'WAL' if safe else 'DELETE'}")
                db.execute(f"PRAGMA synchronous={'NORMAL' if safe else 'FULL'}")
                db.execute("PRAGMA foreign_keys=ON")
                db.execute("BEGIN IMMEDIATE")
                found = db.execute("PRAGMA user_version").fetchone()[0]
                if found == 0:
                    for statement in _statements((Path(__file__).parent / "schema.sql").read_text()):
                        db.execute(statement)
                for v in range(found + 1, VERSION + 1) if found else ():
                    for statement in CHANGES[v]:
                        db.execute(statement)
                if found < VERSION:
                    db.execute(f"PRAGMA user_version={VERSION}")
                db.execute("COMMIT")
                if found <= VERSION:
                    return db
                db.close()
                self.file = self.dir / f"runs.v{VERSION}.db"       # written by a newer openhood: leave it alone
            except sqlite3.DatabaseError as e:
                db.close()
                if isinstance(e, sqlite3.OperationalError):        # locked, disk full: nothing is wrong with the file
                    raise
                for end in ("", "-wal", "-shm", "-journal"):
                    if (p := Path(f"{self.file}{end}")).exists():
                        p.rename(f"{self.file}.damaged-{int(time.time())}{end}")
        raise RuntimeError("the file of runs cannot be opened")

    def _note(self, db, run) -> None:
        """Before a run is written: the functions of the files it ran in, read once each."""
        files = {e["file"] for e in run.events if e["t"] == "start"}
        if handler := self._shown((run.about.get("function") or (None,))[0]):
            files.add(handler)
        new = sorted(files - self.read)
        if not new and run.served in self.judged:
            return
        now, lines = time.time_ns() // 1000, {}
        with _writing(db):
            for file in new:
                changed, source = self.files.source(file)
                tree = parse(source)
                if tree is None:
                    continue
                self.code.read(file, tree)
                if changed > self.started:                         # edited since the start: not the code that runs
                    continue
                db.execute("UPDATE function_version SET is_current = 0 WHERE is_current = 1 AND function_id IN (SELECT id FROM function WHERE file = ?)", (file,))
                functions = functions_of(tree)
                self._keep_places(db, file, functions)
                for line, name, nth, mark in functions:
                    lines[file, line] = self._function(db, file, name, nth, mark, now)
            self.lines.update(lines)
            for file in new:                                       # what was learned before the code changed
                self._judge(db, "fn.file = ?", (file,))
            self._judge(db, "t.method = ? AND t.path = ?", run.served)
        self.read.update(new)
        self.judged.add(run.served)

    @staticmethod
    def _keep_places(db, file: str, functions: list[tuple]) -> None:
        """Several functions of one name: each stays itself when another is written above it, or deleted. Its code tells which one it is."""
        many = {name for _, name, nth, _ in functions if nth > 1}
        many |= {name for name, in db.execute("SELECT qualname FROM function WHERE file = ? AND nth > 1", (file,))}
        for name in many:
            before = db.execute("SELECT id, nth FROM function WHERE file = ? AND qualname = ?", (file, name)).fetchall()
            marks = set(db.execute("SELECT function_id, code_hash FROM function_version WHERE function_id IN "
                                   "(SELECT id FROM function WHERE file = ? AND qualname = ?)", (file, name)))
            now = {nth: mark for _, q, nth, mark in functions if q == name}
            db.executemany("UPDATE function SET nth = ? WHERE id = ?", [(1_000_000 + i, i) for i, _ in before])
            db.executemany("UPDATE function SET nth = ? WHERE id = ?", [(nth, i) for i, nth in places(before, marks, now).items()])

    def _shown(self, path: str | None) -> str | None:
        return self.files[path] if path else None

    def _files_of(self, cls: str) -> list[tuple]:
        """The project files that hold a class of this name, among the modules the app has imported."""
        files = set()
        for module in list(sys.modules.values()):
            found = getattr(module, "__dict__", {}).get(cls)
            if isinstance(found, type):
                files.add(self._shown(getattr(sys.modules.get(found.__module__), "__file__", None)))
        return [(file, tree) for file in sorted(files - {None}) if (tree := read(self.root / file))]

    def _judge(self, db, which: str, args: tuple) -> None:
        """Mark the facts that the code already says."""
        rows = db.execute(f"""SELECT f.id, f.kind, f.place, f.type, f.number, f.declared, fn.file, fn.qualname, fn.nth, t.method,
                              t.path FROM fact f
                             LEFT JOIN function fn ON fn.id = f.function_id LEFT JOIN route t ON t.id = f.route_id
                             WHERE {which}""", args).fetchall()
        db.executemany("UPDATE fact SET declared = ? WHERE id = ?",
                       [(new, r[0]) for r in rows if (new := int(self._said(db, *r[1:5], r[6:9], r[9:]))) != r[5]])

    def _said(self, db, kind, place, type, number, function, route) -> bool:
        if kind == "call":
            return function[0] is None                             # a route runs its own function
        if kind not in ("input", "output"):
            return False
        if type == "empty":
            return True
        root, path = re.match(r"([^.\[{<]*)(.*)", place, re.S).groups()
        if function[0] is not None:
            given, back = self.code.functions.get(tuple(function), ({}, []))
            return self.code.says(back if kind == "output" else given.get(root, []), path, type)
        about = self.about.get(tuple(route)) or {}
        handler = self._handler(about)
        bare = lambda p: re.sub(r"<[^<>]*>", "", p)                # noqa: E731
        if root == "query":
            return path[1:] in about.get("query", ()) or not path
        if root == "body" and not about.get("input"):              # several values in one body: each is an argument
            name, rest = re.match(r"\.?([^.\[{<]*)(.*)", path, re.S).groups()
            if handler is None:
                return False
            return bool(name) and self.code.says(self._arguments(db, handler[0]).get(name, []), rest, type, True) or any(
                bare(p) in (path[1:], re.match(r"[^.\[{<]*", p)[0] + path)
                for p, in db.execute("SELECT place FROM fact WHERE function_id = ? AND kind = 'input'", (handler[0],)))
        if text := about.get("input" if root == "body" else "output") if not number or number < 300 else None:
            return self.code.says(types_of(ast.Constant(text)), path, type, True)
        if root == "response" and handler and number < 300:        # the same data as what its function returned
            return any(bare(p)[6:] == path for p, in db.execute("SELECT place FROM fact WHERE function_id = ? AND kind = 'output'", (handler[0],)))
        return False

    def _handler(self, about: dict) -> tuple | None:
        file, line, _ = about.get("function") or (None, None, None)
        return self.lines.get((self._shown(file), line))

    def _arguments(self, db, function: int) -> dict:
        return self.code.functions.get(db.execute("SELECT file, qualname, nth FROM function WHERE id = ?",
                                                  (function,)).fetchone(), ({}, []))[0]

    @staticmethod
    def _function(db, file, name, nth, code, now) -> tuple[int, int]:
        db.execute("INSERT INTO function(file, qualname, nth) VALUES (?, ?, ?) ON CONFLICT DO NOTHING", (file, name, nth))
        f = db.execute("SELECT id FROM function WHERE file = ? AND qualname = ? AND nth = ?", (file, name, nth)).fetchone()[0]
        v = db.execute("INSERT INTO function_version(function_id, code_hash, is_current, first_seen_at) VALUES (?, ?, 1, ?) "
                       "ON CONFLICT(function_id, code_hash) DO UPDATE SET is_current = 1 RETURNING id",
                       (f, code, now)).fetchone()[0]
        return f, v

    def _prune(self, db) -> None:
        last = db.execute("SELECT id FROM run ORDER BY id DESC LIMIT 1 OFFSET ?", (KEEP,)).fetchone()
        while last and db.execute("DELETE FROM run WHERE id IN (SELECT id FROM run WHERE id <= ? ORDER BY id LIMIT 100)",
                                  last).rowcount:
            pass
        if last:
            db.execute("DELETE FROM payload WHERE NOT EXISTS (SELECT 1 FROM call WHERE input_id = payload.id) AND NOT EXISTS (SELECT 1 FROM call WHERE output_id = payload.id) AND NOT EXISTS (SELECT 1 FROM call WHERE detail_id = payload.id) "
                       "AND NOT EXISTS (SELECT 1 FROM run WHERE input_id = payload.id) AND NOT EXISTS (SELECT 1 FROM run WHERE output_id = payload.id)")


@contextlib.contextmanager
def _writing(db):
    """One transaction: all of it is written, or nothing."""
    db.execute("BEGIN IMMEDIATE")
    try:
        yield
        db.execute("COMMIT")
    except BaseException:
        if db.in_transaction:                                      # a full disk has already ended it
            db.execute("ROLLBACK")
        raise


def _statements(sql: str) -> list[str]:
    out, part = [], ""
    for line in sql.splitlines():
        part += line + "\n"
        if sqlite3.complete_statement(part):
            out.append(part)
            part = ""
    return out
