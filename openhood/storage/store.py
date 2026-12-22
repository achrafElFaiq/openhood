"""Every run, kept in a SQLite file of the user's own folder, and what all of them taught (schema.sql).

One thread writes, so a request never waits for the disk. Whatever fails here, the app goes on without it.
"""

from __future__ import annotations

import ast
import atexit
import hashlib
import os
import queue
import re
import sqlite3
import sys
import threading
import time
from pathlib import Path

from ..analysis.declared import Declared, types_of
from .reading import Reading
from .save import Save

VERSION = 7
CHANGES = {2: ["ALTER TABLE external_call ADD COLUMN times INTEGER NOT NULL DEFAULT 1 CHECK (times >= 1)"],
           3: ["ALTER TABLE run ADD COLUMN input_label TEXT", "ALTER TABLE run ADD COLUMN output_label TEXT"],
           4: ["ALTER TABLE fact ADD COLUMN declared INTEGER NOT NULL DEFAULT 0 CHECK (declared IN (0, 1))"],
           5: ["""UPDATE OR IGNORE fact SET type = coalesce((SELECT max(c.via_package) FROM call c
                    JOIN function_version v ON v.id = c.version_id AND v.function_id = fact.callee_id
                    JOIN call p ON p.run_id = c.run_id AND p.step = c.parent_step JOIN function_version w ON w.id = p.version_id
                    AND w.function_id = fact.function_id), '') WHERE kind = 'call' AND function_id IS NOT NULL"""],
           6: ["ALTER TABLE call ADD COLUMN detail_id INTEGER REFERENCES payload(id) ON DELETE RESTRICT",
               "CREATE INDEX call_detail ON call(detail_id) WHERE detail_id IS NOT NULL"],
           7: ["ALTER TABLE error ADD COLUMN line INTEGER"]}      # what brings a file to each version
KEEP, WAITING = 10_000, 1000                                     # runs kept, runs waiting to be written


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


def _functions(tree) -> list[tuple]:
    """[(first line, qualified name, nth, hash of its code)]: the hash ignores comments and layout."""
    out, seen = [], {}

    def walk(node, pre):
        for c in ast.iter_child_nodes(node):
            if isinstance(c, (ast.FunctionDef, ast.AsyncFunctionDef)):
                q = pre + c.name
                seen[q] = seen.get(q, 0) + 1
                out.append((min([c.lineno, *(d.lineno for d in c.decorator_list)]), q, seen[q],
                            hashlib.sha256(ast.dump(c).encode()).hexdigest()))
                walk(c, f"{q}.<locals>.")
            else:
                walk(c, f"{pre}{c.name}." if isinstance(c, ast.ClassDef) else pre)
    walk(tree, "")
    return out


