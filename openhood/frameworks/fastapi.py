"""FastAPI routes, read from the code: routers and apps, route decorators, include_router prefixes, dependencies.

Only what is written, at module level or inside functions such as create_app(): `x = APIRouter(prefix=...)` / `FastAPI(...)`, `@x.get("/path", ...)`, `app.include_router(r, prefix=...)`,
`app.add_api_route("/path", handler, methods=[...])`, `Depends(...)` in parameters and `dependencies=[...]`.
Constants are followed; the part of a path that cannot be read is shown as <code>.
"""

from __future__ import annotations

import ast
import tokenize
from collections import defaultdict
from pathlib import Path
from types import SimpleNamespace

from ..runs import _is_test_file
from .swagger import Unknown, reader

_CLASSES = {"fastapi.APIRouter": "router", "fastapi.routing.APIRouter": "router", "fastapi.FastAPI": "app",
            "fastapi.applications.FastAPI": "app"}
_METHODS = {"get", "post", "put", "delete", "patch", "options", "head", "trace", "api_route", "websocket"}
_DEF_NODES = (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)
_DEFS = {c.__name__ for c in _DEF_NODES}


def _lit(node: ast.AST | None):
    return node.value if isinstance(node, ast.Constant) and isinstance(node.value, str) else None


def _kw(call: ast.Call, name: str) -> ast.AST | None:
    return next((k.value for k in call.keywords if k.arg == name), None)


