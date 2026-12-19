"""Every run, kept in a SQLite file of the user's own folder, and what all of them taught (store.sql).

One thread writes, so a request never waits for the disk. Whatever fails here, the app goes on without it.
"""

from __future__ import annotations

import ast
import atexit
import hashlib
import json
import os
import queue
import re
import sqlite3
import sys
import threading
import time
from collections import Counter
from pathlib import Path
from urllib.parse import parse_qsl

from .declared import Declared, types_of
from .label import received, returned
from .shape import learn, shape
from .show import hide, hide_data, secret

VERSION = 7
CHANGES = {2: ["ALTER TABLE external_call ADD COLUMN times INTEGER NOT NULL DEFAULT 1 CHECK (times >= 1)"],
           3: ["ALTER TABLE run ADD COLUMN input_label TEXT", "ALTER TABLE run ADD COLUMN output_label TEXT"],
           4: ["ALTER TABLE fact ADD COLUMN declared INTEGER NOT NULL DEFAULT 0 CHECK (declared IN (0, 1))"],
           5: ["""UPDATE OR IGNORE fact SET type = coalesce((SELECT max(c.via_package) FROM call c JOIN function_version v ON v.id = c.version_id AND v.function_id = fact.callee_id
                    JOIN call p ON p.run_id = c.run_id AND p.step = c.parent_step JOIN function_version w ON w.id = p.version_id AND w.function_id = fact.function_id), '') WHERE kind = 'call' AND function_id IS NOT NULL"""],
           6: ["ALTER TABLE call ADD COLUMN detail_id INTEGER REFERENCES payload(id) ON DELETE RESTRICT", "CREATE INDEX call_detail ON call(detail_id) WHERE detail_id IS NOT NULL"],
           7: ["ALTER TABLE error ADD COLUMN line INTEGER"]}      # what brings a file to each version
KEEP, WAITING, FACTS = 10_000, 1000, 300                         # runs kept, runs waiting to be written, facts of one kind about one thing


def folder(root: Path, name: str) -> Path:
    """Out of the project, so it is never committed, copied into an image or synced with it."""
    if own := os.environ.get("OPENHOOD_DATA"):
        base = Path(own).expanduser()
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
                out.append((min([c.lineno, *(d.lineno for d in c.decorator_list)]), q, seen[q], hashlib.sha256(ast.dump(c).encode()).hexdigest()))
                walk(c, f"{q}.<locals>.")
            else:
                walk(c, f"{pre}{c.name}." if isinstance(c, ast.ClassDef) else pre)
    walk(tree, "")
    return out


def _address(host: str, port) -> tuple[str, int]:
    """Without what changes at each call: the random part of a name, a port given by the system."""
    host = host.lower().rstrip(".")
    if not re.fullmatch(r"[\d.]+|[0-9a-f:]+|/.*", host):
        host = ".".join("*" if len(x) >= 8 and sum(c.isdigit() for c in x) >= 3 else x for x in host.split("."))
    return host, port or 0