class Store(Reading):
    def __init__(self, root: Path, name: str):
        self.root, self.dir = root, folder(root, name)
        self.file, self.lost = self.dir / "runs.db", 0
        self.failed: str | None = None                           # why no run can be saved
        self.problem: str | None = None                          # why the last run was not saved
        self.queue: queue.Queue = queue.Queue(WAITING)
        self.waiting: list[str] = []                             # files whose functions are not written yet
        self.lines: dict[tuple[str, int], tuple[int, int]] = {}  # (file, first line) -> (function, version)
        self.thread = None
        # what the source says; (method, path) -> what it says about a route
        self.code, self.about = Declared(), {}

    # -------------------------------------------------------------- called by the app
    def put(self, run) -> None:
        try:
            if not self.failed:
                self.queue.put_nowait(run)
        except queue.Full:
            self.lost += 1

    def start(self, files: list[str], about: dict) -> None:
        self.about = about
        self.thread = threading.Thread(target=self._work, args=(files,), daemon=True, name="openhood-runs")
        self.thread.start()
        atexit.register(self.stop)

    def stop(self) -> None:
        """Write what is waiting, for three seconds at most."""
        if self.thread and self.thread.is_alive():
            try:
                self.queue.put(None, timeout=1)
            except queue.Full:
                return
            self.thread.join(3)

    # -------------------------------------------------------------- the writing thread
    def _work(self, files: list[str]) -> None:
        try:
            db = self._open()
            self.waiting, self.files = list(files), set(files)
        except Exception as e:
            self.failed = f"{type(e).__name__}: {e}"
            return print(f"[openhood] runs are not saved: {self.failed}", file=sys.stderr, flush=True)
        count, problem = 0, None
        while (run := self._next(db)) is not None:
            try:
                if not self.file.exists():
                    raise FileNotFoundError(f"{self.file} was deleted while the app was running: restart the app")
                if self.waiting:                                   # the functions of this run first
                    self._sync(db, sorted({e["file"] for e in run.events if e["t"] == "start"} & set(self.waiting)))
                db.execute("BEGIN IMMEDIATE")
                try:
                    Save(self, db, run)
                    db.execute("COMMIT")
                except BaseException:
                    if db.in_transaction:                          # a full disk has already ended it
                        db.execute("ROLLBACK")
                    raise
                count, self.problem = count + 1, None
                if count % 100 == 1:
                    self._prune(db)
            except Exception as e:
                self.lost += 1
                self.problem = f"{type(e).__name__}: {e}"
                if problem != (problem := type(e).__name__):       # once, not at every run
                    print(f"[openhood] a run was not saved: {problem}: {e}", file=sys.stderr, flush=True)
            if run.source != "dashboard":                          # the page still reads those
                run.events.clear()
            run.shapes.clear()
        db.close()

    def _next(self, db):
        """The next run to write. While there is none, the functions of the project are, a few files at a time."""
        while self.waiting:
            try:
                return self.queue.get_nowait()
            except queue.Empty:
                pass
            try:
                self._sync(db, self.waiting[:10])
                if not self.waiting:
                    self._synced(db)
            except Exception as e:
                self.waiting = []
                print(f"[openhood] the functions of the project were not all saved: {type(e).__name__}: {e}", file=sys.stderr,
                      flush=True)
        return self.queue.get()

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

    def _sync(self, db, files: list[str]) -> None:
        """The functions of these files as they are written now."""
        if not files:
            return
        now, read, lines = time.time_ns() // 1000, {}, {}
        for file in files:
            try:
                tree = ast.parse((self.root / file).read_text(encoding="utf-8", errors="replace"))
                read[file] = _functions(tree)
                self.code.read(file, tree)
            except (OSError, SyntaxError, ValueError, RecursionError):
                read[file] = []
        db.execute("BEGIN IMMEDIATE")
        try:
            for file, found in read.items():
                db.execute("UPDATE function_version SET is_current = 0 WHERE is_current = 1 AND function_id IN (SELECT id FROM function WHERE file = ?)", (file,))
                for line, name, nth, code in found:
                    lines[file, line] = self._function(db, file, name, nth, code, now)
            db.execute("COMMIT")
        except BaseException:
            if db.in_transaction:
                db.execute("ROLLBACK")
            raise
        self.lines.update(lines)
        self.waiting = [f for f in self.waiting if f not in read]

    def _synced(self, db) -> None:
        """All the code is known: forget the files that are gone, and compare what was learned with what the code says."""
        db.execute("BEGIN IMMEDIATE")
        try:
            for file, in db.execute("SELECT DISTINCT file FROM function").fetchall():
                if file not in self.files:
                    db.execute("UPDATE function_version SET is_current = 0 WHERE is_current = 1 AND function_id IN (SELECT id FROM function WHERE file = ?)", (file,))
            self._judge(db)
            db.execute("COMMIT")
        except BaseException:
            if db.in_transaction:
                db.execute("ROLLBACK")
            raise

    def _judge(self, db, run: int | None = None) -> None:
        """Mark the facts that the code already says: those of one run, or all when the code has been read again."""
        rows = db.execute("""SELECT f.id, f.kind, f.place, f.type, f.number, f.declared, fn.file, fn.qualname, fn.nth, t.method,
                              t.path FROM fact f
                             LEFT JOIN function fn ON fn.id = f.function_id LEFT JOIN route t ON t.id = f.route_id
                             WHERE ? IS NULL OR f.first_run_id = ?""", (run, run)).fetchall()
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
        try:
            return self.lines.get((Path(file).resolve().relative_to(self.root.resolve()).as_posix(), line)) if file else None
        except ValueError:                                         # not in the project
            return None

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


def _statements(sql: str) -> list[str]:
    out, part = [], ""
    for line in sql.splitlines():
        part += line + "\n"
        if sqlite3.complete_statement(part):
            out.append(part)
            part = ""
    return out
