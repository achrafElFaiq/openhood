"""What the page asks: the saved runs, the overview, what is known of a function. Each question opens the file for itself, read only,
and sees it as it was when the question began: runs are saved meanwhile."""

from __future__ import annotations

import contextlib
import functools
import json
import sqlite3
import threading
from collections import Counter

from .source import places


def _at_one_moment(question):
    """All that this question reads comes from the same moment of the file."""
    @functools.wraps(question)
    def ask(self, *args, **kwargs):
        if self.thread:
            self.first_try.wait(30)                              # the page can ask before the file is ready
        if not self.file.exists():
            return question(self, *args, **kwargs)
        patience = 5 if self.db else 1                           # seconds; the writer could not open it either
        try:
            with contextlib.closing(sqlite3.connect(f"{self.file.as_uri()}?mode=ro", uri=True, timeout=patience, isolation_level=None)) as db:
                db.row_factory = sqlite3.Row
                db.execute("BEGIN")
                _open.db = db
                return question(self, *args, **kwargs)
        except sqlite3.DatabaseError as e:                       # damaged, or held by another program: an empty answer, and why
            _open.db, _open.problem = None, f"{type(e).__name__}: {e}"
            return question(self, *args, **kwargs)
        finally:
            _open.db = _open.problem = None
    return ask


_open = threading.local()                                        # the file, for the question this thread answers