def routes(root: str | Path, model: dict) -> dict:
    """{routers: the routers and apps, routes}. Test files are left out: an app built for a test is not the project's."""
    root = Path(root)
    S = model["scopes"]
    mods = {f["module"]: f["file"] for f in model["files"] if not _is_test_file(f["file"])}
    bound = {sid: {b["name"]: b for b in reversed(sc["bindings"])} for sid, sc in S.items()}      # first binding of each name
    defs = {(sc["parent"], sc["name"]): sid for sid, sc in S.items() if sc["kind"] in _DEFS}

    def resolve(scope: str, expr: ast.AST, depth: int = 0) -> str | None:
        """What a name or `x.attr` refers to: 'library:<full>', a project module, or '<scope>:<name>'."""
        if depth > 12 or scope not in S:
            return None
        if isinstance(expr, ast.Attribute):
            if isinstance(expr.value, ast.Name) and expr.value.id == "self":
                sid = scope
                while sid and S[sid]["kind"] != "ClassDef":
                    sid = S[sid]["parent"]
                return f"{sid}:self.{expr.attr}" if sid else None
            base = resolve(scope, expr.value, depth + 1)
            if base and base.startswith("library:"):
                return f"{base}.{expr.attr}"
            if base in S and S[base]["kind"] == "Module":
                return resolve(base, ast.Name(id=expr.attr), depth + 1) or f"{base}:{expr.attr}"
            cls = defs.get(tuple(base.rsplit(":", 1))) if base and ":" in base else None
            if cls and S[cls]["kind"] == "ClassDef" and expr.attr in bound[cls]:
                return f"{cls}:{expr.attr}"                        # Outer.Inner, Holder.scheme
            return None
        if not isinstance(expr, ast.Name):
            return None
        sid, first = scope, True
        while sid and (expr.id not in bound[sid] or (not first and S[sid]["kind"] == "ClassDef")):
            sid, first = S[sid]["parent"], False                   # local, enclosing functions, module
        if not sid:
            return None
        b = bound[sid][expr.id]
        if "imports" not in b:
            return f"{sid}:{expr.id}"
        t = b.get("target") or ""
        if t.startswith("library:"):
            return t
        if ":" in t:
            m, n = t.rsplit(":", 1)
            return resolve(m, ast.Name(id=n), depth + 1) or t
        return t if t in S else None

    trees: dict[str, ast.Module] = {}
    for mod, file in mods.items():
        try:
            with tokenize.open(root / file) as fh:
                trees[mod] = ast.parse(fh.read())
        except (SyntaxError, OSError, UnicodeDecodeError):
            pass

    def scoped(mod: str) -> list[tuple[ast.AST, str]]:
        """Every node of a file with the function, class or module it is evaluated in."""
        at = {(s["line"], s["name"]): sid for sid, s in S.items() if s["file"] == mods[mod] and s["kind"] in _DEFS}
        out, stack = [], [(trees[mod], mod)]
        while stack:
            node, scope = stack.pop()
            out.append((node, scope))
            body = getattr(node, "body", None) if isinstance(node, _DEF_NODES) else None
            inner = at.get((node.lineno, node.name), scope) if body is not None else scope
            inside = {id(x) for x in body or []}                   # decorators, defaults and bases belong to the outside
            stack.extend((c, inner if id(c) in inside else scope) for c in ast.iter_child_nodes(node))
        return sorted(out, key=lambda x: (getattr(x[0], "lineno", 0), getattr(x[0], "col_offset", 0)))

    nodes = {mod: scoped(mod) for mod in trees}
    classes = {at: (scope, n) for mod in trees for n, scope in nodes[mod] if isinstance(n, ast.ClassDef)
               if (at := defs.get((scope, n.name)))}
    bases = {at: (scope, n.bases) for at, (scope, n) in classes.items()}

    def kind_of(scope: str, func: ast.AST, depth: int = 0) -> str | None:
        """'router' / 'app' when the called class is FastAPI's, or a project class built on it."""
        t = resolve(scope, func) or ""
        if t.startswith("library:"):
            return _CLASSES.get(t.removeprefix("library:"))
        cls = bases.get(defs.get(tuple(t.rsplit(":", 1)))) if ":" in t and depth < 5 else None
        return next((k for b in cls[1] if (k := kind_of(cls[0], b, depth + 1))), None) if cls else None

    # 1. routers and apps, wherever they are created: module level, a create_app() function, `self.app`
    owners: dict[str, dict] = {}
    created: dict[int, str] = {}                                    # the creating call -> its router / app
    same: dict[str, list[tuple[str, ast.AST]]] = defaultdict(list)  # a name -> what it was given: (scope, expression)
    returned: dict[str, list[ast.AST]] = defaultdict(list)          # a function -> what it returns
    params, written = {}, {}                                        # a function -> its parameter names; its code and where it is written
    for mod in trees:
        for node, scope in nodes[mod]:
            value, targets = getattr(node, "value", None), []
            if isinstance(node, (ast.Assign, ast.AnnAssign, ast.NamedExpr)):
                targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            elif type(node).__name__ == "TypeAlias":               # type UserId = int
                targets = [node.name]
            elif isinstance(node, ast.Return) and value is not None:
                returned[scope].append(value)
            elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and (fid := defs.get((scope, node.name))):
                written[fid] = (node, scope)
                params[fid] = [x.arg for x in node.args.posonlyargs + node.args.args], [x.arg for x in node.args.kwonlyargs]
            keys = [k for t in targets if isinstance(t, (ast.Name, ast.Attribute)) and (k := resolve(scope, t))]
            kind = kind_of(scope, value.func) if isinstance(value, ast.Call) and (targets or isinstance(node, ast.Return)) else None
            if kind:
                key = next((k for k in keys if k not in owners), f"{scope}:{node.lineno}")
                owners[key] = {"id": key, "kind": kind, "name": key.rsplit(":", 1)[1] if keys else S[scope]["name"], "file": mods[mod],
                               "line": node.lineno, "call": (scope, value),
                               "dependencies": [(scope, _kw(value, "dependencies"))], "included_in": []}
                created[id(value)] = key
            for k in keys if value is not None else []:
                same[k].append((scope, value))
    for mod in trees:                                               # setup_routes(app): the parameter is the app it is given
        for c, scope in nodes[mod]:
            if not isinstance(c, ast.Call) or ":" not in (f := resolve(scope, c.func) or "") or f.startswith("library:"):
                continue
            fid = defs.get(tuple(f.rsplit(":", 1)))
            if fid in params:
                pos, kwonly = params[fid]
                for name, arg in [*zip(pos, c.args), *((k.arg, k.value) for k in c.keywords if k.arg in pos + kwonly)]:
                    same[f"{fid}:{name}"].append((scope, arg))

    def owner_of(scope: str, expr: ast.AST, seen: frozenset = frozenset()) -> str | None:
        """The router or app an expression stands for; None when it is not one, or when it could be several."""
        if isinstance(expr, ast.Call):
            if id(expr) in created:
                return created[id(expr)]
            f = resolve(scope, expr.func) or ""
            fid = defs.get(tuple(f.rsplit(":", 1))) if ":" in f else None
            given = [(fid, v) for v in returned.get(fid, [])]
            key = f"{fid}()"
        else:
            key = resolve(scope, expr)
            given = same.get(key, [])
        if key is None or key in seen:
            return None
        if key in owners and len(given) < 2:
            return key
        found = {o for sc, v in given if (o := owner_of(sc, v, seen | {key}))}
        return found.pop() if len(found) == 1 else key if key in owners else None

    def target(key: str | None) -> str | None:
        """The function or class a resolved name is."""
        return defs.get(tuple(key.rsplit(":", 1))) if key and ":" in key and not key.startswith("library:") else None

    def method(cls: str, name: str, depth: int = 0) -> str | None:
        """A method of a project class, its own or inherited."""
        if (cls, name) in defs:
            return defs[(cls, name)]
        at, exprs = bases.get(cls, (None, []))
        return next((m for b in exprs if depth < 8 and (c := target(resolve(at, b))) and (m := method(c, name, depth + 1))), None)

    def class_of(scope: str, expr: ast.AST, seen: frozenset = frozenset()) -> str | None:
        """The project class an expression is an instance of, when there is only one."""
        if isinstance(expr, ast.Call):
            t = target(resolve(scope, expr.func))
            if t is None or t in seen:
                return None
            if S[t]["kind"] == "ClassDef":
                return t
            found = {class_of(t, v, seen | {t}) for v in returned.get(t, [])}
        else:
            key = resolve(scope, expr)
            if key is None or key in seen:
                return None
            found = {class_of(sc, v, seen | {key}) for sc, v in same.get(key, [])}
        return found.pop() if len(found) == 1 else None

    def runs(scope: str, expr: ast.AST, seen: frozenset = frozenset()) -> list[str]:
        """The project functions executed when FastAPI calls this dependency: a function, a class (its __init__), an object
        (its __call__), a bound method, or what a factory returns."""
        if isinstance(expr, ast.Call):
            f = resolve(scope, expr.func) or ""
            if f == "library:functools.partial" and expr.args:
                return runs(scope, expr.args[0], seen)
            t = target(f)
            if t and t not in seen and S[t]["kind"] != "ClassDef":
                return list(dict.fromkeys(x for v in returned.get(t, []) for x in runs(t, v, seen | {t})))
            m = class_of(scope, expr)
            m = m and method(m, "__call__")
            return [m] if m else []
        key = resolve(scope, expr)
        if (t := target(key)):
            return [method(t, "__init__") or t] if S[t]["kind"] == "ClassDef" else [t]
        if isinstance(expr, ast.Attribute):                        # obj.method, Class.method, self.method
            owner = target(resolve(scope, expr.value)) or class_of(scope, expr.value)
            if key and ":self." in key and key not in same:
                owner = key.split(":self.")[0]
            m = owner and method(owner, expr.attr)
            if m:
                return [m]
        if key is None or key in seen:
            return []
        return list(dict.fromkeys(x for sc, v in same.get(key, []) for x in runs(sc, v, seen | {key})))

    def deps(scope: str, node: ast.AST | None, annotation: ast.AST | None = None, seen: frozenset = frozenset()) -> list[dict]:
        """Depends(x) / Security(x) inside an expression, names followed (`CurrentUser = Annotated[User, Depends(get_user)]`):
        {text: as written, ids: the functions it runs, scheme / library / scopes: what Swagger needs to know}."""
        if node is None:
            return []
        if isinstance(node, ast.Call):
            f = resolve(scope, node.func) or ""
            if f.startswith("library:fastapi") and f.rsplit(".", 1)[-1] in ("Depends", "Security"):
                x = node.args[0] if node.args else _kw(node, "dependency")
                if x is None:                                       # Depends() on `param: Class`
                    x = annotation.slice.elts[0] if isinstance(annotation, ast.Subscript) and isinstance(annotation.slice, ast.Tuple) else annotation
                if x is None:
                    return []
                scopes = sw.read(scope, _kw(node, "scopes"), [])
                return [{"text": ast.unparse(x), "ids": runs(scope, x), "scheme": sw.scheme(scope, x), "library": sw.name_of(scope, x) if isinstance(x, (ast.Name, ast.Attribute)) else "",
                         "scopes": scopes if isinstance(scopes, list) else [scopes]}]
            made = target(f)                                        # requires("admin"): a function that returns Depends(...)
            if made and made not in seen and (found := [d for v in returned.get(made, []) for d in deps(made, v, None, seen | {made})]):
                return found
        if isinstance(node, (ast.Name, ast.Attribute)):
            key = resolve(scope, node)
            return [d for sc, v in same.get(key, []) for d in deps(sc, v, v, seen | {key})] if key and key not in seen else []
        return [d for c in ast.iter_child_nodes(node) for d in deps(scope, c, annotation, seen)]

    def param_deps(fid: str | None) -> list[dict]:
        """The dependencies declared in a function's parameters, in order."""
        if fid not in written:
            return []
        a, scope = written[fid][0].args, written[fid][1]
        pos = a.posonlyargs + a.args
        pairs = [*zip(pos, [None] * (len(pos) - len(a.defaults)) + a.defaults), *zip(a.kwonlyargs, a.kw_defaults)]
        return [d for x, default in pairs for d in deps(scope, x.annotation, x.annotation) + deps(scope, default, x.annotation)]

    sw = reader(SimpleNamespace(S=S, resolve=resolve, same=same, target=target, written=written, classes=classes, returned=returned, method=method, class_of=class_of, deps=deps, param_deps=param_deps))

    def path_of(scope: str, e: ast.AST | None) -> str:
        """A path or a prefix; the part that cannot be read is shown as <code>."""
        if e is None:
            return ""
        try:
            v = sw.value(scope, e)
            return v if isinstance(v, str) else ""
        except Unknown:
            if isinstance(e, ast.BinOp) and isinstance(e.op, ast.Add):
                return path_of(scope, e.left) + path_of(scope, e.right)
            if isinstance(e, ast.JoinedStr):
                return "".join(path_of(scope, p.value if isinstance(p, ast.FormattedValue) else p) for p in e.values)
            return f"<{ast.unparse(e)}>"

    for o in owners.values():
        o["prefix"] = path_of(o["call"][0], _kw(o["call"][1], "prefix"))

    # 2. include_router calls
    for mod in trees:
        for c, scope in nodes[mod]:
            if not (isinstance(c, ast.Call) and isinstance(c.func, ast.Attribute) and c.func.attr == "include_router"):
                continue
            arg = c.args[0] if c.args else _kw(c, "router")
            parent, child = owner_of(scope, c.func.value), owner_of(scope, arg) if arg is not None else None
            if parent and child:
                owners[child]["included_in"].append({"parent": parent, "prefix": path_of(scope, _kw(c, "prefix")), "call": (scope, c),
                                                     "dependencies": [(scope, _kw(c, "dependencies"))],
                                                     "file": mods[mod], "line": c.lineno})

    def mounts(owner: str, seen=()) -> list[tuple[str, list, str | None]]:
        """Every (path prefix, calls that lead to it, app) under which a router is served."""
        o = owners[owner]
        if o["kind"] == "app":
            return [(o["prefix"], [o["call"]], owner)]
        out = []
        for inc in o["included_in"]:
            if inc["parent"] in seen:
                continue
            for pre, layers, app in mounts(inc["parent"], (*seen, owner)):
                out.append((pre + inc["prefix"] + o["prefix"], [*layers, inc["call"], o["call"]], app))
        return out or [(o["prefix"], [o["call"]], None)]

    # 3. routes: decorators on functions, and add_api_route calls
    out = []

    def add(owner, verb, path, fn_scope, scope, call, file, line):
        for pre, layers, app in mounts(owner):
            found = [d for sc, x in [*layers, (scope, call)] for d in deps(sc, _kw(x, "dependencies"))] + param_deps(fn_scope)
            full = pre + (path or "")
            out.append({
                "method": verb, "path": path, "full_path": full, "router": owner, "app": app, "served": app is not None,
                "handler": fn_scope, "file": file, "line": line, "dependencies": [d["text"] for d in found], "depends_on": found,
                "docs": sw.operation(verb, full, layers, scope, call, fn_scope, found),
            })

    for mod in trees:
        file = mods[mod]
        for node, scope in nodes[mod]:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                for d in node.decorator_list:
                    if isinstance(d, ast.Call) and isinstance(d.func, ast.Attribute) and d.func.attr in _METHODS:
                        owner = owner_of(scope, d.func.value)
                        if owner is None:
                            continue
                        path = path_of(scope, d.args[0] if d.args else _kw(d, "path"))
                        if d.func.attr == "api_route":
                            m = _kw(d, "methods")
                            methods = [_lit(x) for x in getattr(m, "elts", [])] or ["GET"]
                        else:
                            methods = [d.func.attr.upper()]
                        for meth in methods:
                            add(owner, meth or "?", path, defs.get((scope, node.name)), scope, d, file, d.lineno)
            elif isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "add_api_route":
                owner = owner_of(scope, node.func.value)
                given = node.args[1] if len(node.args) > 1 else _kw(node, "endpoint")
                if owner and given is not None:
                    found = runs(scope, given)                      # a function, self.method, obj.method
                    handler = target(resolve(scope, given)) or (found[0] if len(found) == 1 else None)
                    m = _kw(node, "methods")
                    for meth in [_lit(x) for x in getattr(m, "elts", [])] or ["GET"]:
                        add(owner, meth or "?", path_of(scope, node.args[0] if node.args else _kw(node, "path")), handler, scope, node, file, node.lineno)

    out.sort(key=lambda r: (r["full_path"] or "", r["method"]))
    sub: dict[str, list[str]] = {}                                  # a dependency -> the dependencies it declares itself
    todo = [x for r in out for d in r["depends_on"] for x in d["ids"]]
    while todo:
        f = todo.pop()
        if f not in sub:
            sub[f] = list(dict.fromkeys(x for d in param_deps(f) for x in d["ids"]))
            todo += sub[f]
    for o in owners.values():
        if o["kind"] == "app":
            o["about"] = sw.about(*o["call"])
        del o["call"]
        o["dependencies"] = [d["text"] for sc, e in o["dependencies"] for d in deps(sc, e)]
        for inc in o["included_in"]:
            del inc["call"]
            inc["dependencies"] = [d["text"] for sc, e in inc["dependencies"] for d in deps(sc, e)]
    return {"routers": list(owners.values()), "routes": out, "sub_dependencies": {k: v for k, v in sub.items() if v}, "models": sw.models}
