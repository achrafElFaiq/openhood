"""Compares what we read from the code with the OpenAPI document FastAPI generates, field by field.

python tests/compare_openapi.py --python INTERPRETER_WITH_FASTAPI [--json OUT] [-v] [FOLDER ...]
A folder is a name in test_projects or a path; without expected.json its app is main:app. The held-out projects (even numbers 26-48)
are never run. Each app is imported in its own process, network blocked. Routes only one side has are listed apart.
"""

from __future__ import annotations

import argparse
import ast
import json
import os
import re
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROJECTS = ROOT / "test_projects"
REF = "#/components/schemas/"


# ---------------------------------------------------------------- FastAPI's side, in the other interpreter
def served(root: str, specs: list[str], missing: list[str]) -> list[dict]:
    """For every app, mounted ones included: its OpenAPI document, its routes and the class behind each schema."""
    import importlib
    import importlib.abc
    import importlib.machinery
    import inspect
    import socket
    import typing
    from unittest.mock import MagicMock

    def blocked(*a, **k):
        raise OSError("network blocked: importing the project must not connect")

    socket.socket.connect = socket.socket.connect_ex = blocked
    socket.getaddrinfo = socket.create_connection = blocked

    class StandIn(importlib.abc.MetaPathFinder, importlib.abc.Loader):
        def find_spec(self, name, path=None, target=None):
            return importlib.machinery.ModuleSpec(name, self, is_package=True) if name.split(".")[0] in missing else None

        def create_module(self, spec):
            m = MagicMock(name=spec.name)
            m.__spec__, m.__path__, m.__name__ = spec, [], spec.name
            return m

        def exec_module(self, module):
            pass

    sys.meta_path.append(StandIn())
    sys.path[0] = root                                             # not this folder

    from fastapi import FastAPI
    from fastapi._compat import get_flat_models_from_fields, get_model_name_map
    from fastapi.openapi.utils import get_fields_from_routes
    from fastapi.routing import APIRoute, APIWebSocketRoute, iter_route_contexts

    def named(x) -> str:
        x = inspect.unwrap(x) if callable(x) and not inspect.isclass(x) else x
        x = getattr(x, "func", x)
        return f"{getattr(x, '__module__', '')}.{getattr(x, '__qualname__', type(x).__qualname__)}".replace("<locals>.", "")

    def classes(m) -> list[str]:
        """The class a schema comes from; for Page[Item], Page and Item."""
        g = getattr(m, "__pydantic_generic_metadata__", None) or {}
        if not g.get("origin") and typing.get_args(m):              # list[Item]
            return [x for a in typing.get_args(m) for x in classes(a)]
        return [named(g.get("origin") or m)] * inspect.isclass(m) + [x for a in g.get("args") or () for x in classes(a)]

    out = []

    def add(app, spec, prefix):
        routes = []
        for r in iter_route_contexts(app.routes):
            o = r.original_route
            if isinstance(o, (APIRoute, APIWebSocketRoute)):
                for m in sorted(r.methods) if isinstance(o, APIRoute) else ["WEBSOCKET"]:
                    routes.append({"method": m, "path": getattr(r, "path_format", None) or r.path, "shown": isinstance(o, APIRoute) and r.include_in_schema,
                                   "handler": named(r.endpoint), "methods": sorted(r.methods or [])})
            elif isinstance(sub := getattr(o, "app", None), FastAPI):
                add(sub, spec, prefix + o.path)
        names = get_model_name_map(get_flat_models_from_fields(get_fields_from_routes(app.routes), known_models=set()))
        doc, found = app.openapi(), {n: classes(m) for m, n in names.items()}
        for n in doc.get("components", {}).get("schemas", {}):         # dataclasses and typed dicts are not in FastAPI's map
            n = n if n in found else re.sub("-(Input|Output)$", "", n)
            here = {named(x) for m in list(sys.modules.values()) if str(getattr(m, "__file__", None) or "").startswith(root)
                    for x in list(vars(m).values()) if inspect.isclass(x) and x.__module__ == m.__name__ and n in (x.__name__, re.sub(r"\W", "_", f"{m.__name__}.{x.__name__}".replace(".", "__")))}
            if n not in found and len(here) == 1:
                found[n] = sorted(here)
        out.append({"spec": spec, "prefix": prefix, "doc": doc, "routes": routes, "classes": found})

    for spec in specs:
        mod, _, attr = spec.partition(":")
        obj = importlib.import_module(mod)
        for part in attr.removesuffix("()").split("."):
            obj = getattr(obj, part)
        if attr.endswith("()"):
            obj = obj()
        while not hasattr(obj, "openapi") and hasattr(obj, "app"):     # an app wrapped in an ASGI middleware
            obj = obj.app
        add(obj, spec, "")
    return out


