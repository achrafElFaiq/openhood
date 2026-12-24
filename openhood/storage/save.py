"""Writes one run: its request, its calls, its errors, and what it taught."""

from __future__ import annotations

import hashlib
import json
import re
from urllib.parse import parse_qsl

from ..recording.details.describe_value import learn, shape
from ..recording.details.hide_secrets import MASK, hide, hide_data, is_secret_name
from .kind_of_data import received, returned

FACTS = 300                                                      # facts of one kind about one thing


def _address(host: str, port) -> tuple[str, int]:
    """Without what changes at each call: the random part of a name, a port given by the system."""
    host = host.lower().rstrip(".")
    if not re.fullmatch(r"[\d.]+|[0-9a-f:]+|/.*", host):
        host = ".".join("*" if len(x) >= 8 and sum(c.isdigit() for c in x) >= 3 else x for x in host.split("."))
    return host, port or 0


class Save:
    """One run, in one transaction."""

    def __init__(self, store, db, run):
        self.store, self.db, self.run, self.texts = store, db, run, {}
        # (function, route, kind, place, type, number, callee) -> version
        self.facts: dict[tuple, int | None] = {}
        method, path = run.served
        db.execute("INSERT INTO route(method, path) VALUES (?, ?) ON CONFLICT DO NOTHING", (method, path))
        self.route = db.execute("SELECT id FROM route WHERE method = ? AND path = ?", (method, path)).fetchone()[0]
        self._request()
        self._calls()
        self._learned()
        store._judge(db, "f.first_run_id = ?", (self.id,))

    def _text(self, body: str | None) -> int | None:
        if body is None:
            return None
        body = self.run.secrets.mask(body)
        if body not in self.texts:
            h = hashlib.sha256(body.encode("utf-8", "replace")).digest()
            self.db.execute("INSERT INTO payload(sha256, body) VALUES (?, ?) ON CONFLICT DO NOTHING",
                            (h, body.encode("utf-8", "replace").decode()))
            self.texts[body] = self.db.execute("SELECT id FROM payload WHERE sha256 = ?", (h,)).fetchone()[0]
        return self.texts[body]

    def _json(self, data) -> int | None:
        """Masked first: in JSON, a secret with a quote in it is not written as it is."""
        return self._text(json.dumps(self.run.secrets.mask_data(data), ensure_ascii=False))

    def _known(self, kind: str, function: int | None = None, number: int = 0) -> set:
        who, i = ("function_id", function) if function else ("route_id", self.route)
        return set(self.db.execute(f"SELECT place, type FROM fact WHERE {who} = ? AND kind = ? AND number = ?",
                                   (i, kind, number)))

    def _fact(self, kind: str, at: tuple | None = None, place: str = "", type: str = "", number: int = 0,
              callee: int | None = None) -> None:
        self.facts[at[0] if at else None, None if at else self.route, kind, place, type, number, callee] = at[1] if at else None

    def _shapes(self, kind: str, seen: list, at: tuple | None = None, number: int = 0) -> None:
        if not seen:
            return
        key = kind, at and at[0], number
        have = self.known[key] if key in self.known else self.known.setdefault(key, self._known(*key))
        for s in seen:
            for place, type in learn(have, self._without_secret_names(s)):
                if (place, type) in have or len(have) < FACTS:
                    have.add((place, type))
                    self._fact(kind, at, place, type, number)

    def _without_secret_names(self, seen: tuple[set, dict]) -> tuple[set, dict]:
        """The names of the fields come from the data: a secret can be one, in {api_key: ...}."""
        mask = self.run.secrets.mask
        if not self.run.secrets.values:
            return seen
        facts, names = seen
        return {(mask(place), type) for place, type in facts}, {mask(place): {mask(name) for name in all_names} for place, all_names in names.items()}

    def _request(self) -> None:
        run, self.known = self.run, {}
        run.secrets.add_exchange(run.request, run.answer)
        given, seen, sent = {}, [], None
        if params := run.request.get("params"):                    # the values in the address
            given["path"] = {k: MASK if is_secret_name(k) else hide(v) for k, v in params.items()}
        query = parse_qsl(run.request["query"], keep_blank_values=True)
        if query:
            given["query"] = {k: MASK if is_secret_name(k) else hide(v) for k, v in query}
            seen.append(shape(dict(query), "query"))
        body, kind = run.request["body"], run.request["type"]
        if body:
            data = sent = _json(body) if "json" in kind or not kind else None
            if data is not None:
                given["body"] = hide_data(data[0])
                seen.append(shape(data[0], "body"))
            elif "x-www-form-urlencoded" in kind and run.request["size"] == len(body):
                form = dict(parse_qsl(body.decode("utf-8", "replace"), keep_blank_values=True))
                given["body"] = {k: MASK if is_secret_name(k) else hide(v) for k, v in form.items()}
                seen.append(shape(form, "body"))
            else:
                given["body"] = f"<{run.request['size']:,} bytes, {kind or 'no content type'}>"
                seen.append(({("body", kind.split(";")[0] or "bytes")}, {}))
        kind, body, status = run.answer["type"], run.answer["body"], run.answer["status"]
        data = _json(body) if "json" in kind and run.answer["size"] == len(body) else None
        if data is not None:
            output = json.dumps(run.secrets.mask_data(hide_data(data[0])), ensure_ascii=False)
        elif body and any(x in kind for x in ("json", "text", "xml", "yaml")):
            output = hide(body.decode("utf-8", "replace"))
        else:
            output = f"<{run.answer['size']:,} bytes, {kind or 'no content type'}>" if run.answer["size"] else None
        # FastAPI's answer to a wrong input
        refused = status == 422 and data is not None and isinstance(data[0], dict) and isinstance(data[0].get("detail"), list)
        labels = received(run.about, run.request, sent, refused), returned(run.about, run.answer, data, refused, self._returned())
        self.id = self.db.execute("INSERT INTO run(route_id, source, path, started_at, duration_us, status, stopped, traced, input_id, output_id, output_type, output_size, dropped, input_label, output_label) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                                  (self.route, run.source, run.secrets.mask(hide(run.request["path"])), run.started, int(run.took * 1000), status,
                                   run.stopped, run.traced,
                                   self._json(given) if given else None, self._text(output),
                                   kind or None, run.answer["size"], run.dropped, *labels)).lastrowid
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
                self._shapes("output", [shape(data[0], "response") if data is not None
                                        else ({("response", kind.split(";")[0] or "empty")}, {})], number=status)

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
        # as in the page: one more than everything that had to finish before
        no, top, past = {None: 0}, {None: 0}, {None: 0}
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
                steps[i]["detail"] = {**steps[i].get("detail", {}),
                                      **{k: e[k] for k in ("lines", "seen", "texts", "spans", "own", "head", "vars", "caught")
                                         if e.get(k)}}
                rise(i)
            elif e["t"] == "wire":
                steps[i].setdefault("detail", {}).setdefault("wire",
                                                             []).append({k: e[k] for k in ("line", "out", "back", "sent", "got")})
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
                       (self.id, i, s["parent"], at[1], no[i], via.get("package"), via.get("name"), int(s["at"] * 1000),
                        int(s["ms"] * 1000) if "ms" in s else None, s.get("items") or None,
                        self._json(s["args"]),
                        self._text(s.get("value")) if i not in ended else None, ended.get(i),
                        self._json(detail) if detail else None))
            self._shapes("input", run.shapes.get((i, "input"), []), at)
            self._shapes("output", run.shapes.get((i, "output"), []), at)
            self._fact("call", who[s["parent"]] if s["parent"] is not None else None,
                       type=via.get("package") or "" if s["parent"] is not None else "", callee=at[0])
        for n, e in enumerate(run.errors, 1):
            db.execute("INSERT INTO error VALUES (?,?,?,?,?,?,?,?,?,?)",
                       (self.id, n, e["exception"], e["code"], self.run.secrets.mask(e["message"]), e["statement"], e["raised"],
                        e["caught"], int(e["escaped"] and e["caught"] is None), e.get("line") or None))
            for kind, step in (("raised", e["raised"]), ("caught", e["caught"])):
                # an error handled where it happens is not given to the caller
                if step is not None and not (kind == "raised" and e["raised"] == e["caught"]):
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
        return r or self.store._function(self.db, file, name, 1, "unknown", self.run.started)

    def _learned(self) -> None:
        for (function, route, kind, place, type, number, callee), version in self.facts.items():
            i = self.db.execute("""INSERT INTO fact(function_id, route_id, version_id, kind, place, type, number, callee_id,
                              first_seen_at, last_seen_at, first_run_id) VALUES (?,?,?,?,?,?,?,?,?,?,?)
                                   ON CONFLICT DO UPDATE SET run_count = run_count + 1, version_id = excluded.version_id,
                                   last_seen_at = max(last_seen_at, excluded.last_seen_at) RETURNING id""",
                                (function, route, version, kind, place, type, number, callee, self.run.started, self.run.started,
                                 self.id)).fetchone()[0]
            if function:
                self.db.execute("INSERT INTO route_fact VALUES (?, ?) ON CONFLICT DO NOTHING", (self.route, i))
            if kind == "call" and version:
                self.db.execute("INSERT INTO call_version VALUES (?, ?) ON CONFLICT DO NOTHING", (i, version))


def _json(body: bytes) -> tuple | None:
    try:
        return (json.loads(body),)
    except (ValueError, RecursionError):
        return None
