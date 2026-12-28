"""Writes fair copies of runs in the file: the runs themselves, then what they taught."""

from __future__ import annotations

import hashlib

from ..recording.details.describe_value import learn
from .database import MAX_VALUES, insert, select
from .source import places

KEEP, TOO_MANY = 10_000, 10_100                                   # runs: the oldest are deleted 100 at a time
MOST_KNOWN = {"input": 300, "output": 300, "external": 50, "refused": 50}      # facts of one kind about one thing
_IN = "IN (SELECT value FROM json_each(?))"


class Save:
    """One per opened file. Every method is called inside a transaction."""

    def __init__(self, db):
        self.db = db
        self.functions: dict[tuple, tuple[int, int]] = {}        # (file, name, which one, mark) -> its id, the id of this version
        self.routes: dict[tuple, int] = {}
        self.told: set[tuple] = set()                            # rows of `route_fact` and `call_version` that are written

    # -------------------------------------------------------------- the runs
    def save(self, copies: list[dict]) -> list[int]:
        """Their ids."""
        self._add_routes(copies)
        for copy in copies:
            copy["ids"] = [self._id_of(tuple(function), copy) for function in copy["functions"]]
        text = self._add_texts(copies)
        last = self.db.execute("SELECT coalesce(max(seq), 0) FROM sqlite_sequence WHERE name = 'run'").fetchone()[0]
        runs, calls, errors, external = [], [], [], []
        for id, copy in enumerate(copies, last + 1):
            copy["id"], run = id, copy["run"]
            runs.append((id, self.routes[tuple(copy["route"])], run["source"], run["path"], run["started_at"], run["duration_us"],
                         run["status"], run["stopped"], run["traced"], text[run["input"]], text[run["output"]], run["input_label"],
                         run["output_label"], run["output_type"], run["output_size"], run["dropped"]))
            for step, parent, function, order, package, name, start, took, items, given, output, error, detail in copy["calls"]:
                calls.append((id, step, parent, copy["ids"][function][1], order, package, name, start, took, items,
                              text[given], text[output], error, text[detail]))
            errors += [(id, *error) for error in copy["errors"]]
            external += [(id, *place) for place in copy["external"]]
        insert(self.db, "run(id, route_id, source, path, started_at, duration_us, status, stopped, traced, input_id, output_id, "
                        "input_label, output_label, output_type, output_size, dropped)", runs)
        insert(self.db, "call(run_id, step, parent_step, version_id, order_no, via_package, via_name, start_us, duration_us, items, "
                        "input_id, output_id, error_no, detail_id)", calls)
        insert(self.db, "error(run_id, no, exception, code, message, statement, raised_step, caught_step, escaped, line)", errors)
        insert(self.db, "external_call(run_id, step, line_offset, host, port, times)", external)
        self._learn(copies)
        return [copy["id"] for copy in copies]

    def _add_routes(self, copies: list[dict]) -> None:
        new = {tuple(copy["route"]) for copy in copies} - self.routes.keys()
        insert(self.db, "route(method, path)", sorted(new), "ON CONFLICT DO NOTHING")
        if new:
            self.routes = {(method, path): id for id, method, path in select(self.db, "id, method, path", "FROM route")}

    def _add_texts(self, copies: list[dict]) -> dict:
        """text -> its id. A text is written once, however many runs share it."""
        texts = {text for copy in copies for text in (copy["run"]["input"], copy["run"]["output"],
                                                      *(text for call in copy["calls"] for text in (call[9], call[10], call[12])))}
        texts.discard(None)
        mark_of = {text: hashlib.sha256(text.encode()).digest() for text in texts}
        insert(self.db, "payload(sha256, body)", [(mark, text) for text, mark in mark_of.items()], "ON CONFLICT DO NOTHING")
        ids, marks = {}, list(mark_of.values())
        for start in range(0, len(marks), MAX_VALUES):
            some = marks[start:start + MAX_VALUES]
            ids.update(select(self.db, "hex(sha256), id", f"FROM payload WHERE sha256 IN ({','.join('?' * len(some))})", *some))
        return {None: None, **{text: ids[mark.hex().upper()] for text, mark in mark_of.items()}}

    # -------------------------------------------------------------- the functions
    def add_file(self, file: str, functions: list[tuple], now: int) -> None:
        """All the functions of a file, as they are written now: [(line, name, which one, mark)]."""
        self.db.execute("UPDATE function_version SET is_current = 0 WHERE is_current = 1 AND function_id IN "
                        "(SELECT id FROM function WHERE file = ?)", (file,))
        self._keep_places(file, functions)
        self._add_functions([(file, name, nth, mark) for _, name, nth, mark in functions], now)

    def _add_functions(self, functions: list[tuple], now: int) -> None:
        """These versions are the current ones."""
        insert(self.db, "function(file, qualname, nth)", [function[:3] for function in functions], "ON CONFLICT DO NOTHING")
        files = sorted({function[0] for function in functions})
        id_of = {(file, name, nth): id for id, file, name, nth in select(
            self.db, "id, file, qualname, nth", f"FROM function WHERE file {_IN}", files)}
        insert(self.db, "function_version(function_id, code_hash, is_current, first_seen_at)",
               [(id_of[function[:3]], function[3], 1, now) for function in functions],
               "ON CONFLICT(function_id, code_hash) DO UPDATE SET is_current = 1")
        version_of = {(function, mark): id for id, function, mark in select(
            self.db, "id, function_id, code_hash", f"FROM function_version WHERE function_id {_IN}", list(id_of.values()))}
        for function in functions:
            id = id_of[function[:3]]
            self.functions[function] = id, version_of[id, function[3]]

    def _keep_places(self, file: str, functions: list[tuple]) -> None:
        """Several functions of one name: each stays itself when another is written above it, or deleted. Its code tells which one it is."""
        many = {name for _, name, nth, _ in functions if nth > 1}
        many |= {name for name, in self.db.execute("SELECT qualname FROM function WHERE file = ? AND nth > 1", (file,))}
        for name in many:
            before = self.db.execute("SELECT id, nth FROM function WHERE file = ? AND qualname = ?", (file, name)).fetchall()
            marks = set(self.db.execute("SELECT function_id, code_hash FROM function_version WHERE function_id IN "
                                        "(SELECT id FROM function WHERE file = ? AND qualname = ?)", (file, name)))
            now = {nth: mark for _, q, nth, mark in functions if q == name}
            self.db.executemany("UPDATE function SET nth = ? WHERE id = ?", [(1_000_000 + i, i) for i, _ in before])
            self.db.executemany("UPDATE function SET nth = ? WHERE id = ?", [(nth, i) for i, nth in places(before, marks, now).items()])

    def _id_of(self, function: tuple, copy: dict) -> tuple[int, int]:
        """(its id, the id of this version)."""
        if function not in self.functions:
            file, name, nth, mark = function
            found = self.db.execute("SELECT f.id, v.id FROM function f JOIN function_version v ON v.function_id = f.id "
                                    "WHERE f.file = ? AND f.qualname = ? AND CASE WHEN ?3 IS NULL THEN v.is_current ELSE v.code_hash = ?3 END "
                                    "ORDER BY f.nth", (file, name, mark)).fetchone()
            if mark is None:                                     # its file was edited since the app started: not remembered, it can change
                return found or self._add_old_version(file, name, nth, "unknown", copy["run"]["started_at"])
            self.functions[function] = found or self._add_old_version(file, name, nth, mark, copy["run"]["started_at"])
        return self.functions[function]

    def _add_old_version(self, file: str, name: str, nth: int, mark: str, now: int) -> tuple[int, int]:
        """Seen in a run that waited, or in a file edited since: the current version of this function stays the current one."""
        self.db.execute("INSERT INTO function(file, qualname, nth) VALUES (?, ?, ?) ON CONFLICT DO NOTHING", (file, name, nth))
        id, = self.db.execute("SELECT id FROM function WHERE file = ? AND qualname = ? AND nth = ?", (file, name, nth)).fetchone()
        self.db.execute("INSERT INTO function_version(function_id, code_hash, is_current, first_seen_at) SELECT ?1, ?2, NOT EXISTS "
                        "(SELECT 1 FROM function_version WHERE function_id = ?1 AND is_current), ?3 WHERE true ON CONFLICT DO NOTHING", (id, mark, now))
        version, = self.db.execute("SELECT id FROM function_version WHERE function_id = ? AND code_hash = ?", (id, mark)).fetchone()
        return id, version

    # -------------------------------------------------------------- what they taught
    def _learn(self, copies: list[dict]) -> None:
        known = self._known(copies)
        about = {}                                               # (kind, function, route, number) -> the (place, type) known about it
        for function, route, kind, place, type, number, _ in known:
            about.setdefault(_subject(kind, function, route, number), set()).add((place, type, number))
        learned: dict[tuple, dict] = {}
        for copy in copies:
            for fact, version in self._facts_of(copy, about).items():
                started = copy["run"]["started_at"]
                seen = learned.setdefault(fact, {"count": 0, "first": started, "last": started, "run": copy["id"], "routes": set(), "versions": set()})
                seen["count"] += 1
                seen["first"], seen["last"] = min(seen["first"], started), max(seen["last"], started)
                seen["routes"].add(self.routes[tuple(copy["route"])])
                seen["versions"].add(version)
                seen["version"] = version
        insert(self.db, "fact(function_id, route_id, version_id, kind, place, type, number, callee_id, run_count, first_seen_at, last_seen_at, first_run_id)",
               [(function, route, seen["version"], kind, place, type, number, callee, seen["count"], seen["first"], seen["last"], seen["run"])
                for (function, route, kind, place, type, number, callee), seen in learned.items()],
               "ON CONFLICT DO UPDATE SET run_count = run_count + excluded.run_count, version_id = excluded.version_id, "
               "last_seen_at = max(last_seen_at, excluded.last_seen_at)")
        if learned.keys() - known.keys():
            known = self._known(copies)
        self._tell("route_fact(route_id, fact_id)", {(route, known[fact]) for fact, seen in learned.items() if fact[0] for route in seen["routes"]})
        self._tell("call_version(fact_id, version_id)", {(known[fact], version) for fact, seen in learned.items() if fact[2] == "call"
                                                         for version in seen["versions"] if version})

    def _known(self, copies: list[dict]) -> dict[tuple, int]:
        """The facts about the functions and routes of these runs -> their ids."""
        functions = sorted({id for copy in copies for id, _ in copy["ids"]})
        routes = sorted({self.routes[tuple(copy["route"])] for copy in copies})
        found = select(self.db, "function_id, route_id, kind, place, type, number, callee_id, id",
                       f"FROM fact WHERE function_id {_IN} OR route_id {_IN}", functions, routes)
        return {tuple(fact): id for *fact, id in found}

    def _facts_of(self, copy: dict, about: dict) -> dict[tuple, int | None]:
        """What this run shows -> the version of the function that showed it."""
        facts, route = {}, self.routes[tuple(copy["route"])]
        for learned in copy["learned"]:
            kind, number = learned["kind"], learned["number"]
            function, version = copy["ids"][learned["function"]] if learned["function"] is not None else (None, None)
            on_route = None if function else route
            if "facts" in learned:
                have = about.setdefault(_subject(kind, function, on_route, number), set())
                seen = {(place, type) for place, type in learned["facts"]}, {place: set(names) for place, names in learned["names"]}
                found, callee = sorted(learn({(place, type) for place, type, _ in have}, seen)), None
            else:
                have = about.setdefault(_subject(kind, function, on_route, number), set())
                found = [(learned["place"], learned["type"])]
                callee = copy["ids"][learned["callee"]][0] if learned["callee"] is not None else None
            for place, type in found:
                if (place, type, number) in have or len(have) < MOST_KNOWN.get(kind, 1_000_000):
                    have.add((place, type, number))
                    facts[function, on_route, kind, place, type, number, callee] = version
        return facts

    def _tell(self, table: str, rows: set[tuple]) -> None:
        new = {(table, *row) for row in rows} - self.told
        insert(self.db, table, [row for _, *row in sorted(new)], "ON CONFLICT DO NOTHING")
        self.told |= new

    # -------------------------------------------------------------- making room
    def make_room(self) -> None:
        """Delete the oldest runs, and the texts that no other run shares. What they taught stays."""
        if not self.db.execute("SELECT 1 FROM run ORDER BY id DESC LIMIT 1 OFFSET ?", (TOO_MANY,)).fetchone():
            return
        last = self.db.execute("SELECT id FROM run ORDER BY id DESC LIMIT 1 OFFSET ?", (KEEP,)).fetchone()
        texts = [text for text, in select(self.db, "id", """FROM (
            SELECT input_id AS id FROM run WHERE id <= ?1 UNION SELECT output_id FROM run WHERE id <= ?1 UNION
            SELECT input_id FROM call WHERE run_id <= ?1 UNION SELECT output_id FROM call WHERE run_id <= ?1 UNION
            SELECT detail_id FROM call WHERE run_id <= ?1) WHERE id IS NOT NULL""", last[0])]
        self.db.execute("DELETE FROM run WHERE id <= ?", last)
        shared = " ".join(f"AND NOT EXISTS (SELECT 1 FROM {table} WHERE {column} = payload.id)" for table, column in (
            ("call", "input_id"), ("call", "output_id"), ("call", "detail_id"), ("run", "input_id"), ("run", "output_id")))
        self.db.execute(f"DELETE FROM payload WHERE id IN (SELECT value FROM json_each(?)) {shared}", (str(texts),))


def _subject(kind: str, function, route, number) -> tuple:
    """What a limit is about. An input or an output is known for each status; the others, all statuses together."""
    return kind, function, route, number if kind in ("input", "output") else None