# ---------------------------------------------------------------- reading the document
_LIMITS = {"minimum": "ge", "exclusiveMinimum": "gt", "maximum": "le", "exclusiveMaximum": "lt", "multipleOf": "multiple_of", "pattern": "pattern",
           "minLength": "min_length", "minItems": "min_length", "minProperties": "min_length",
           "maxLength": "max_length", "maxItems": "max_length", "maxProperties": "max_length"}
_JSON = {"int": "integer", "float": "number", "str": "string", "bool": "boolean", "bytes": "string", "datetime": "string", "date": "string", "time": "string",
         "UUID": "string", "Path": "string", "list": "array", "List": "array", "set": "array", "Set": "array", "tuple": "array", "Tuple": "array",
         "Sequence": "array", "dict": "object", "Dict": "object", "Mapping": "object"}
NOTHING = object()


class Document:
    def __init__(self, real: dict):
        self.doc, self.classes = real["doc"], real["classes"]
        self.schemas = self.doc.get("components", {}).get("schemas", {})

    def plain(self, name: str) -> str:
        """A component's name in the class map: without the -Input / -Output FastAPI adds."""
        return name if name in self.classes else re.sub("-(Input|Output)$", "", name)

    def refs(self, node) -> set[str]:
        """The components named in a schema, not followed."""
        if isinstance(node, dict):
            out = {node["$ref"].removeprefix(REF)} if isinstance(node.get("$ref"), str) else set()
            return out.union(*(self.refs(v) for v in node.values()))
        return set().union(*(self.refs(v) for v in node)) if isinstance(node, list) else set()

    def project_classes(self, schema, known) -> list[str]:
        """The project classes a schema names."""
        return sorted({x for r in self.refs(schema) for x in self.classes.get(self.plain(r), []) if known(x)})

    def follow(self, schema: dict) -> dict:
        while schema and "$ref" in schema:
            schema = self.schemas.get(schema["$ref"].removeprefix(REF), {})
        for part in [self.follow(x) for x in schema.get("allOf", [])]:     # a form model next to other form fields
            schema = {**schema, "properties": {**part.get("properties", {}), **schema.get("properties", {})},
                      "required": [*part.get("required", []), *schema.get("required", [])]}
        return schema

    def variants(self, schema: dict) -> list[dict]:
        return [v for v in schema.get("anyOf", schema.get("oneOf", [schema])) if v.get("type") != "null"]

    def limits(self, schema: dict) -> dict:
        out = {}
        for v in [schema, *self.variants(schema)]:
            out |= {_LIMITS[k]: x for k, x in v.items() if k in _LIMITS}
        return out

    def kinds(self, schema: dict) -> set[str]:
        out = set()
        for v in self.variants(schema):
            v = self.follow(v)
            for k in self.variants(v):
                out |= {k["type"]} if isinstance(k.get("type"), str) else {"?"}
        return out

    def used(self, where: str, only: list[dict] | None = None) -> set[str]:
        """The components reached from what is received ('in'), answered ('out') or both, by these operations or by all."""
        todo = []
        for op in [op for ops in self.doc.get("paths", {}).values() for op in ops.values()] if only is None else only:
            todo += [op.get("requestBody"), op.get("parameters")] if where != "out" else []
            todo += [op.get("responses")] if where != "in" else []
        got, todo = set(), [r for x in todo for r in self.refs(x or {})]
        while todo:
            if (r := todo.pop()) not in got:
                got.add(r)
                todo += self.refs(self.schemas.get(r, {}))
        return got