class Store:
    def __init__(self, root: Path, name: str):
        self.root, self.dir = root, folder(root, name)
        self.file, self.failed, self.lost = self.dir / "runs.db", None, 0
        self.queue: queue.Queue = queue.Queue(WAITING)
        self.waiting: list[str] = []                             # files whose functions are not written yet
        self.lines: dict[tuple[str, int], tuple[int, int]] = {}  # (file, first line) -> (function, version)
        self.thread = None
        self.code, self.about = Declared(), {}                   # what the source says; (method, path) -> what it says about a route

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
                if self.waiting:                                   # the functions of this run first
                    self._sync(db, sorted({e["file"] for e in run.events if e["t"] == "start"} & set(self.waiting)))
                db.execute("BEGIN IMMEDIATE")
                try:
                    _Save(self, db, run)
                    db.execute("COMMIT")
                except BaseException:
                    db.execute("ROLLBACK")
                    raise
                count += 1
                if count % 100 == 1:
                    self._prune(db)
            except Exception as e:
                self.lost += 1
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
                print(f"[openhood] the functions of the project were not all saved: {type(e).__name__}: {e}", file=sys.stderr, flush=True)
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
                    for statement in _statements((Path(__file__).parent / "store.sql").read_text()):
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
            db.execute("ROLLBACK")
            raise

    def _judge(self, db, run: int | None = None) -> None:
        """Mark the facts that the code already says: those of one run, or all when the code has been read again."""
        rows = db.execute("""SELECT f.id, f.kind, f.place, f.type, f.number, f.declared, fn.file, fn.qualname, fn.nth, t.method, t.path FROM fact f
                             LEFT JOIN function fn ON fn.id = f.function_id LEFT JOIN route t ON t.id = f.route_id WHERE ? IS NULL OR f.first_run_id = ?""", (run, run)).fetchall()
        db.executemany("UPDATE fact SET declared = ? WHERE id = ?", [(new, r[0]) for r in rows if (new := int(self._said(db, *r[1:5], r[6:9], r[9:]))) != r[5]])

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
                bare(p) in (path[1:], re.match(r"[^.\[{<]*", p)[0] + path) for p, in db.execute("SELECT place FROM fact WHERE function_id = ? AND kind = 'input'", (handler[0],)))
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
        return self.code.functions.get(db.execute("SELECT file, qualname, nth FROM function WHERE id = ?", (function,)).fetchone(), ({}, []))[0]

    @staticmethod
    def _function(db, file, name, nth, code, now) -> tuple[int, int]:
        db.execute("INSERT INTO function(file, qualname, nth) VALUES (?, ?, ?) ON CONFLICT DO NOTHING", (file, name, nth))
        f = db.execute("SELECT id FROM function WHERE file = ? AND qualname = ? AND nth = ?", (file, name, nth)).fetchone()[0]
        v = db.execute("INSERT INTO function_version(function_id, code_hash, is_current, first_seen_at) VALUES (?, ?, 1, ?) "
                       "ON CONFLICT(function_id, code_hash) DO UPDATE SET is_current = 1 RETURNING id", (f, code, now)).fetchone()[0]
        return f, v

    def _prune(self, db) -> None:
        last = db.execute("SELECT id FROM run ORDER BY id DESC LIMIT 1 OFFSET ?", (KEEP,)).fetchone()
        while last and db.execute("DELETE FROM run WHERE id IN (SELECT id FROM run WHERE id <= ? ORDER BY id LIMIT 100)", last).rowcount:
            pass
        if last:
            db.execute("DELETE FROM payload WHERE NOT EXISTS (SELECT 1 FROM call WHERE input_id = payload.id) AND NOT EXISTS (SELECT 1 FROM call WHERE output_id = payload.id) AND NOT EXISTS (SELECT 1 FROM call WHERE detail_id = payload.id) "
                       "AND NOT EXISTS (SELECT 1 FROM run WHERE input_id = payload.id) AND NOT EXISTS (SELECT 1 FROM run WHERE output_id = payload.id)")

    # -------------------------------------------------------------- read by the page
    def _read(self, sql: str, args=()) -> list[dict]:
        db = sqlite3.connect(f"{self.file.as_uri()}?mode=ro", uri=True, timeout=5)
        try:
            db.row_factory = sqlite3.Row
            return [dict(r) for r in db.execute(sql, args)]
        finally:
            db.close()

    def list(self, before: int = 0, after: int = 0, only: str = "", route: int = 0) -> dict:
        if self.failed or not self.file.exists():
            return {"runs": [], "total": 0, "routes": [], "file": str(self.file), "failed": self.failed, "lost": self.lost}
        where = ["r.id > :after", "(:before = 0 OR r.id < :before)", "(:route = 0 OR r.route_id = :route)"]
        where += {"new": ["EXISTS (SELECT 1 FROM fact f WHERE f.first_run_id = r.id AND NOT f.declared)"], "errors": ["(r.status >= 400 OR EXISTS (SELECT 1 FROM error e WHERE e.run_id = r.id))"],
                  "external": ["EXISTS (SELECT 1 FROM external_call x WHERE x.run_id = r.id)"]}.get(only, [])
        runs = self._read(f"""SELECT r.id, r.source, t.method, t.path AS route, r.path, r.started_at, r.duration_us, r.status, r.stopped, r.traced, r.output_type, r.output_size, r.input_label, r.output_label,
              substr(i.body, 1, 2000) AS input, substr(o.body, 1, 2000) AS output, (SELECT count(*) FROM call c WHERE c.run_id = r.id) AS calls,
              (SELECT json_group_array(json_object('exception', e.exception, 'code', e.code, 'caught', e.caught_step IS NOT NULL, 'function', fn.qualname)) FROM error e
                 LEFT JOIN call c ON c.run_id = e.run_id AND c.step = e.raised_step LEFT JOIN function_version v ON v.id = c.version_id LEFT JOIN function fn ON fn.id = v.function_id WHERE e.run_id = r.id) AS errors,
              (SELECT json_group_array(json_object('host', h, 'port', p, 'count', n)) FROM (SELECT x.host AS h, x.port AS p, sum(x.times) AS n FROM external_call x WHERE x.run_id = r.id GROUP BY 1, 2 ORDER BY 3 DESC)) AS external,
              (SELECT json_group_object(k, n) FROM (SELECT f.kind AS k, count(DISTINCT CASE WHEN f.kind IN ('input', 'output') THEN coalesce(f.function_id, -f.route_id) ELSE f.id END) AS n FROM fact f WHERE f.first_run_id = r.id AND NOT f.declared GROUP BY 1)) AS new
            FROM run r JOIN route t ON t.id = r.route_id LEFT JOIN payload i ON i.id = r.input_id LEFT JOIN payload o ON o.id = r.output_id
            WHERE {' AND '.join(where)} ORDER BY r.id DESC LIMIT 100""", {"before": before, "after": after, "route": route})
        for r in runs:
            r.update({k: json.loads(r[k]) for k in ("errors", "external", "new")})
        return {"runs": runs, "total": self._read("SELECT count(*) AS n FROM run")[0]["n"], "file": str(self.file), "failed": None, "lost": self.lost,
                "routes": self._read("SELECT t.id, t.method, t.path, count(*) AS runs FROM route t JOIN run r ON r.route_id = t.id GROUP BY t.id ORDER BY t.path, t.method")}

    def one(self, rid: int) -> dict | None:
        run = self._read("""SELECT r.*, t.method, t.path AS route, i.body AS input, o.body AS output FROM run r JOIN route t ON t.id = r.route_id
                            LEFT JOIN payload i ON i.id = r.input_id LEFT JOIN payload o ON o.id = r.output_id WHERE r.id = ?""", (rid,))
        if not run:
            return None
        calls = self._read("""SELECT c.step, c.parent_step, c.order_no, v.function_id, fn.file, fn.qualname, v.is_current, c.via_package, c.via_name, c.start_us, c.duration_us, c.items, i.body AS input, o.body AS output, c.error_no, d.body AS detail
                              FROM call c JOIN function_version v ON v.id = c.version_id JOIN function fn ON fn.id = v.function_id JOIN payload i ON i.id = c.input_id LEFT JOIN payload o ON o.id = c.output_id
                              LEFT JOIN payload d ON d.id = c.detail_id WHERE c.run_id = ? ORDER BY c.step""", (rid,))
        lines = {f: line for (_, line), (f, _) in self.lines.items()}
        for c in calls:
            c["input"], c["line"], c["detail"] = json.loads(c["input"]), lines.get(c.pop("function_id"), 0), json.loads(c["detail"]) if c["detail"] else {}
        return {"run": run[0], "calls": calls, "errors": self._read("SELECT * FROM error WHERE run_id = ? ORDER BY no", (rid,)),
                "external": self._read("SELECT step, line_offset, host, port, times FROM external_call WHERE run_id = ? ORDER BY step, line_offset", (rid,)),
                "new": self._read("""SELECT f.kind, f.place, f.type, f.number, fn.file, fn.qualname, g.qualname AS callee FROM fact f LEFT JOIN function fn ON fn.id = f.function_id
                                     LEFT JOIN function g ON g.id = f.callee_id WHERE f.first_run_id = ? AND NOT f.declared ORDER BY f.id""", (rid,))}

    def overview(self) -> dict:
        """The first page: is recording working, what fails, what is new, what the app reaches outside, each route in numbers."""
        base = {"file": str(self.file), "failed": self.failed, "lost": self.lost, "total": 0, "last": None, "routes": [], "failing": [], "new": [], "external": [], "warnings": {}}
        if self.failed or not self.file.exists():
            return base
        runs = self._read("""SELECT r.id, r.route_id, r.started_at, r.duration_us, r.status, r.stopped, r.dropped, r.traced,
              EXISTS (SELECT 1 FROM error e WHERE e.run_id = r.id AND e.caught_step IS NULL) AS unhandled, EXISTS (SELECT 1 FROM external_call x WHERE x.run_id = r.id) AS outside FROM run r ORDER BY r.started_at""")
        bad = lambda r: (r["status"] is None and not r["stopped"]) or (r["status"] or 0) >= 400 or r["unhandled"]      # stopped from the page: not a failure
        per = {}
        for r in runs:
            per.setdefault(r["route_id"], []).append(r)
        routes = []
        for t in self._read("SELECT id, method, path FROM route"):
            mine = per.get(t["id"], [])
            if not mine:
                continue
            took = sorted(r["duration_us"] for r in mine)
            last = mine[-1]
            routes.append({**t, "runs": len(mine), "failed": sum(map(bad, mine)), "median_us": took[len(took) // 2], "max_us": took[-1], "last_at": last["started_at"], "last_status": last["status"],
                           "last_failed_at": max((r["started_at"] for r in mine if bad(r)), default=None)})
        errors = self._read("""SELECT r.route_id, e.exception, e.code, count(*) AS n, max(r.started_at) AS last_at FROM error e JOIN run r ON r.id = e.run_id
                               WHERE e.caught_step IS NULL GROUP BY 1, 2, 3 ORDER BY n DESC""")
        failing = []
        for t in routes:
            if t["failed"]:
                failing.append({"route_id": t["id"], "method": t["method"], "path": t["path"], "failed": t["failed"], "runs": t["runs"], "last_at": t["last_failed_at"],
                                "errors": [{"exception": e["exception"], "code": e["code"], "n": e["n"]} for e in errors if e["route_id"] == t["id"]],
                                "statuses": sorted(Counter("no answer" if r["status"] is None else r["status"] for r in per[t["id"]] if bad(r)).items(), key=lambda x: -x[1])})
        failing.sort(key=lambda x: -x["last_at"])
        new = self._read("""SELECT f.kind, f.place, f.type, f.number, f.first_seen_at, f.first_run_id, fn.file, fn.qualname, g.qualname AS callee, coalesce(t.method, u.method) AS method, coalesce(t.path, u.path) AS route,
              coalesce(t.id, u.id) AS route_id FROM fact f LEFT JOIN function fn ON fn.id = f.function_id LEFT JOIN function g ON g.id = f.callee_id LEFT JOIN route t ON t.id = f.route_id
              LEFT JOIN run x ON x.id = f.first_run_id LEFT JOIN route u ON u.id = x.route_id WHERE NOT f.declared ORDER BY f.first_seen_at DESC, f.id DESC LIMIT 40""")
        external = self._read("""SELECT x.host, x.port, sum(x.times) AS times, count(DISTINCT x.run_id) AS runs, max(r.started_at) AS last_at,
              (SELECT json_group_array(q) FROM (SELECT DISTINCT fn.qualname AS q FROM external_call y JOIN call c ON c.run_id = y.run_id AND c.step = y.step JOIN function_version v ON v.id = c.version_id
                 JOIN function fn ON fn.id = v.function_id WHERE y.host = x.host AND y.port = x.port)) AS functions,
              (SELECT json_group_array(json_object('id', t.id, 'method', t.method, 'path', t.path)) FROM (SELECT DISTINCT r2.route_id AS rid FROM external_call y JOIN run r2 ON r2.id = y.run_id
                 WHERE y.host = x.host AND y.port = x.port) JOIN route t ON t.id = rid) AS routes
            FROM external_call x JOIN run r ON r.id = x.run_id GROUP BY x.host, x.port ORDER BY times DESC""")
        for x in external:
            x["functions"], x["routes"] = json.loads(x["functions"]), json.loads(x["routes"])
        warn = {"dropped": [r["id"] for r in runs if r["dropped"]], "untraced": [r["id"] for r in runs if not r["traced"]]}
        took = sorted(r["duration_us"] for r in runs)
        points = [[r["id"], r["route_id"], r["started_at"], r["duration_us"], int(bad(r)), r["status"]] for r in runs[-3000:]]      # one per run, for the charts
        return {**base, "total": len(runs), "last": runs[-1]["started_at"] if runs else None, "last_status": runs[-1]["status"] if runs else None, "failed_total": sum(map(bad, runs)),
                "median_us": took[len(took) // 2] if took else None, "max_us": took[-1] if took else None, "points": points, "routes": routes, "failing": failing, "new": new, "external": external, "warnings": warn}

    def known(self, route: int = 0) -> dict:
        """What all the runs proved, for one route or all: each function once, and who called it. Built from facts, so it outlives the runs."""
        if self.failed or not self.file.exists():
            return {"routes": [], "functions": [], "calls": []}
        n, mine = {"route": route}, "AND (f.route_id = :route OR EXISTS (SELECT 1 FROM route_fact x WHERE x.fact_id = f.id AND x.route_id = :route))" if route else ""
        here = "EXISTS (SELECT 1 FROM function_version w WHERE w.function_id = {} AND w.is_current)"
        calls = self._read(f"""SELECT f.function_id AS a, f.route_id AS route, f.callee_id AS b, f.type AS via, f.function_id IS NOT NULL AND NOT coalesce(v.is_current, 0) AS old FROM fact f LEFT JOIN function_version v ON v.id = f.version_id
                               WHERE f.kind = 'call' AND {here.format('f.callee_id')} AND (f.function_id IS NULL OR {here.format('f.function_id')}) {mine} ORDER BY f.id""", n)
        ids = {i for c in calls for i in (c["a"], c["b"]) if i}
        lines = {f: line for (_, line), (f, _) in self.lines.items()}
        out = {r["id"]: {**r, "line": lines.get(r["id"], 0), "runs": 0, "errors": [], "external": []} for r in self._read("SELECT id, file, qualname FROM function") if r["id"] in ids}
        for r in self._read(f"SELECT v.function_id AS f, count(DISTINCT c.run_id) AS n FROM call c JOIN function_version v ON v.id = c.version_id {'JOIN run r ON r.id = c.run_id AND r.route_id = :route' if route else ''} GROUP BY 1", n):
            if r["f"] in out:
                out[r["f"]]["runs"] = r["n"]
        for r in self._read(f"SELECT f.function_id AS f, f.kind, f.place, f.type, f.number FROM fact f WHERE f.kind IN ('raised', 'external') AND f.function_id IS NOT NULL {mine} ORDER BY f.id", n):
            if r["f"] in out:
                out[r["f"]]["external" if r["kind"] == "external" else "errors"].append({"host": r["place"], "port": r["number"]} if r["kind"] == "external" else {"exception": r["type"], "code": r["number"] or None})
        return {"routes": self._read("SELECT id, method, path FROM route ORDER BY path, method"), "functions": list(out.values()), "calls": calls}

    def function(self, id: int, route: int = 0) -> dict | None:
        found = self._read("SELECT id, file, qualname, (SELECT max(c.items) FROM call c JOIN function_version v ON v.id = c.version_id WHERE v.function_id = function.id) AS items FROM function WHERE id = ?", (id,))
        if not found:
            return None
        n, on = {"id": id, "route": route}, "JOIN run r ON r.id = {}.run_id AND r.route_id = :route" if route else ""
        recent = self._read("""SELECT c.run_id, c.step, t.method, t.path AS route, r.started_at + c.start_us AS at, c.duration_us, i.body AS input, o.body AS output, e.exception, e.code, e.message FROM call c
                               JOIN function_version v ON v.id = c.version_id AND v.function_id = :id JOIN run r ON r.id = c.run_id AND (:route = 0 OR r.route_id = :route) JOIN route t ON t.id = r.route_id
                               JOIN payload i ON i.id = c.input_id LEFT JOIN payload o ON o.id = c.output_id LEFT JOIN error e ON e.run_id = c.run_id AND e.no = c.error_no
                               ORDER BY c.run_id DESC, c.step DESC LIMIT 20""", n)
        for c in recent:
            c["input"] = json.loads(c["input"])
        # every call of it: how many, how long, when; the last ones one by one, for the strip
        times = self._read("""SELECT c.run_id, c.step, c.duration_us AS us, c.error_no IS NOT NULL AS raised, r.started_at + c.start_us AS at FROM call c
                              JOIN function_version v ON v.id = c.version_id AND v.function_id = :id JOIN run r ON r.id = c.run_id AND (:route = 0 OR r.route_id = :route)
                              ORDER BY c.run_id, c.step""", n)
        done = sorted(t["us"] for t in times if t["us"] is not None)
        stats = {"calls": len(times), "runs": len({t["run_id"] for t in times}), "raised": sum(t["raised"] for t in times),
                 "median_us": done[len(done) // 2] if done else None, "max_us": done[-1] if done else None,
                 "first_at": times[0]["at"] if times else None, "last_at": max(t["at"] for t in times) if times else None,
                 "last": [[t["run_id"], t["step"], t["us"], t["raised"]] for t in times[-60:]]}
        return {**found[0], "recent": recent, "stats": stats,
                "facts": self._read("""SELECT f.kind, f.place, f.type, f.number, fn.file, fn.qualname, g.qualname AS callee FROM fact f JOIN function fn ON fn.id = f.function_id
                                       LEFT JOIN function g ON g.id = f.callee_id WHERE f.function_id = ? ORDER BY f.id""", (id,)),
                "callers": self._read("""SELECT DISTINCT fn.qualname, t.method, t.path AS route FROM fact f LEFT JOIN function fn ON fn.id = f.function_id LEFT JOIN route t ON t.id = f.route_id
                                         WHERE f.kind = 'call' AND f.callee_id = ? ORDER BY f.id""", (id,)),
                "errors": self._read(_ERRORS.format(", e.statement, max(e.message) AS message, max(h.qualname) AS handler", "f, 2, 3, 4, e.statement", "AND v.function_id = :id", on.format("e")), n),
                "external": self._read(_PLACES.format("AND v.function_id = :id", on.format("x")), n)}


# what the calls of a function raised, and the addresses they called
_ERRORS = """SELECT v.function_id AS f, e.exception, e.code, e.caught_step IS NOT NULL AS caught, max(e.escaped) AS escaped, count(*) AS n{0} FROM error e {3}
               JOIN call c ON c.run_id = e.run_id AND c.step = e.raised_step JOIN function_version v ON v.id = c.version_id {2}
               LEFT JOIN call k ON k.run_id = e.run_id AND k.step = e.caught_step LEFT JOIN function_version w ON w.id = k.version_id LEFT JOIN function h ON h.id = w.function_id
             GROUP BY {1} ORDER BY n DESC"""
_PLACES = """SELECT v.function_id AS f, x.host, x.port, sum(x.times) AS count FROM external_call x {1} JOIN call c ON c.run_id = x.run_id AND c.step = x.step
               JOIN function_version v ON v.id = c.version_id {0} GROUP BY 1, 2, 3 ORDER BY 4 DESC"""


def _statements(sql: str) -> list[str]:
    out, part = [], ""
    for line in sql.splitlines():
        part += line + "\n"
        if sqlite3.complete_statement(part):
            out.append(part)
            part = ""
    return out


class _Save:
    """One run, in one transaction."""

    def __init__(self, store: Store, db, run):
        self.store, self.db, self.run, self.texts = store, db, run, {}
        self.facts: dict[tuple, int | None] = {}                  # (function, route, kind, place, type, number, callee) -> version
        method, path = run.served
        db.execute("INSERT INTO route(method, path) VALUES (?, ?) ON CONFLICT DO NOTHING", (method, path))
        self.route = db.execute("SELECT id FROM route WHERE method = ? AND path = ?", (method, path)).fetchone()[0]
        self._request()
        self._calls()
        self._learned()
        store._judge(db, self.id)

    def _text(self, body: str | None) -> int | None:
        if body is None:
            return None
        body = self.run.mask(body)
        if body not in self.texts:
            h = hashlib.sha256(body.encode("utf-8", "replace")).digest()
            self.db.execute("INSERT INTO payload(sha256, body) VALUES (?, ?) ON CONFLICT DO NOTHING", (h, body.encode("utf-8", "replace").decode()))
            self.texts[body] = self.db.execute("SELECT id FROM payload WHERE sha256 = ?", (h,)).fetchone()[0]
        return self.texts[body]

    def _known(self, kind: str, function: int | None = None, number: int = 0) -> set:
        who, i = ("function_id", function) if function else ("route_id", self.route)
        return set(self.db.execute(f"SELECT place, type FROM fact WHERE {who} = ? AND kind = ? AND number = ?", (i, kind, number)))

    def _fact(self, kind: str, at: tuple | None = None, place: str = "", type: str = "", number: int = 0, callee: int | None = None) -> None:
        self.facts[at[0] if at else None, None if at else self.route, kind, place, type, number, callee] = at[1] if at else None

    def _shapes(self, kind: str, seen: list, at: tuple | None = None, number: int = 0) -> None:
        if not seen:
            return
        key = kind, at and at[0], number
        have = self.known[key] if key in self.known else self.known.setdefault(key, self._known(*key))
        for s in seen:
            for place, type in learn(have, s):
                if (place, type) in have or len(have) < FACTS:
                    have.add((place, type))
                    self._fact(kind, at, place, type, number)

    def _request(self) -> None:
        run, self.known = self.run, {}
        given, seen, sent = {}, [], None
        if params := run.request.get("params"):                    # the values in the address
            given["path"] = {k: "•••" if secret(k) else hide(v) for k, v in params.items()}
        query = parse_qsl(run.request["query"], keep_blank_values=True)
        if query:
            given["query"] = {k: "•••" if secret(k) else hide(v) for k, v in query}
            seen.append(shape(dict(query), "query"))
        body, kind = run.request["body"], run.request["type"]
        if body:
            data = sent = _json(body) if "json" in kind or not kind else None
            if data is not None:
                given["body"] = hide_data(data[0])
                seen.append(shape(data[0], "body"))
            elif "x-www-form-urlencoded" in kind and run.request["size"] == len(body):
                form = dict(parse_qsl(body.decode("utf-8", "replace"), keep_blank_values=True))
                given["body"] = {k: "•••" if secret(k) else hide(v) for k, v in form.items()}
                seen.append(shape(form, "body"))
            else:
                given["body"] = f"<{run.request['size']:,} bytes, {kind or 'no content type'}>"
                seen.append(({("body", kind.split(";")[0] or "bytes")}, {}))
        kind, body, status = run.answer["type"], run.answer["body"], run.answer["status"]
        data = _json(body) if "json" in kind and run.answer["size"] == len(body) else None
        if data is not None:
            output = json.dumps(hide_data(data[0]), ensure_ascii=False)
        elif body and any(x in kind for x in ("json", "text", "xml", "yaml")):
            output = hide(body.decode("utf-8", "replace"))
        else:
            output = f"<{run.answer['size']:,} bytes, {kind or 'no content type'}>" if run.answer["size"] else None
        refused = status == 422 and data is not None and isinstance(data[0], dict) and isinstance(data[0].get("detail"), list)      # FastAPI's answer to a wrong input
        labels = received(run.about, run.request, sent, refused), returned(run.about, run.answer, data, refused, self._returned())
        self.id = self.db.execute("INSERT INTO run(route_id, source, path, started_at, duration_us, status, stopped, traced, input_id, output_id, output_type, output_size, dropped, input_label, output_label) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                                  (self.route, run.source, hide(run.request["path"]), run.started, int(run.took * 1000), status, run.stopped, run.traced,
                                   self._text(json.dumps(given, ensure_ascii=False)) if given else None, self._text(output), kind or None, run.answer["size"], run.dropped, *labels)).lastrowid
        if refused:
            have = self._known("refused")
            for d in data[0]["detail"]:
                if isinstance(d, dict) and isinstance(d.get("loc"), list) and isinstance(d.get("type"), str):
                    loc = d["loc"][:-1] if d["type"] == "extra_forbidden" else d["loc"]      # a name chosen by the caller
                    x = ".".join("[]" if isinstance(p, int) else str(p) for p in loc)[:200] or "request", d["type"]
                    if x in have or len(have) < 50:
                        have.add(x)
                        self._fact("refused", None, *x)
        else:
            self._shapes("input", seen)
            if status and not run.about["socket"]:
                self._shapes("output", [shape(data[0], "response") if data is not None else ({("response", kind.split(";")[0] or "empty")}, {})], number=status)

    def _returned(self) -> str | None:
        """The class of what the route's function gave back, when it describes data."""
        file, line, name = self.run.about.get("function") or (None, None, None)
        for e in self.run.events:
            if e["t"] == "start" and e["line"] == line and e["name"] == name:
                for facts, names in self.run.shapes.get((e["id"], "output"), []):
                    return next((t for p, t in facts if p == "return" and f"return<{t}>" in names), None)
        return None

    def _calls(self) -> None:
        run, db = self.run, self.db
        steps: dict[int, dict] = {}
        no, top, past = {None: 0}, {None: 0}, {None: 0}            # as in the page: one more than everything that had to finish before
        places = []

        def rise(i) -> None:
            while i is not None:
                up = steps[i]["parent"]
                top[up] = max(top[up], top[i])
                if steps[i].get("over") or steps[i].get("gave"):
                    past[up] = max(past[up], top[i])
                i = up
        for e in list(run.events):
            i = e.get("id")
            if e["t"] == "start":
                steps[i], up = {**e}, e["parent"]
                no[i] = top[i] = max(no[up], past[up]) + 1
                past[i] = 0
                rise(i)
            elif e["t"] == "yield":
                steps[i]["gave"] = True
                rise(i)
            elif e["t"] == "end":
                steps[i].update(over=True, ms=e["ms"], value=e.get("value"), items=e["items"])
                steps[i]["detail"] = {**steps[i].get("detail", {}), **{k: e[k] for k in ("lines", "seen", "texts", "spans", "own", "head", "vars", "caught") if e.get(k)}}
                rise(i)
            elif e["t"] == "wire":
                steps[i].setdefault("detail", {}).setdefault("wire", []).append({k: e[k] for k in ("line", "out", "back", "sent", "got")})
            elif e["t"] == "net":
                places.append(e)
        for e in run.errors:
            if e["raised"] is None:                                # outside the project's functions
                self._fact("raised", None, e["statement"] or e["exception"], e["exception"], e["code"] or 0)
        ended = {i: n for n, e in enumerate(run.errors, 1) for i in e["crossed"]}
        who = {}
        for i, s in steps.items():
            at = self.store.lines.get((s["file"], s["line"])) or self._unknown(s["file"], run.names.get(i, s["name"]))
            who[i], via = at, s["via"] or {}
            detail = {**s.get("detail", {}), **({"from_line": s["from_line"]} if s.get("from_line") is not None else {})}
            db.execute("INSERT INTO call VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                       (self.id, i, s["parent"], at[1], no[i], via.get("package"), via.get("name"), int(s["at"] * 1000), int(s["ms"] * 1000) if "ms" in s else None, s.get("items") or None,
                        self._text(json.dumps(s["args"], ensure_ascii=False)), self._text(s.get("value")) if i not in ended else None, ended.get(i), self._text(json.dumps(detail, ensure_ascii=False)) if detail else None))
            self._shapes("input", run.shapes.get((i, "input"), []), at)
            self._shapes("output", run.shapes.get((i, "output"), []), at)
            self._fact("call", who[s["parent"]] if s["parent"] is not None else None, type=via.get("package") or "" if s["parent"] is not None else "", callee=at[0])
        for n, e in enumerate(run.errors, 1):
            db.execute("INSERT INTO error VALUES (?,?,?,?,?,?,?,?,?,?)", (self.id, n, e["exception"], e["code"], self.run.mask(e["message"]), e["statement"], e["raised"], e["caught"], int(e["escaped"] and e["caught"] is None), e.get("line") or None))
            for kind, step in (("raised", e["raised"]), ("caught", e["caught"])):
                if step is not None and not (kind == "raised" and e["raised"] == e["caught"]):      # an error handled where it happens is not given to the caller
                    self._fact(kind, who[step], e["statement"] or e["exception"], e["exception"], e["code"] or 0)
        for e in places:
            host, port = _address(e["host"], e["port"])
            db.execute("INSERT INTO external_call(run_id, step, line_offset, host, port) VALUES (?,?,?,?,?) ON CONFLICT DO UPDATE SET times = times + 1", (self.id, e["id"], max(0, e["line"] - steps[e["id"]]["line"]), host, port))
            key = "external", who[e["id"]][0], 0
            have = self.known[key] if key in self.known else self.known.setdefault(key, self._known_places(key[1]))
            if (host, port) in have or len(have) < 50:
                have.add((host, port))
                self._fact("external", who[e["id"]], host, number=port)

    def _known_places(self, function: int) -> set:
        return set(self.db.execute("SELECT place, number FROM fact WHERE function_id = ? AND kind = 'external'", (function,)))

    def _unknown(self, file: str, name: str) -> tuple[int, int]:
        """A function whose line is not where it was read: the file changed since."""
        r = self.db.execute("SELECT f.id, v.id FROM function f JOIN function_version v ON v.function_id = f.id AND v.is_current = 1 WHERE f.file = ? AND f.qualname = ? ORDER BY f.nth", (file, name)).fetchone()
        return r or Store._function(self.db, file, name, 1, "unknown", self.run.started)

    def _learned(self) -> None:
        for (function, route, kind, place, type, number, callee), version in self.facts.items():
            i = self.db.execute("""INSERT INTO fact(function_id, route_id, version_id, kind, place, type, number, callee_id, first_seen_at, last_seen_at, first_run_id) VALUES (?,?,?,?,?,?,?,?,?,?,?)
                                   ON CONFLICT DO UPDATE SET run_count = run_count + 1, version_id = excluded.version_id, last_seen_at = max(last_seen_at, excluded.last_seen_at) RETURNING id""",
                                (function, route, version, kind, place, type, number, callee, self.run.started, self.run.started, self.id)).fetchone()[0]
            if function:
                self.db.execute("INSERT INTO route_fact VALUES (?, ?) ON CONFLICT DO NOTHING", (self.route, i))


def _json(body: bytes) -> tuple | None:
    try:
        return (json.loads(body),)
    except (ValueError, RecursionError):
        return None