class Reading:
    """The questions of the page. `file`, `problem`, `lost` and `source` are kept by the Store."""

    def _ready(self) -> bool:
        return getattr(_open, "db", None) is not None

    def _why(self) -> str | None:
        """Why runs are missing."""
        return self.problem or getattr(_open, "problem", None)

    def _read(self, sql: str, args=()) -> list[dict]:
        return [dict(r) for r in _open.db.execute(sql, args)] if self._ready() else []

    @_at_one_moment
    def list(self, before: int = 0, after: int = 0, only: str = "", route: int = 0) -> dict:
        """100 runs, the last ended first: the last ones, or those just before the run `before`, or those just after `after`.
        `last`: the `after` to ask next, to miss none."""
        if not self._ready():
            return {"runs": [], "more": False, "last": 0, "total": 0, "routes": [], "file": str(self.file), "failed": self._why(), "lost": self.lost}
        where = ["r.id > :after", "(:before = 0 OR r.id < :before)", "(:route = 0 OR r.route_id = :route)"]
        where += {"new": ["EXISTS (SELECT 1 FROM fact f WHERE f.first_run_id = r.id AND NOT f.declared)"],
                  "errors": ["(r.status >= 400 OR EXISTS (SELECT 1 FROM error e WHERE e.run_id = r.id))"],
                  "external": ["EXISTS (SELECT 1 FROM external_call x WHERE x.run_id = r.id)"]}.get(only, [])
        found = [r["id"] for r in self._read(f"SELECT r.id FROM run r WHERE {' AND '.join(where)} ORDER BY r.id {'' if after else 'DESC'} LIMIT 101",
                                             {"before": before, "after": after, "route": route})]
        more, found = len(found) > 100, found[:100]
        last = found[-1] if after and more else self._read("SELECT ifnull(max(id), 0) AS id FROM run")[0]["id"]
        runs = self._read(f"""SELECT r.id, r.source, t.method, t.path AS route, r.path, r.started_at, r.duration_us, r.status,
                              r.stopped, r.traced, r.output_type, r.output_size, r.input_label, r.output_label,
              substr(i.body, 1, 2000) AS input, substr(o.body, 1, 2000) AS output, (SELECT count(*) FROM call c
              WHERE c.run_id = r.id) AS calls,
              (SELECT json_group_array(json_object('exception', e.exception, 'code', e.code, 'caught',
              e.caught_step IS NOT NULL, 'function', fn.qualname)) FROM error e
                 LEFT JOIN call c ON c.run_id = e.run_id AND c.step = e.raised_step
                 LEFT JOIN function_version v ON v.id = c.version_id LEFT JOIN function fn ON fn.id = v.function_id
                 WHERE e.run_id = r.id) AS errors,
              (SELECT json_group_array(json_object('host', h, 'port', p, 'count', n)) FROM
              (SELECT x.host AS h, x.port AS p, sum(x.times) AS n FROM external_call x WHERE x.run_id = r.id GROUP BY 1, 2
              ORDER BY 3 DESC, min(x.step), min(x.line_offset))) AS external,
              (SELECT json_group_object(k, n) FROM (SELECT f.kind AS k,
              count(DISTINCT CASE WHEN f.kind IN ('input', 'output') THEN coalesce(f.function_id, -f.route_id) ELSE f.id END) AS n
              FROM fact f WHERE f.first_run_id = r.id AND NOT f.declared GROUP BY 1)) AS new
            FROM run r JOIN route t ON t.id = r.route_id LEFT JOIN payload i ON i.id = r.input_id
            LEFT JOIN payload o ON o.id = r.output_id
            WHERE r.id IN ({', '.join(map(str, found))}) ORDER BY r.id DESC""")
        for r in runs:
            r.update({k: json.loads(r[k]) for k in ("errors", "external", "new")})
        return {"runs": runs, "more": more, "last": last, "total": self._read("SELECT count(*) AS n FROM run")[0]["n"], "file": str(self.file),
                "failed": self._why(), "lost": self.lost,
                "routes": self._read("SELECT t.id, t.method, t.path, count(*) AS runs FROM route t JOIN run r ON r.route_id = t.id GROUP BY t.id ORDER BY t.path, t.method")}

    @_at_one_moment
    def one(self, rid: int) -> dict | None:
        run = self._read("""SELECT r.*, t.method, t.path AS route, i.body AS input, o.body AS output FROM run r
                              JOIN route t ON t.id = r.route_id
                            LEFT JOIN payload i ON i.id = r.input_id LEFT JOIN payload o ON o.id = r.output_id
                            WHERE r.id = ?""", (rid,))
        if not run:
            return None
        run[0]["given"] = _parts(run[0]["input"])
        calls = self._read("""SELECT c.step, c.parent_step, c.order_no, v.function_id, fn.file, fn.qualname, fn.nth, v.is_current,
                              c.via_package, c.via_name, c.start_us, c.duration_us, c.items, i.body AS input, o.body AS output,
                              c.error_no, d.body AS detail
                              FROM call c JOIN function_version v ON v.id = c.version_id JOIN function fn ON fn.id = v.function_id
                              JOIN payload i ON i.id = c.input_id LEFT JOIN payload o ON o.id = c.output_id
                              LEFT JOIN payload d ON d.id = c.detail_id WHERE c.run_id = ? ORDER BY c.step""", (rid,))
        now = self._now()
        for c in calls:
            at = now[c.pop("function_id")]
            c.pop("nth")
            c["input"], c["line"], c["detail"] = json.loads(c["input"]), at[0] if at else 0, json.loads(c["detail"]) if c["detail"] else {}
        return {"run": run[0], "calls": calls, "errors": self._read("SELECT * FROM error WHERE run_id = ? ORDER BY no", (rid,)),
                "external": self._read("SELECT step, line_offset, host, port, times FROM external_call WHERE run_id = ? ORDER BY step, line_offset", (rid,)),
                "new": self._read("""SELECT f.kind, f.place, f.type, f.number, fn.file, fn.qualname, g.qualname AS callee
                              FROM fact f LEFT JOIN function fn ON fn.id = f.function_id
                                     LEFT JOIN function g ON g.id = f.callee_id WHERE f.first_run_id = ? AND NOT f.declared
                                     ORDER BY f.id""", (rid,))}

    @_at_one_moment
    def overview(self) -> dict:
        """The first page: is recording working, what fails, what is new, what the app reaches outside, each route in numbers."""
        base = {"file": str(self.file), "failed": self._why(), "lost": self.lost, "total": 0, "last": None, "routes": [],
                "failing": [], "new": [], "external": [], "warnings": {}}
        if not self._ready():
            return base
        runs = self._read("""SELECT r.id, r.route_id, r.started_at, r.duration_us, r.status, r.stopped, r.dropped, r.traced,
              EXISTS (SELECT 1 FROM error e WHERE e.run_id = r.id AND e.caught_step IS NULL) AS unhandled, EXISTS (SELECT 1
              FROM external_call x WHERE x.run_id = r.id) AS outside FROM run r ORDER BY r.started_at""")
        # stopped from the page: not a failure
        bad = lambda r: (r["status"] is None and not r["stopped"]) or (r["status"] or 0) >= 400 or r["unhandled"]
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
            routes.append({**t, "runs": len(mine), "failed": sum(map(bad, mine)), "median_us": took[len(took) // 2],
                           "max_us": took[-1], "last_at": last["started_at"], "last_status": last["status"],
                           "last_failed_at": max((r["started_at"] for r in mine if bad(r)), default=None)})
        errors = self._read("""SELECT r.route_id, e.exception, e.code, count(*) AS n, max(r.started_at) AS last_at FROM error e
                              JOIN run r ON r.id = e.run_id
                               WHERE e.caught_step IS NULL GROUP BY 1, 2, 3 ORDER BY n DESC, min(e.run_id), min(e.no)""")
        failing = []
        for t in routes:
            if t["failed"]:
                failing.append({"route_id": t["id"], "method": t["method"], "path": t["path"], "failed": t["failed"],
                                "runs": t["runs"], "last_at": t["last_failed_at"],
                                "errors": [{"exception": e["exception"], "code": e["code"], "n": e["n"]} for e in errors if e["route_id"] == t["id"]],
                                "statuses": sorted(Counter("no answer" if r["status"] is None else r["status"] for r in per[t["id"]] if bad(r)).items(), key=lambda x: -x[1])})
        failing.sort(key=lambda x: -x["last_at"])
        new = self._read("""SELECT f.kind, f.place, f.type, f.number, f.first_seen_at, f.first_run_id, fn.file, fn.qualname,
                              g.qualname AS callee, coalesce(t.method, u.method) AS method, coalesce(t.path, u.path) AS route,
              coalesce(t.id, u.id) AS route_id FROM fact f LEFT JOIN function fn ON fn.id = f.function_id
              LEFT JOIN function g ON g.id = f.callee_id LEFT JOIN route t ON t.id = f.route_id
              LEFT JOIN run x ON x.id = f.first_run_id LEFT JOIN route u ON u.id = x.route_id WHERE NOT f.declared
              ORDER BY f.first_seen_at DESC, f.id DESC LIMIT 40""")
        external = self._read("""SELECT x.host, x.port, sum(x.times) AS times, count(DISTINCT x.run_id) AS runs,
                              max(r.started_at) AS last_at,
              (SELECT json_group_array(q) FROM (SELECT DISTINCT fn.qualname AS q FROM external_call y
              JOIN call c ON c.run_id = y.run_id AND c.step = y.step JOIN function_version v ON v.id = c.version_id
                 JOIN function fn ON fn.id = v.function_id WHERE y.host = x.host AND y.port = x.port)) AS functions,
              (SELECT json_group_array(json_object('id', t.id, 'method', t.method, 'path', t.path)) FROM
              (SELECT DISTINCT r2.route_id AS rid FROM external_call y JOIN run r2 ON r2.id = y.run_id
                 WHERE y.host = x.host AND y.port = x.port) JOIN route t ON t.id = rid) AS routes
            FROM external_call x JOIN run r ON r.id = x.run_id GROUP BY x.host, x.port
            ORDER BY times DESC, min(x.run_id), min(x.step), min(x.line_offset)""")
        for x in external:
            x["functions"], x["routes"] = json.loads(x["functions"]), json.loads(x["routes"])
        warn = {"dropped": [r["id"] for r in runs if r["dropped"]], "untraced": [r["id"] for r in runs if not r["traced"]]}
        took = sorted(r["duration_us"] for r in runs)
        # one per run, for the charts
        points = [[r["id"], r["route_id"], r["started_at"], r["duration_us"], int(bad(r)), r["status"]] for r in runs[-3000:]]
        return {**base, "total": len(runs), "last": runs[-1]["started_at"] if runs else None,
                "last_status": runs[-1]["status"] if runs else None, "failed_total": sum(map(bad, runs)),
                "median_us": took[len(took) // 2] if took else None, "max_us": took[-1] if took else None, "points": points,
                "routes": routes, "failing": failing, "new": new, "external": external, "warnings": warn}

    def _now(self) -> dict:
        """function -> (line, mark) in the code now; None when it is no longer there; (0, None) when its file cannot be read."""
        named, marks, now = {}, {}, {}
        for r in self._read("SELECT id, file, qualname, nth FROM function"):
            named.setdefault((r["file"], r["qualname"]), []).append((r["id"], r["nth"]))
        for r in self._read("SELECT function_id, code_hash FROM function_version"):
            marks.setdefault(r["function_id"], set()).add((r["function_id"], r["code_hash"]))
        for (file, name), before in named.items():
            found = self.source.find(file, name)
            if found is None:
                now.update({i: (0, None) for i, _ in before})
                continue
            place = places(before, set().union(*(marks.get(i, set()) for i, _ in before)), {nth: mark for nth, (_, mark) in found.items()})
            now.update({i: found.get(place.get(i)) for i, _ in before})
        return now

    def _calls(self, mine: str = "", n: dict | None = None) -> tuple:
        """(every function, its place and mark in the code now, the calls between those still in the code).
        A call is `old` when its caller was changed since it made it."""
        functions = self._read("SELECT id, file, qualname FROM function")
        now = self._now()
        calls = self._read(f"""SELECT f.id, f.function_id AS a, f.route_id AS route, f.callee_id AS b, f.type AS via FROM fact f
                               WHERE f.kind = 'call' {mine} ORDER BY f.id""", n or {})
        calls = [c for c in calls if now[c["b"]] and (c["a"] is None or now[c["a"]])]
        made_by = {}                                               # a call -> the marks of the callers that made it
        for r in self._read("SELECT m.fact_id, v.code_hash, v.is_current FROM call_version m JOIN function_version v ON v.id = m.version_id"):
            made_by.setdefault(r["fact_id"], set()).add(None if r["code_hash"] == "unknown" and r["is_current"] else r["code_hash"])
        for c in calls:
            marks, mark = made_by.get(c.pop("id")), now[c["a"]][1] if c["a"] else None
            c["old"] = int(bool(marks) and mark is not None and mark not in marks and None not in marks)      # None: code never read, nothing newer is known
        return functions, now, calls

    @_at_one_moment
    def known(self, route: int = 0) -> dict:
        """What all the runs proved, for one route or all: each function once, and who called it. Built from facts, so it outlives the runs."""
        if not self._ready():
            return {"routes": [], "functions": [], "calls": []}
        n, mine = {"route": route}, _SEEN_ON_ROUTE if route else ""
        functions, now, calls = self._calls(mine, n)
        ids = {i for c in calls for i in (c["a"], c["b"]) if i}
        out = {r["id"]: {**r, "line": now[r["id"]][0], "runs": 0, "errors": [], "external": []} for r in functions if r["id"] in ids}
        for r in self._read(f"SELECT v.function_id AS f, count(DISTINCT c.run_id) AS n FROM call c JOIN function_version v ON v.id = c.version_id {'JOIN run r ON r.id = c.run_id AND r.route_id = :route' if route else ''} GROUP BY 1", n):
            if r["f"] in out:
                out[r["f"]]["runs"] = r["n"]
        for r in self._read(f"SELECT f.function_id AS f, f.kind, f.place, f.type, f.number FROM fact f WHERE f.kind IN ('raised', 'external') AND f.function_id IS NOT NULL {mine} ORDER BY f.id", n):
            if r["f"] in out:
                out[r["f"]]["external" if r["kind"] == "external" else "errors"].append({"host": r["place"], "port": r["number"]}
                        if r["kind"] == "external" else {"exception": r["type"], "code": r["number"] or None})
        return {"routes": self._read("SELECT id, method, path FROM route ORDER BY path, method"),
                "functions": list(out.values()), "calls": calls}

    @_at_one_moment
    def function(self, id: int, route: int = 0) -> dict | None:
        """One function, from the runs of one route or of all."""
        found = self._read("SELECT id, file, qualname, (SELECT max(c.items) FROM call c JOIN function_version v ON v.id = c.version_id JOIN run r ON r.id = c.run_id "
                           "WHERE v.function_id = function.id AND (:route = 0 OR r.route_id = :route)) AS items FROM function WHERE id = :id", {"id": id, "route": route})
        if not found:
            return None
        n, on = {"id": id, "route": route}, "JOIN run r ON r.id = {}.run_id AND r.route_id = :route" if route else ""
        mine = _SEEN_ON_ROUTE if route else ""
        recent = self._read("""SELECT c.run_id, c.step, t.method, t.path AS route, r.started_at + c.start_us AS at, c.duration_us,
                              i.body AS input, o.body AS output, e.exception, e.code, e.message FROM call c
                               JOIN function_version v ON v.id = c.version_id AND v.function_id = :id
                               JOIN run r ON r.id = c.run_id AND (:route = 0 OR r.route_id = :route)
                               JOIN route t ON t.id = r.route_id
                               JOIN payload i ON i.id = c.input_id LEFT JOIN payload o ON o.id = c.output_id
                               LEFT JOIN error e ON e.run_id = c.run_id AND e.no = c.error_no
                               ORDER BY c.run_id DESC, c.step DESC LIMIT 20""", n)
        for c in recent:
            c["input"] = json.loads(c["input"])
        # every call of it: how many, how long, when; the last ones one by one, for the strip
        times = self._read("""SELECT c.run_id, c.step, c.duration_us AS us, c.error_no IS NOT NULL AS raised,
                              r.started_at + c.start_us AS at FROM call c
                              JOIN function_version v ON v.id = c.version_id AND v.function_id = :id JOIN run r ON r.id = c.run_id
                              AND (:route = 0 OR r.route_id = :route)
                              ORDER BY c.run_id, c.step""", n)
        done = sorted(t["us"] for t in times if t["us"] is not None)
        stats = {"calls": len(times), "runs": len({t["run_id"] for t in times}), "raised": sum(t["raised"] for t in times),
                 "median_us": done[len(done) // 2] if done else None, "max_us": done[-1] if done else None,
                 "first_at": times[0]["at"] if times else None, "last_at": max(t["at"] for t in times) if times else None,
                 "last": [[t["run_id"], t["step"], t["us"], t["raised"]] for t in times[-60:]]}
        made = {(c["a"], c["b"]) for c in self._calls(mine, n)[2] if not c["old"]}      # as on the Map
        facts = self._read(f"""SELECT f.kind, f.place, f.type, f.number, fn.file, fn.qualname, g.qualname AS callee, f.callee_id
                              FROM fact f JOIN function fn ON fn.id = f.function_id
                                       LEFT JOIN function g ON g.id = f.callee_id WHERE f.function_id = :id {mine}
                                       ORDER BY f.id""", n)
        callers = self._read(f"""SELECT DISTINCT f.function_id AS id, fn.qualname, t.method, t.path AS route FROM fact f
                              LEFT JOIN function fn ON fn.id = f.function_id LEFT JOIN route t ON t.id = f.route_id
                                         WHERE f.kind = 'call' AND f.callee_id = :id {mine} ORDER BY f.id""", n)
        return {**found[0], "recent": recent, "stats": stats,
                "facts": [f for f in facts if f["kind"] != "call" or (id, f["callee_id"]) in made],
                "callers": [c for c in callers if (c["id"], id) in made],
                "errors": self._read(_ERRORS.format(", e.statement, max(e.message) AS message, max(h.qualname) AS handler", "f, 2, 3, 4, e.statement", "AND v.function_id = :id", on.format("e")), n),
                "external": self._read(_PLACES.format("AND v.function_id = :id", on.format("x")), n)}


# a fact `f` that a run of the route showed: about the route, or about a function while serving it
_SEEN_ON_ROUTE = "AND (f.route_id = :route OR EXISTS (SELECT 1 FROM route_fact x WHERE x.fact_id = f.id AND x.route_id = :route))"

# what the calls of a function raised, and the addresses they called: the most frequent first, then the one that came first
_ERRORS = """SELECT v.function_id AS f, e.exception, e.code, e.caught_step IS NOT NULL AS caught, max(e.escaped) AS escaped,
               count(*) AS n{0} FROM error e {3}
               JOIN call c ON c.run_id = e.run_id AND c.step = e.raised_step JOIN function_version v ON v.id = c.version_id {2}
               LEFT JOIN call k ON k.run_id = e.run_id AND k.step = e.caught_step
               LEFT JOIN function_version w ON w.id = k.version_id LEFT JOIN function h ON h.id = w.function_id
             GROUP BY {1} ORDER BY n DESC, min(e.run_id), min(e.no)"""
_PLACES = """SELECT v.function_id AS f, x.host, x.port, sum(x.times) AS count FROM external_call x {1}
               JOIN call c ON c.run_id = x.run_id AND c.step = x.step
               JOIN function_version v ON v.id = c.version_id {0} GROUP BY 1, 2, 3
             ORDER BY 4 DESC, min(x.run_id), min(x.step), min(x.line_offset)"""


def _parts(given: str | None) -> dict[str, str]:
    """What a request held: {"path": ..., "query": ..., "body": ...}, each as text. Its numbers would change in the page: 6.0 is 6 there."""
    held = json.loads(given) if given else {}
    if not isinstance(held, dict):
        return {"body": given}
    return {name: held[name] if isinstance(held[name], str) else json.dumps(held[name], ensure_ascii=False)
            for name in ("path", "query", "body") if name in held}