def our_kinds(text: str) -> set[str]:
    """The JSON types of a written type, '?' when only the project or a library knows."""
    try:
        e = ast.parse(text, mode="eval").body
    except SyntaxError:
        return {"?"}

    def of(e) -> set[str]:
        if isinstance(e, ast.BinOp):
            return of(e.left) | of(e.right)
        if isinstance(e, ast.Constant) and e.value is None:
            return set()
        if isinstance(e, ast.Subscript):
            n = ast.unparse(e.value).rsplit(".", 1)[-1]
            if n in ("Optional", "Union"):
                return set().union(*(of(x) for x in (e.slice.elts if isinstance(e.slice, ast.Tuple) else [e.slice])))
            return {_JSON.get(n, "?")}
        return {_JSON.get(ast.unparse(e).rsplit(".", 1)[-1], "?")}
    return of(e) or {"?"}


def same_default(ours: str | None, real) -> bool:
    if ours is None or real is None or real is NOTHING:            # a None default is not stated on our side
        return ours is None and (real is None or real is NOTHING)
    try:
        v = ast.literal_eval(ours)
    except (ValueError, SyntaxError):
        v = ours
    if isinstance(v, (set, tuple)):
        v = list(v)
    return v == real or str(v) == str(real) or ours == real


# ---------------------------------------------------------------- the comparison
class Report:
    def __init__(self):
        self.rows, self.apart, self.done = [], [], []

    def check(self, field: str, at: str, real, ours, ok: bool | None = None, said: bool | None = None) -> bool:
        """said: one side states something, so agreeing is not only "nothing on both sides"."""
        ok = real == ours if ok is None else ok
        self.rows.append({"field": field, "at": at, "ok": ok, "said": bool(real or ours) if said is None else said, "fastapi": repr(real), "ours": repr(ours)})
        return ok

    def names(self, field: str, at: str, real, ours) -> set:
        """Two sets of names; returns the common ones."""
        real, ours = set(real), set(ours)
        self.check(field, at, f"only FastAPI: {sorted(real - ours)}" if real - ours else "", f"only ours: {sorted(ours - real)}" if ours - real else "", real == ours, bool(real | ours))
        return real & ours


def compare_field(rep: Report, d: Document, what: str, at: str, schema: dict, f: dict) -> None:
    """One parameter, body field or model attribute."""
    rep.check(f"{what}: default", at, schema.get("default"), f["default"], same_default(f["default"], schema.get("default", NOTHING)),
              f["default"] is not None or schema.get("default") is not None)
    real, ours = d.limits(schema), {k: v for k, v in f["limits"].items() if k not in ("max_digits", "decimal_places")}
    if "Decimal" in f["type"]:                                     # pydantic turns a Decimal into a number or a patterned string
        real.pop("pattern", None)
    if "$ref" in schema:
        real = ours
    rep.check(f"{what}: limits", at, real, ours)
    if "$ref" not in schema:
        rep.check(f"{what}: description", at, schema.get("description") or "", str(f["description"] or ""))
    a, b = d.kinds(schema), our_kinds(f["type"])
    if "?" not in a | b:
        rep.check(f"{what}: kind of type", at, sorted(a), f["type"], a == b)


