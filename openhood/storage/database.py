"""The file where runs are kept: opened, brought to the current version, and written in few long statements.

Python gives its turn to the app at each statement, and waits to get it back: on a busy app, 1,000 rows written one by one take
600 ms, and 1 ms when it is alone. So everything here writes or reads many rows at once.
"""

from __future__ import annotations

import contextlib
import json
import os
import sqlite3
import time
from pathlib import Path

VERSION = 9
_NEW_RUN = """CREATE TABLE new_run (
  id INTEGER PRIMARY KEY AUTOINCREMENT, route_id INTEGER NOT NULL REFERENCES route(id) ON DELETE RESTRICT,
  source TEXT NOT NULL CHECK (source IN ('dashboard', 'http')), path TEXT NOT NULL, started_at INTEGER NOT NULL CHECK (started_at > 0),
  duration_us INTEGER NOT NULL CHECK (duration_us >= 0), status INTEGER, stopped INTEGER NOT NULL CHECK (stopped IN (0, 1)),
  traced INTEGER NOT NULL CHECK (traced IN (0, 1)), input_id INTEGER REFERENCES payload(id) ON DELETE RESTRICT,
  output_id INTEGER REFERENCES payload(id) ON DELETE RESTRICT, input_label TEXT, output_label TEXT, output_type TEXT,
  output_size INTEGER NOT NULL DEFAULT 0 CHECK (output_size >= 0), dropped INTEGER NOT NULL DEFAULT 0 CHECK (dropped >= 0)) STRICT"""
_RUN = ("id, route_id, source, path, started_at, duration_us, status, stopped, traced, input_id, output_id, input_label, output_label, "
        "output_type, output_size, dropped")
CHANGES = {                                                      # what brings a file to each version
    2: ["ALTER TABLE external_call ADD COLUMN times INTEGER NOT NULL DEFAULT 1 CHECK (times >= 1)"],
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
        "INSERT INTO call_version SELECT id, version_id FROM fact WHERE kind = 'call' AND version_id IS NOT NULL"],
    9: [# any status an app can answer: SQLite cannot remove a CHECK from a table
        _NEW_RUN, f"INSERT INTO new_run({_RUN}) SELECT {_RUN} FROM run", "DROP TABLE run", "ALTER TABLE new_run RENAME TO run",
        "CREATE INDEX run_by_route ON run(route_id, id)", "CREATE INDEX run_input ON run(input_id)", "CREATE INDEX run_output ON run(output_id)"],
}
MAX_VALUES = 30_000                                              # in one statement: SQLite takes 32,766


# ------------------------------------------------------------------ opening
def open_database(folder: Path) -> tuple[Path, tuple, sqlite3.Connection]:
    """The file of runs of this folder, which one it is, and its connection, ready to write.
    A damaged file is put aside, and a new one is started."""
    if sqlite3.sqlite_version_info < (3, 37):
        raise RuntimeError(f"SQLite 3.37 is needed, this Python has {sqlite3.sqlite_version}")
    folder.mkdir(parents=True, exist_ok=True, mode=0o700)
    if os.environ.get("OPENHOOD_DATA") and not (folder / ".gitignore").exists():
        (folder / ".gitignore").write_text("*\n")
    file = folder / "runs.db"
    for _ in range(3):
        if not file.exists():
            os.close(os.open(file, os.O_CREAT | os.O_RDWR, 0o600))
        opened = which_file(file)
        db = sqlite3.connect(file, timeout=5, isolation_level=None)
        try:
            if _bring_to_this_version(db):
                return file, opened, db
            db.close()
            file = folder / f"runs.v{VERSION}.db"                # written by a newer openhood: leave it alone
        except sqlite3.OperationalError:                         # locked, disk full: nothing is wrong with the file
            db.close()
            raise
        except sqlite3.DatabaseError:
            db.close()
            _put_aside(file, opened)
    raise RuntimeError("the file of runs cannot be opened")


def _bring_to_this_version(db) -> bool:
    """False when the file is from a newer openhood."""
    if db.execute("PRAGMA quick_check").fetchone()[0] != "ok":
        raise sqlite3.DatabaseError("damaged")
    version = sqlite3.sqlite_version_info                        # older ones can damage a WAL file written by two processes
    is_safe = version >= (3, 51, 3) or (3, 50, 7) <= version < (3, 51) or (3, 44, 6) <= version < (3, 45)
    db.execute(f"PRAGMA journal_mode={'WAL' if is_safe else 'DELETE'}")
    db.execute(f"PRAGMA synchronous={'NORMAL' if is_safe else 'FULL'}")
    with writing(db):
        found = db.execute("PRAGMA user_version").fetchone()[0]
        if found > VERSION:
            return False
        for statement in _statements((Path(__file__).parent / "schema.sql").read_text()) if found == 0 else ():
            db.execute(statement)
        for v in range(found + 1, VERSION + 1) if found else ():
            for statement in CHANGES[v]:
                db.execute(statement)
        db.execute(f"PRAGMA user_version={VERSION}")
    db.execute("PRAGMA foreign_keys=ON")
    return True


def which_file(file: Path) -> tuple | None:
    """Changes when another file takes this name. None when there is no file."""
    try:
        found = file.stat()
    except FileNotFoundError:
        return None
    return found.st_dev, found.st_ino


def _put_aside(file: Path, damaged: tuple) -> None:
    """Several processes can find the same damage. The first one moves the file, the others must not move the new one."""
    with contextlib.closing(sqlite3.connect(file.with_name("damaged.lock"), timeout=5, isolation_level=None)) as one_at_a_time:
        one_at_a_time.execute("BEGIN EXCLUSIVE")                 # until it is closed
        if which_file(file) != damaged:
            return
        number = int(time.time())
        while Path(f"{file}.damaged-{number}").exists():
            number += 1
        for end in ("", "-wal", "-shm", "-journal"):
            if (part := Path(f"{file}{end}")).exists():
                part.rename(f"{file}.damaged-{number}{end}")


def _statements(sql: str) -> list[str]:
    out, part = [], ""
    for line in sql.splitlines():
        part += line + "\n"
        if sqlite3.complete_statement(part):
            out.append(part)
            part = ""
    return out


# ------------------------------------------------------------------ writing and reading many rows at once
@contextlib.contextmanager
def writing(db):
    """One transaction: all of it is written, or nothing."""
    db.execute("BEGIN IMMEDIATE")
    try:
        yield
        db.execute("COMMIT")
    except BaseException:
        if db.in_transaction:                                    # a full disk has already ended it
            db.execute("ROLLBACK")
        raise


def insert(db, into: str, rows: list, on_conflict: str = "") -> None:
    """insert(db, "route(method, path)", [("GET", "/a"), ("GET", "/b")], "ON CONFLICT DO NOTHING")"""
    if not rows:
        return
    width = len(rows[0])
    one, most = f"({','.join('?' * width)})", MAX_VALUES // width
    for start in range(0, len(rows), most):
        some = rows[start:start + most]
        db.execute(f"INSERT INTO {into} VALUES {','.join([one] * len(some))} {on_conflict}", [value for row in some for value in row])


def select(db, columns: str, rest: str, *values) -> list[list]:
    """select(db, "id, path", "FROM route WHERE id IN (SELECT value FROM json_each(?))", [1, 2]). A list is given as JSON."""
    values = [json.dumps(value) if isinstance(value, list) else value for value in values]
    return json.loads(db.execute(f"SELECT json_group_array(json_array({columns})) {rest}", values).fetchone()[0])