def compare_operation(rep: Report, d: Document, at: str, op: dict, o: dict, models: dict, methods: list[str], known) -> None:
    rep.check("tags", at, [str(t) for t in op.get("tags", [])], o["tags"])
    rep.check("summary", at, op.get("summary"), o["summary"])
    rep.check("description", at, op.get("description", ""), o["description"])
    real, ours = op.get("operationId"), o["operation_id"]          # with several methods FastAPI takes any of them for all
    rep.check("operationId", at, real, ours, real == ours or len(methods) > 1 and real in {re.sub("_[a-z]+$", f"_{m.lower()}", ours or "") for m in methods})
    rep.check("deprecated", at, bool(op.get("deprecated")), o["deprecated"])

    # parameters
    real, ours = {(p["in"], p["name"]): p for p in op.get("parameters", [])}, {(p["in"], p["name"]): p for p in o["parameters"]}
    for key in sorted(rep.names("parameters: set", at, real, ours)):
        p, f, here = real[key], ours[key], f"{at} {key[0]} {key[1]}"
        rep.check("parameters: required", here, p.get("required", False), f["required"])
        rep.check("parameters: deprecated", here, bool(p.get("deprecated")), f["deprecated"])
        schema = p["schema"] | ({"description": p["description"]} if "description" in p else {})
        compare_field(rep, d, "parameters", here, schema, f)

    # body
    real, ours = op.get("requestBody"), o["body"]
    if rep.check("body: present", at, bool(real), bool(ours)) and real:
        media, content = next(iter(real["content"].items()))
        rep.check("body: media type", at, media, ours["media_type"])
        rep.check("body: required", at, real.get("required", False), ours["required"])
        schema = content.get("schema", {})
        rep.check("body: models", at, d.project_classes(schema if not any(r.startswith("Body_") for r in d.refs(schema)) else d.follow(schema), known), sorted(ours_refs(ours)))
        shape = d.follow(next(iter(d.variants(schema)), {}))
        if "properties" in shape:
            mine = ours["fields"] if ours["fields"] is not None else [f for f in models[ours["refs"][0]]["fields"] if not f.get("computed")] if ours["refs"] else []
            mine = {f["name"]: f for f in mine}
            common = rep.names("body: properties", at, shape["properties"], mine)
            rep.check("body: required properties", at, sorted(set(shape.get("required", [])) & common), sorted(n for n in common if mine[n]["required"]))
            if ours["fields"] is not None:
                for n in sorted(common):
                    compare_field(rep, d, "body fields", f"{at} body {n}", shape["properties"][n], mine[n])
        elif ours["fields"] is not None:
            rep.check("body: properties", at, schema, [f["name"] for f in ours["fields"]])
        else:
            a, b = d.kinds(schema), our_kinds(ours["type"])
            if "?" not in a | b:
                rep.check("body: kind of type", at, sorted(a), ours["type"], a == b)

    # responses
    real, ours = op.get("responses", {}), {r["status"]: r for r in o["responses"]}
    for code in sorted(rep.names("responses: status codes", at, real, ours)):
        r, f, here = real[code], ours[code], f"{at} -> {code}"
        rep.check("responses: description", here, r.get("description"), f["description"])
        content = r.get("content", {})
        rep.check("responses: media type", here, ", ".join(content), f["media_type"] or "")
        schemas = [c.get("itemSchema", c.get("schema", {})) for c in content.values()]
        if f["type"] != "HTTPValidationError" or not any(REF + "HTTPValidationError" in str(s) for s in schemas):
            rep.check("responses: models", here, sorted({x for s in schemas for x in d.project_classes(s, known)}), sorted(set(f["refs"])))
            a = set().union(*(d.kinds(s) for s in schemas)) if schemas else set()
            b = our_kinds(f["type"]) if f["type"] else set()
            if f["refs"] and "?" in b:
                b = {"object"} if "|" not in f["type"] and models[f["refs"][0]]["kind"] == "model" else {"?"}
            if schemas and "?" not in a | b:
                rep.check("responses: single or list", here, sorted(a), f["type"], a == b)
            elif bool(f["type"]) != (any(schemas) if schemas else False) and f["type"] != "Any":
                rep.check("responses: single or list", here, schemas, f["type"], False)

    # security
    merge = defaultdict(list)
    for s in op.get("security", []):
        for n, scopes in s.items():
            merge[n] += scopes
    ours = {s["name"]: s for s in o["security"]}
    for n in sorted(rep.names("security: schemes", at, merge, ours)):
        rep.check("security: scopes", f"{at} {n}", merge[n], ours[n]["scopes"])
        real, s = d.doc["components"]["securitySchemes"][n], ours[n]
        flow_name, flow = next(iter(real.get("flows", {}).items()), ("", {}))
        want = {"type": real["type"], "how": real.get("scheme") or real.get("in") or flow_name, "key": real.get("name"), "description": real.get("description"),
                "tokenUrl": flow.get("tokenUrl"), "authorizationUrl": flow.get("authorizationUrl"), "refreshUrl": flow.get("refreshUrl"),
                "openIdConnectUrl": real.get("openIdConnectUrl"), "bearerFormat": real.get("bearerFormat"), "offers": flow.get("scopes") or None}
        have = {k: s.get(k) or None for k in want}
        want = {k: v or None for k, v in want.items()}
        diff = [k for k in want if want[k] != have[k]]
        rep.check("security: scheme details", f"{at} {n}", {k: want[k] for k in diff}, {k: have[k] for k in diff}, not diff)


def ours_refs(body: dict) -> set[str]:
    return {r for f in body["fields"] for r in f["refs"]} if body["fields"] is not None else set(body["refs"])


def compare_models(rep: Report, d: Document, project: str, models: dict, known, wanted: set[str], compared: list[dict]) -> None:
    inward, outward, met, reached = d.used("in"), d.used("out"), set(), d.used("both", compared)
    for name, schema in d.schemas.items():
        if name not in reached:                                    # behind a route that only FastAPI has
            continue
        origin = d.classes.get(d.plain(name), [None])[0]
        if origin is None or not known(origin):                    # Body_..., HTTPValidationError, a library's model
            continue
        at = f"{project} schema {name}"
        if not rep.check("models: present", at, True, origin in models):
            continue
        met.add(origin)
        m = models[origin]
        rep.check("models: docstring", at, schema.get("description", ""), m["doc"])
        if "enum" in schema or "const" in schema:
            rep.check("models: enum values", at, schema.get("enum", [schema.get("const")]), m.get("values"))
            continue
        out = name.endswith("-Output") and name not in d.classes or name in outward and name not in inward
        mine = {f["out_name" if out else "name"]: f for f in m["fields"] if not (f.get("hidden_out") if out else f.get("computed"))}
        mode = "answered" if out else "received"
        common = rep.names(f"models: properties ({mode})", at, schema.get("properties", {}), mine)
        real = set(schema.get("required", []))
        rep.check(f"models: required ({mode})", at, f"only FastAPI: {sorted(real & common - {n for n in common if mine[n]['required']})}",
                  f"only ours: {sorted({n for n in common if mine[n]['required']} - real)}", real & common == {n for n in common if mine[n]["required"]},
                  bool(common))
        for n in sorted(common):
            compare_field(rep, d, "models", f"{at}.{n}", schema["properties"][n], mine[n])
    for x in sorted(wanted - met):
        rep.check("models: present", f"{project} schema {x}", False, True)


def compare(folder: Path, python: str, rep: Report) -> None:
    from openhood.frameworks.fastapi import routes
    from openhood.analysis.model import build

    e = {"apps": ["main:app"], "env": {}, "not_installed": []}
    if (folder / "expected.json").exists():
        e = json.loads((folder / "expected.json").read_text())
    if not e["apps"]:
        rep.done.append(f"{folder.name}: no app")
        return
    env = {"PATH": os.environ.get("PATH", ""), "HOME": os.environ.get("HOME", ""), "PYTHONDONTWRITEBYTECODE": "1", **e["env"]}
    p = subprocess.run([python, __file__, "--served", str(folder), json.dumps(e["apps"]), json.dumps(e["not_installed"])],
                       cwd=folder, env=env, capture_output=True, text=True, timeout=120)
    if p.returncode:
        rep.apart.append(f"{folder.name}: FastAPI gave no document: " + (p.stderr.strip().splitlines() or ["?"])[-1])
        return
    reals = json.loads(p.stdout.strip().splitlines()[-1])
    model = build(folder)
    a = routes(folder, model)
    project, models, handlers = folder.name, a["models"], {f["module"] for f in model["files"]}

    def known(cls: str) -> bool:
        return any(cls.startswith(m + ".") for m in handlers)

    def key(method: str, path: str) -> tuple[str, str]:
        return method, re.sub(r"{(\w+):\w+}", r"{\1}", path)

    left = {i: r for i, r in enumerate(a["routes"])}
    for real in reals:
        d, want = Document(real), {key(r["method"], real["prefix"] + r["path"]): r for r in real["routes"]}
        # our app: the one with most of these routes and handlers
        votes = Counter(r["app"] for r in left.values() for k in [key(r["method"], r["full_path"])]
                        if k in want or key(r["method"], real["prefix"] + r["full_path"]) in want)
        for r in left.values():
            k = key(r["method"], r["full_path"])
            votes[r["app"]] += 2 * any(x["handler"] == r["handler"] and k[1].endswith(x["path"]) for x in real["routes"])
        votes.pop(None, None)
        apps = [o["id"] for o in a["routers"] if o["kind"] == "app"]
        app = max(votes or apps, key=lambda x: (votes[x], x.endswith(real["spec"])), default=None)
        about = next((o["about"] for o in a["routers"] if o["id"] == app), None)
        where = f"{project} [{real['spec']}{' ' + real['prefix'] if real['prefix'] else ''}]"
        if about is None:
            rep.apart.append(f"{where}: no app on our side serves one of its {len(want)} routes")
            continue
        info = d.doc["info"]
        for k in ("title", "version", "description", "summary"):
            rep.check(f"app: {k}", where, info.get(k), about.get(k))
        reached, compared = set(), []
        mine: dict[tuple, list[int]] = defaultdict(list)
        for i, r in left.items():
            if r["app"] == app:
                k = key(r["method"], r["full_path"])
                mine[k if k in want else key(r["method"], real["prefix"] + r["full_path"])].append(i)
        for k in sorted(want):
            w = want[k]
            if not mine.get(k):
                rep.apart.append(f"{where}: {k[0]} {k[1]} only in FastAPI")
                continue
            found = [left.pop(i) for i in mine.pop(k)]
            r = next((r for r in found if r["handler"] == w["handler"]), found[-1])
            at = f"{project} {k[0]} {k[1]} ({r['file']}:{r['line']})"
            rep.check("include_in_schema", at, w["shown"], r["docs"]["in_schema"])
            if w["shown"] and r["docs"]["in_schema"]:
                compared.append(d.doc["paths"][w["path"]][w["method"].lower()])
                compare_operation(rep, d, at, compared[-1], r["docs"], models, w["methods"], known)
                todo = [x for f in r["docs"]["parameters"] + r["docs"]["responses"] for x in f["refs"]] + list(ours_refs(r["docs"]["body"]) if r["docs"]["body"] else [])
                while todo:
                    if (x := todo.pop()) not in reached:
                        reached.add(x)
                        todo += [y for f in models[x]["fields"] for y in f["refs"]]
        compare_models(rep, d, project, models, known, reached, compared)
    for r in left.values():
        rep.apart.append(f"{project}: {r['method']} {r['full_path']} ({r['file']}:{r['line']}) only on our side, app {r['app']}")
    rep.done.append(f"{project}: {sum(len(r['routes']) for r in reals)} routes in FastAPI")


def main() -> None:
    if sys.argv[1:2] == ["--served"]:
        print("\n" + json.dumps(served(sys.argv[2], json.loads(sys.argv[3]), json.loads(sys.argv[4])), default=str))
        return
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--python", default=sys.executable, help="interpreter that has FastAPI")
    p.add_argument("--openhood", default=str(ROOT), help="folder that holds the openhood package")
    p.add_argument("--json", type=Path, help="write every check here")
    p.add_argument("-v", action="store_true", help="print every difference")
    p.add_argument("folders", nargs="*")
    o = p.parse_args()
    sys.path.insert(0, o.openhood)
    folders = [PROJECTS / f if (PROJECTS / f).is_dir() else Path(f).resolve() for f in o.folders] or sorted(x.parent for x in PROJECTS.glob("*/expected.json"))
    held = [f for f in folders if f.parent == PROJECTS and (n := int(f.name[:2])) % 2 == 0 and 26 <= n <= 48]
    rep = Report()
    for f in folders:
        if f not in held:
            compare(f, o.python, rep)
    total, good, said = (Counter(r["field"] for r in rep.rows if t(r)) for t in (lambda r: True, lambda r: r["ok"], lambda r: r["said"]))
    print("\n".join(rep.done), f"\n{len(held)} held-out projects skipped\n")
    print(f"{'field':34} {'same':>5} / {'all':5} {'not empty':>9}  different")
    for k in total:
        print(f"{k:34} {good[k]:5} / {total[k]:<5} {said[k]:9}  {'' if good[k] == total[k] else total[k] - good[k]}")
    print(f"{'all':34} {sum(good.values()):5} / {sum(total.values())}")
    if rep.apart:
        print("\nnot compared:", *rep.apart, sep="\n  ")
    if o.v:
        for r in rep.rows:
            if not r["ok"]:
                print(f"\n{r['field']}  {r['at']}\n   fastapi {r['fastapi']}\n   ours    {r['ours']}")
    if o.json:
        o.json.write_text(json.dumps({"checks": rep.rows, "apart": rep.apart}, indent=1))


if __name__ == "__main__":
    main()
