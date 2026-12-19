"""Who is called, read from the objects of the started app.

The code says `store.retrieve()` or `HANDLERS[name](x)`; the started app holds the real `store` and the real `HANDLERS`.
Each call written in a project function is looked up among those objects: globals, closures, instances and their attributes,
containers, the request's app, the dependencies FastAPI resolved. A library object is searched for the project functions it holds.

Nothing of the project is called: attributes are read from `__dict__` and slots, never through getattr.
Links are only added. What exists now does not prove what will never exist.
"""

from __future__ import annotations

import ast
import builtins
import functools
import gc
import re
import sys
import types
import typing
from collections import defaultdict, deque
from pathlib import Path

from .graph import _args, _text, runs_it

MANY = 60                # candidates kept for one expression
INSTANCES = 20           # objects kept per class
WALK = 6000              # objects visited inside one library object
DEPTH = 14               # nested lookups for one expression

_DEF = (ast.FunctionDef, ast.AsyncFunctionDef)
_PLAIN = (str, bytes, int, float, bool, complex, type(None))
_QUIET = {"logging", "asyncio", "threading", "concurrent", "_thread", "_asyncio", "weakref", "contextvars", "_contextvars",
          "builtins", "typing", "re"}


def _mro(cls) -> tuple:
    return type.__dict__["__mro__"].__get__(cls)


def _module(cls) -> str:
    m = type.__getattribute__(cls, "__dict__").get("__module__")
    return m if type(m) is str else ""


def _is(cls, *names: str) -> bool:
    return any(f"{_module(c)}.{type.__getattribute__(c, '__name__')}" in names for c in _mro(cls))


def _fields(o) -> dict:
    """The attributes stored in an object itself."""
    out = {}
    try:
        d = object.__getattribute__(o, "__dict__")
        if type(d) is dict:
            out.update(d)
    except Exception:
        pass
    for c in _mro(type(o)):
        for k, v in list(vars(c).items()):
            if type(v) is types.MemberDescriptorType and k not in out and k not in ("__weakref__", "__dict__"):
                try:
                    out[k] = v.__get__(o, type(o))
                except Exception:
                    pass
    return out


_OPS = {ast.Add: "add", ast.Sub: "sub", ast.Mult: "mul", ast.Div: "truediv", ast.FloorDiv: "floordiv", ast.Mod: "mod",
        ast.Pow: "pow", ast.MatMult: "matmul",
        ast.BitOr: "or", ast.BitAnd: "and", ast.BitXor: "xor", ast.LShift: "lshift", ast.RShift: "rshift"}
_CMP = {ast.Lt: ("lt", "gt"), ast.Gt: ("gt", "lt"), ast.LtE: ("le", "ge"), ast.GtE: ("ge", "le"), ast.Eq: ("eq", "eq"),
        ast.NotEq: ("ne", "ne")}
_BUILTIN = {"len": "len", "str": "str", "repr": "repr", "bool": "bool", "int": "int", "float": "float", "hash": "hash",
            "abs": "abs", "next": "next", "reversed": "reversed", "round": "round"}
_EACH = {"iter", "list", "tuple", "set", "frozenset", "dict", "sum", "min", "max", "sorted", "any", "all", "enumerate", "zip"}


def _hidden(x) -> list[tuple]:
    """Methods Python calls without a call being written: [(object, names; the first one defined is used)]."""
    d = lambda *n: tuple(f"__{k}__" for k in n)                    # noqa: E731
    if isinstance(x, ast.BinOp) and type(x.op) in _OPS:
        return [(x.left, d(_OPS[type(x.op)])), (x.right, d("r" + _OPS[type(x.op)]))]
    if isinstance(x, ast.AugAssign) and type(x.op) in _OPS:
        return [(x.target, d("i" + _OPS[type(x.op)], _OPS[type(x.op)]))]
    if isinstance(x, ast.Compare):
        out, left = [], x.left
        for op, right in zip(x.ops, x.comparators):
            if isinstance(op, (ast.In, ast.NotIn)):
                out.append((right, d("contains", "iter", "getitem")))
            elif type(op) in _CMP:
                a, b = _CMP[type(op)]
                out += [(left, d(a)), (right, d(b))]
            left = right
        return out
    if isinstance(x, ast.Subscript):
        return [(x.value, d({ast.Load: "getitem", ast.Store: "setitem", ast.Del: "delitem"}[type(x.ctx)]))]
    if isinstance(x, ast.UnaryOp) and type(x.op) in (ast.USub, ast.Invert):
        return [(x.operand, d("neg" if isinstance(x.op, ast.USub) else "invert"))]
    if isinstance(x, ast.FormattedValue):
        return [(x.value, d("repr") if x.conversion == 114 else d("format", "str", "repr"))]
    if isinstance(x, ast.Call) and isinstance(x.func, ast.Name) and x.args:
        n = x.func.id
        if n in _BUILTIN:
            return [(x.args[0], d(_BUILTIN[n], *(["repr"] if n == "str" else ["len"] if n == "bool" else [])))]
        if n in _EACH:
            return [(a, d("iter")) for a in x.args]
        if n in ("map", "filter"):
            return [(a, d("iter")) for a in x.args[1:]]
    return []


class _Fn:
    """A function written in the project."""
    def __init__(self, nid, node, file, up, owner):
        self.nid, self.node, self.file, self.up, self.owner = nid, node, file, up, owner
        self.live: list = []                     # the function objects made from it
        self.binds: dict[str, list] = defaultdict(list)          # local name -> [(how, expression)]
        self.calls: list[ast.Call] = []
        self.returns: list[ast.AST] = []
        self.hidden: list[tuple] = []            # (expression, line, methods Python calls on it): with, for
        self.maybe: list[tuple] = []             # (expression, line, methods: the first one defined): a + b, x in y, len(x)
        self.reads: list[ast.Attribute] = []     # x.name: a property runs its function
        self.raises: list[ast.AST] = []
        self.sets: dict[str, list] = defaultdict(list)           # self.name = expression
        a = node.args
        self.params = [x.arg for x in (*a.posonlyargs, *a.args, *a.kwonlyargs, *filter(None, (a.vararg, a.kwarg)))]
        self.defaults = dict(zip([x.arg for x in (*a.posonlyargs, *a.args)][::-1], a.defaults[::-1])) | {x.arg: v
                for x, v in zip(a.kwonlyargs, a.kw_defaults) if v}
        self.notes = {x.arg: x.annotation for x in (*a.posonlyargs, *a.args, *a.kwonlyargs) if x.annotation}
        self.outer: set[str] = set()             # global / nonlocal
        for p in self.params:
            self.binds[p].append(("param", None))
        for st in node.body:
            self._read(st)
        for n in self.outer:
            self.binds.pop(n, None)

    def _read(self, x) -> None:
        if isinstance(x, (*_DEF, ast.ClassDef)):
            self.binds[x.name].append(("def", x))
            return
        if isinstance(x, ast.Lambda):
            for p in (*x.args.posonlyargs, *x.args.args, *x.args.kwonlyargs):
                self.binds[p.arg].append(("unknown", None))
        elif isinstance(x, (ast.Global, ast.Nonlocal)):
            self.outer.update(x.names)
        elif isinstance(x, ast.Assign):
            for t in x.targets:
                self._bind(t, "is", x.value)
        elif isinstance(x, ast.AnnAssign):
            if x.value is not None:
                self._bind(x.target, "is", x.value)
            self._bind(x.target, "type", x.annotation)
        elif isinstance(x, ast.NamedExpr):
            self._bind(x.target, "is", x.value)
        elif isinstance(x, (ast.For, ast.AsyncFor, ast.comprehension)):
            self._bind(x.target, "in", x.iter)
            later = isinstance(x, ast.AsyncFor) or getattr(x, "is_async", 0)
            self.hidden.append((x.iter, x.iter.lineno, ("__aiter__", "__anext__") if later else ("__iter__", "__next__")))
        elif isinstance(x, (ast.With, ast.AsyncWith)):
            for i in x.items:
                self.hidden.append((i.context_expr, i.context_expr.lineno,
                                    ("__aenter__", "__aexit__") if isinstance(x, ast.AsyncWith) else ("__enter__", "__exit__")))
                if i.optional_vars is not None:
                    self._bind(i.optional_vars, "with", i.context_expr)
        elif isinstance(x, ast.ExceptHandler) and x.name:
            self.binds[x.name].append(("unknown", None))
        elif isinstance(x, (ast.Import, ast.ImportFrom)):
            for a in x.names:
                self.binds[a.asname or a.name.split(".")[0]].append(("import", (x, a)))
        elif isinstance(x, ast.Call):
            self.calls.append(x)
        elif isinstance(x, ast.Raise) and x.exc is not None:
            self.raises.append(x.exc)
        elif isinstance(x, ast.Attribute) and isinstance(x.ctx, ast.Load):
            self.reads.append(x)
        elif isinstance(x, (ast.Return, ast.Yield)) and x.value is not None:
            self.returns.append(x.value)
        self.maybe += [(e, getattr(x, "lineno", e.lineno), names) for e, names in _hidden(x)]
        for c in ast.iter_child_nodes(x):
            self._read(c)

    def _bind(self, t, how, value, at=None) -> None:
        if isinstance(t, ast.Name):
            self.binds[t.id].append((how, value) if at is None else ("at", (how, value, at)))
        elif (isinstance(t, ast.Attribute) and isinstance(t.value, ast.Name) and self.params and t.value.id == self.params[0]
              and at is None and how in ("is", "type")):
            self.sets[t.attr].append((how, value))
        elif isinstance(t, (ast.Tuple, ast.List)):
            for i, e in enumerate(t.elts):
                self._bind(e.value if isinstance(e, ast.Starred) else e, how if at is None else "unknown", value, i)


class Memory:
    """Values are ("obj", object), ("new", class): an instance made during a request, ("many", values): a container made during one, ("held", {name: object}): a state, or ("request",)."""

    def __init__(self, graph: dict, root: Path, app=None, state: dict | None = None):
        self.graph, self.root, self.app, self.state = graph, root, app, state or {}
        self.nodes = {n["id"]: n for n in graph["nodes"]}
        self.files = {str(root / n["file"]): n["file"] for n in graph["nodes"] if n["kind"] == "module"}
        self.defs: dict[tuple[str, str], list] = defaultdict(list)
        self.class_ids: dict[tuple[str, str], list] = defaultdict(list)
        for n in graph["nodes"]:
            if n["kind"] in ("function", "method"):
                self.defs[str(root / n["file"]), n["name"]].append((n["line"], n["id"]))
            elif n["kind"] == "class":
                self.class_ids[str(root / n["file"]), n["name"]].append((n["line"], n["id"]))
        for v in (*self.defs.values(), *self.class_ids.values()):
            v.sort()
        self.written: dict[tuple[str, str], dict] = defaultdict(dict)        # (file, class) -> the annotations of its fields
        self.lambdas: dict[tuple[str, int], list] = defaultdict(list)
        self.fuel = 0
        self.spaces: dict[str, dict] = {}        # file -> the names of its module
        for m in list(sys.modules.values()):
            if type(m) is types.ModuleType and (f := vars(m).get("__file__")) in self.files:
                self.spaces[f] = vars(m)
        self._read_code()
        self._read_objects()
        self._read_dependencies()
        self._walked: dict[int, list[str]] = {}
        self.special = {k[1] for k in self.defs if k[1].startswith("__")}
        self._read_callers()

    # -------------------------------------------------------------- what is written, what exists
    def _read_code(self) -> None:
        self.fns: dict[str, _Fn] = {}
        self.tops: dict[str, _Fn] = {}           # the module of a file, as a function without names of its own
        for file in self.spaces:
            try:
                tree = ast.parse(Path(file).read_text(encoding="utf-8-sig", errors="replace"))
            except (OSError, SyntaxError):
                continue
            self._declare(tree, file, None, None)
            self.tops[file] = _Fn(None, ast.parse("def _(): pass").body[0], file, None, None)
            for x in ast.walk(tree):
                if isinstance(x, ast.ClassDef):
                    self.written[file, x.name] |= {s.target.id: s.annotation for s in x.body if isinstance(s, ast.AnnAssign)
                                                   and isinstance(s.target, ast.Name)}
                elif isinstance(x, ast.Lambda):
                    self.lambdas[file, x.lineno].append(x)

    def _declare(self, x, file, up, owner) -> None:
        for c in ast.iter_child_nodes(x):
            if isinstance(c, _DEF):
                nid = next((i for line, i in self.defs.get((file, c.name), []) if line == c.lineno), None)
                f = _Fn(nid, c, file, up, owner)
                if nid:
                    self.fns[nid] = f
                self._declare(c, file, f, None)
            else:
                self._declare(c, file, up, c.name if isinstance(c, ast.ClassDef) else owner)

    def _read_objects(self) -> None:
        self.owners: dict[str, list] = defaultdict(list)                  # method -> the classes that define it
        self.classes: set = set()
        objects = gc.get_objects()
        for o in objects:
            t = type(o)
            if t is types.FunctionType:
                if (nid := self.node_of(o)) in self.fns and len(self.fns[nid].live) < INSTANCES:
                    self.fns[nid].live.append(o)
            elif type in _mro(t) and (m := sys.modules.get(_module(o))) and vars(m).get("__file__") in self.files:
                self.classes.add(o)
        for c in self.classes:
            for v in list(vars(c).values()):
                f = self.plain(v)
                if type(f) is types.FunctionType and (nid := self.node_of(f)):
                    self.owners[nid].append(c)
        self.props = {k for c in self.classes for k, v in list(vars(c).items())
                      if type(v) in (property, functools.cached_property)}
        self.instances: dict[type, list] = defaultdict(list)
        wanted: dict[type, list] = {}                                     # a type -> its project classes
        count: dict[type, int] = defaultdict(int)
        for o in objects:
            t = type(o)
            if t not in wanted:
                wanted[t] = [c for c in _mro(t) if c in self.classes]
            if wanted[t] and count[t] < INSTANCES:
                count[t] += 1
                for c in wanted[t]:
                    self.instances[c].append(o)

    def _read_dependencies(self) -> None:
        """What FastAPI gives to the parameters of a handler or a dependency."""
        self.given: dict[tuple[str, str], list] = defaultdict(list)
        self.starts: set[str] = set()                             # what the routes run first
        if self.app is None:
            return
        from ..frameworks.served import _walk
        todo = [d for r, _ in _walk(self.app.routes) if (d := getattr(r, "dependant", None))]
        seen = set()
        while todo:
            d = todo.pop()
            if id(d) in seen:
                continue
            seen.add(id(d))
            nid = self.node_of(self.plain(d.call))
            self.starts.update(filter(None, [nid]))
            for x in d.dependencies:
                todo.append(x)
                if nid and x.name and x.call:
                    self.given[nid, x.name].append(x.call)
            for k in ("request_param_name", "websocket_param_name", "http_connection_param_name"):
                if nid and (p := getattr(d, k, None)):
                    self.given[nid, p].append(None)

    @staticmethod
    def plain(v):
        """The function behind a method, a partial, or a decorator that says what it wraps."""
        for _ in range(20):
            if isinstance(v, (staticmethod, classmethod, types.MethodType)):
                v = v.__func__
            elif type(v) is functools.partial:
                v = v.func
            elif type(v) is property:
                v = v.fget
            elif type(v) is functools.cached_property:
                v = v.func
            elif (type(v) not in (type, types.ModuleType) and not isinstance(v, type)
                  and (w := _fields(v).get("__wrapped__") if type(v) is not types.FunctionType
                       else v.__dict__.get("__wrapped__"))):
                v = w
            else:
                return v
        return v

    def node_of(self, fn) -> str | None:
        c = getattr(fn, "__code__", None) if type(fn) is types.FunctionType else None
        # the first line includes decorators
        return (next((i for line, i in self.defs.get((c.co_filename, c.co_name), []) if line >= c.co_firstlineno), None) if c
                else None)

    def class_node(self, cls) -> str | None:
        f = vars(sys.modules.get(_module(cls)) or types).get("__file__")
        ids = self.class_ids.get((f, cls.__name__), [])
        tail = cls.__qualname__.replace(".<locals>", "")
        return next((i for _, i in ids if i.split("@")[0].endswith(tail)), ids[0][1] if len(ids) == 1 else None)

    # -------------------------------------------------------------- an expression -> what it can be
    def look(self, e, fn: _Fn, me=None, depth: int = 0) -> list:
        """me: the object `self` is, when known."""
        if depth == 0:
            self.fuel = 2500
        self.fuel -= 1
        if depth > DEPTH or self.fuel < 0:
            return []
        out, seen = [], set()
        for v in self._look(e, fn, me, depth + 1):
            k = (v[0], *map(id, v[1:]))
            if k not in seen:
                seen.add(k)
                out.append(v)
            if len(out) >= MANY:
                break
        return out

    def _look(self, e, fn, me, d):
        if isinstance(e, ast.Constant):
            yield ("obj", e.value)
        elif isinstance(e, ast.Name):
            yield from self.name(e.id, fn, me, d)
        elif isinstance(e, ast.Attribute):
            for v in self.look(e.value, fn, me, d):
                yield from self.attr(v, e.attr, d)
        elif isinstance(e, (ast.Await, ast.Starred)):
            yield from self.look(e.value, fn, me, d)
        elif isinstance(e, ast.NamedExpr):
            yield from self.look(e.value, fn, me, d)
        elif isinstance(e, ast.IfExp):
            yield from self.look(e.body, fn, me, d)
            yield from self.look(e.orelse, fn, me, d)
        elif isinstance(e, ast.BoolOp):
            for x in e.values:
                yield from self.look(x, fn, me, d)
        elif isinstance(e, (ast.List, ast.Tuple, ast.Set)):
            yield ("obj", [v[1] for x in e.elts for v in self.look(x, fn, me, d) if v[0] == "obj"])
        elif isinstance(e, (ast.ListComp, ast.SetComp, ast.GeneratorExp)):
            yield ("many", self.look(e.elt, fn, me, d))
        elif isinstance(e, ast.DictComp):
            yield ("many", self.look(e.value, fn, me, d))
        elif isinstance(e, ast.Lambda):
            yield ("lambda", e, fn)
        elif isinstance(e, ast.BinOp) and type(e.op) in _OPS:
            for x, name in ((e.left, f"__{_OPS[type(e.op)]}__"), (e.right, f"__r{_OPS[type(e.op)]}__")):
                for v in self.look(x, fn, me, d):
                    if v[0] == "many":
                        yield v
                    for m in self.attr(v, name, d):
                        if self.targets(m):
                            yield from self.returned(m, d)
        elif isinstance(e, ast.Dict):
            yield ("obj", {i: v[1] for i, x in enumerate(e.values) for v in self.look(x, fn, me, d) if v[0] == "obj"})
        elif isinstance(e, ast.Subscript):
            for v in self.look(e.value, fn, me, d):
                yield from self.item(v, e.slice, fn, me, d)
        elif isinstance(e, ast.Call):
            yield from self.result(e, fn, me, d)

    def name(self, name, fn, me, d):
        f = fn
        while f is not None and name not in f.binds:
            f = f.up
        if f is None:
            space = self.spaces.get(fn.file, {})
            if name in space:
                yield ("obj", space[name])
            elif name in vars(__import__("builtins")):
                yield ("obj", vars(__import__("builtins"))[name])
            return
        if f is not fn:                                           # a closure: the value is in the function object
            for o in fn.live:
                for k, cell in zip(o.__code__.co_freevars, o.__closure__ or ()):
                    if k == name:
                        try:
                            yield ("obj", cell.cell_contents)
                        except ValueError:
                            pass
            if fn.live and any(name in o.__code__.co_freevars for o in fn.live):
                return
            me = None
        for how, x in f.binds[name]:
            if how == "param":
                yield from self.param(name, f, me, d)
            elif how == "is":
                yield from self.look(x, f, me, d)
            elif how == "type":
                yield from self.typed(x, f, d)
            elif how == "in":
                for v in self.look(x, f, me, d):
                    yield from self.items(v)
            elif how == "with":
                for v in self.look(x, f, me, d):
                    yield v
            elif how == "at":
                how2, value, i = x
                if (how2 == "in" and isinstance(value, ast.Call) and isinstance(value.func, ast.Name)
                    and value.func.id == "enumerate" and value.args):
                    if i == 1:
                        for v in self.look(value.args[0], f, me, d):
                            yield from self.items(v)
                elif (how2 == "in" and isinstance(value, ast.Call) and isinstance(value.func, ast.Attribute)
                      and value.func.attr == "items"):
                    if i == 1:
                        for v in self.look(value.func.value, f, me, d):
                            yield from self.items(v, values=True)
                elif how2 in ("is", "in"):
                    for v in self.look(value, f, me, d):
                        for w in (self.items(v) if how2 == "in" else [v]):
                            if w[0] == "obj" and type(w[1]) in (list, tuple) and i < len(w[1]):
                                yield ("obj", w[1][i])
            elif how == "def":
                nid = next((i for line, i in self.defs.get((f.file, x.name), []) if line == x.lineno), None)
                if nid:
                    yield ("node", nid)
            elif how == "import":
                yield from self.imported(*x, f)

    def imported(self, st, a, fn):
        if isinstance(st, ast.Import):
            m = sys.modules.get(a.name if a.asname else a.name.split(".")[0])
            if m is not None:
                yield ("obj", m)
            return
        base = st.module or ""
        if st.level:
            pkg = (self.spaces.get(fn.file, {}).get("__package__") or "").split(".")
            base = ".".join([*pkg[:len(pkg) - st.level + 1], *([base] if base else [])])
        m = sys.modules.get(base)
        if m is not None and a.name in vars(m):
            yield ("obj", vars(m)[a.name])
        elif (sub := sys.modules.get(f"{base}.{a.name}")) is not None:
            yield ("obj", sub)

    def param(self, name, fn, me, d):
        if fn.params and name == fn.params[0] and fn.owner and fn.nid in self.owners:
            deco = {_text(x) for x in fn.node.decorator_list}
            if "staticmethod" not in deco:
                if me is not None:
                    yield me
                    return
                for c in self.owners[fn.nid]:
                    if "classmethod" in deco or fn.node.name in ("__new__", "__init_subclass__", "__class_getitem__"):
                        yield ("obj", c)
                        continue
                    for o in self.instances.get(c, []):
                        yield ("obj", o)
                    yield ("new", c)
                return
        known = False
        for call in self.given.get((fn.nid, name), []):
            known = True
            if call is None:
                yield ("request",)
            else:
                yield from self.returned(("obj", call), d)
        for v in self.passed(fn, name, d):
            known = True
            yield v
        if name in fn.defaults and not isinstance(fn.defaults[name], (ast.Constant, ast.Call)):
            yield from self.look(fn.defaults[name], self.tops.get(fn.file, fn), None, d)
        note = fn.notes.get(name)
        if note is not None and not known:                         # the callers say more than the annotation
            yield from self.typed(note, fn, d)
        if isinstance(note, (ast.Name, ast.Attribute)):
            for v in self.look(note, fn, None, d):
                if v[0] == "obj" and isinstance(v[1], type) and _is(v[1], "starlette.requests.HTTPConnection"):
                    yield ("request",)

    def passed(self, fn, name, d):
        """The objects the callers give to a parameter. Functions are left out: the link caller -> function handed over exists already."""
        key = (fn.nid, name)
        if key not in self._passed:
            self._passed[key] = []                                # while it is searched: a recursive call adds nothing
            out = []
            for caller, call, bound in self.callers.get(fn.nid, [])[:MANY]:
                i = fn.params.index(name) - bound
                arg = next((k.value for k in call.keywords if k.arg == name), None)
                if arg is None and 0 <= i < len(call.args) and not any(isinstance(a, ast.Starred) for a in call.args[:i + 1]):
                    arg = call.args[i]
                if arg is not None and not isinstance(arg, ast.Constant):
                    out += [v for v in self.look(arg, caller, None, d) if v[0] in ("new", "request", "held")
                            or (v[0] == "obj" and type(v[1]) not in (*_PLAIN, types.FunctionType, types.MethodType))]
            self._passed[key] = out[:MANY]
        yield from self._passed[key]

    def _read_callers(self) -> None:
        """function -> the calls that reach it, from the code first, then from the objects found."""
        at: dict[tuple, list] = defaultdict(list)
        for e in self.graph["edges"]:
            if e["kind"] in ("calls", "instantiates"):
                t = e["target"] + ".__init__" if f"{e['target']}.__init__" in self.fns else e["target"]
                for x in e["sites"]:
                    at[e["source"], x.get("line"), x.get("text")].append(t)
        self.callers: dict[str, list] = defaultdict(list)
        self._passed: dict[tuple, list] = {}
        found = []
        for nid, fn in self.fns.items():
            for c in fn.calls:
                ids = {i + ".__init__" if f"{i}.__init__" in self.fns else i for v in self.look(c.func, fn)
                       for i in self.targets(v)}
                found += [(i, fn, c) for i in ids | set(at.get((nid, c.lineno, _text(c.func)), [])) if i in self.fns]
        for i, fn, c in found:
            f = self.fns[i]
            bound = bool(f.owner) and not any(_text(x) == "staticmethod" for x in f.node.decorator_list)
            self.callers[i].append((fn, c, bound))
        self._passed.clear()

    def attr(self, v, name, d):
        if v[0] == "request":
            if name == "app" and self.app is not None:
                yield ("obj", self.app)
            elif name == "state":
                yield ("held", self.state)
            return
        # a field: what the methods store in it, else its annotation
        if v[0] == "new" and not any(name in vars(c) for c in _mro(v[1])):
            found = False
            for c in _mro(v[1]):
                if c not in self.classes:
                    continue
                for m in list(vars(c).values()):
                    f = self.fns.get(self.node_of(self.plain(m)) or "") if type(m) is types.FunctionType else None
                    for how, x in f.sets.get(name, []) if f else []:
                        for w in self.look(x, f, v, d) if how == "is" else self.typed(x, f, d):
                            found = True
                            yield w
                file = vars(sys.modules.get(_module(c)) or types).get("__file__")
                note = self.written.get((file, c.__name__), {}).get(name)
                if note is not None and not found and file in self.tops:
                    yield from self.typed(note, self.tops[file], d)
            return
        if v[0] == "held":
            if name in v[1]:
                yield ("obj", v[1][name])
            return
        if v[0] not in ("obj", "new"):
            return
        o = v[1]
        if v[0] == "obj":
            if type(o) is types.ModuleType:
                if name in vars(o):
                    yield ("obj", vars(o)[name])
                return
            if isinstance(o, type):
                for c in _mro(o):
                    if name in vars(c) and vars(c)[name] is not None:
                        x = vars(c)[name]
                        yield ("obj", x.__func__ if isinstance(x, (staticmethod, classmethod)) else x)
                        return
                # cls.instance = ..., not set yet
                for m in (m for c in _mro(o) if c in self.classes for m in list(vars(c).values())):
                    f = (self.fns.get(self.node_of(self.plain(m)) or "")
                         if isinstance(m, (types.FunctionType, staticmethod, classmethod)) else None)
                    for how, x in f.sets.get(name, []) if f else []:
                        if how == "is":
                            yield from self.look(x, f, None, d)
                return
            own = _fields(o)
            if _is(type(o), "starlette.datastructures.State"):
                own = own.get("_state") or {}
            if name in own:
                yield ("obj", own[name])
                return
            for hidden in ("__pydantic_private__", "__pydantic_extra__"):
                if type(own.get(hidden)) is dict and name in own[hidden]:
                    yield ("obj", own[hidden][name])
                    return
        for c in _mro(type(o) if v[0] == "obj" else o):
            if name not in vars(c):
                continue
            x = vars(c)[name]
            if type(x) in (property, functools.cached_property):
                getter = self.fns.get(self.node_of(self.plain(x)) or "")
                for r in getter.returns if getter else []:
                    yield from self.look(r, getter, v, d)
            elif isinstance(x, (staticmethod, classmethod)):
                yield ("obj", x.__func__)
            elif type(x) is types.MemberDescriptorType:
                return
            else:
                yield ("method", x, v)
            return

    def typed(self, note, fn, d):
        """What an annotation says: an instance of a project class, or a container of them."""
        if d > DEPTH:
            return
        if isinstance(note, ast.Constant) and isinstance(note.value, str):
            try:
                note = ast.parse(note.value, mode="eval").body
            except SyntaxError:
                return
        if isinstance(note, ast.BinOp):
            yield from self.typed(note.left, fn, d + 1)
            yield from self.typed(note.right, fn, d + 1)
        elif isinstance(note, ast.Subscript):
            base, inner = ((_text(note.value) or "").rpartition(".")[2], note.slice.elts if isinstance(note.slice, ast.Tuple)
                           else [note.slice])
            if base in ("Annotated", "Optional", "Final", "ClassVar", "Required", "NotRequired"):
                yield from self.typed(inner[0], fn, d + 1)
            elif base == "Union":
                for x in inner:
                    yield from self.typed(x, fn, d + 1)
            elif base.lower() not in ("literal", "callable", "type"):
                if many := [v for v in self.typed(inner[-1]
                                                  if base.lower() in ("dict", "mapping", "mutablemapping", "defaultdict", "ordereddict") else inner[0], fn, d + 1)]:
                    yield ("many", many)
        elif isinstance(note, (ast.Name, ast.Attribute)):
            for v in self.look(note, fn, None, d + 1):
                if v[0] == "obj":
                    yield from self.made(v[1])

    def made(self, t, deep: int = 0):
        """A live type -> the values it stands for. An interface (Protocol) stands for the project classes that have its methods."""
        if isinstance(t, type) and type(t) is not types.GenericAlias:
            if t not in self.classes:
                return
            if not vars(t).get("_is_protocol"):
                yield ("new", t)
                return
            need = {k for c in _mro(t) if c in self.classes for k, m in vars(c).items() if type(m) is types.FunctionType
                    and not k.startswith("_")}
            for c in sorted(self.classes, key=lambda c: (_module(c), c.__qualname__)) if need else []:
                if not vars(c).get("_is_protocol") and all(any(k in vars(b) for b in _mro(c)) for k in need):
                    yield ("new", c)
        elif deep < 4:
            own = _fields(t)
            if "__metadata__" in own and "__origin__" in own:       # Annotated[User, Depends(...)]
                yield from self.made(own["__origin__"], deep + 1)

    def items(self, v, values=False):
        if v[0] == "many":
            yield from v[1]
            return
        if v[0] == "new" or (v[0] == "obj" and any(c in self.classes for c in _mro(type(v[1])))):
            for m in self.attr(v, "__iter__", 1):
                if self.targets(m):
                    yield from self.returned(m, 1)
            return
        if v[0] != "obj":
            return
        o = v[1]
        if type(o) in (dict, defaultdict) or type(o).__name__ == "OrderedDict":
            xs = list(dict.values(o)) if values else list(dict.keys(o))
        elif type(o) is types.MappingProxyType:
            xs = list(o.values()) if values else list(o)
        elif type(o) in (list, tuple, set, frozenset, deque):
            xs = list(o)
        else:
            return
        for x in xs[:MANY]:
            yield ("obj", x)

    def item(self, v, key, fn, me, d):
        """One entry when the key is known now, else every entry."""
        if v[0] == "many":
            yield from v[1]
            return
        if v[0] == "new" or (v[0] == "obj" and any(c in self.classes for c in _mro(type(v[1])))):
            for m in self.attr(v, "__getitem__", d):
                if self.targets(m):
                    yield from self.returned(m, d)
            return
        if v[0] != "obj":
            return
        o = v[1]
        if type(o) in (list, tuple) and isinstance(key, ast.Constant) and type(key.value) is int:
            if -len(o) <= key.value < len(o):
                yield ("obj", o[key.value])
            return
        if isinstance(o, dict) and _module(type(o)) in ("builtins", "collections"):
            keys = ([k[1] for k in self.look(key, fn, me, d) if k[0] == "obj"] if isinstance(key, (ast.Constant, ast.Attribute))
                    else [])
            known = [x for k, x in list(dict.items(o))
                     if any(k is w or (type(k) is type(w) and type(k) in _PLAIN and k == w) for w in keys)]
            if known or isinstance(key, ast.Constant):
                for x in known:
                    yield ("obj", x)
                return
        yield from self.items(v, values=True)

    def result(self, e, fn, me, d):
        f = e.func
        if isinstance(f, ast.Attribute) and f.attr in ("get", "pop", "values", "setdefault", "copy"):
            held = [v for v in self.look(f.value, fn, me, d) if v[0] == "many" or (v[0] == "obj" and isinstance(v[1], dict))]
            for v in held:
                if f.attr == "copy":
                    yield v
                elif f.attr == "values":
                    yield v if v[0] == "many" else ("obj", [x[1] for x in self.items(v, values=True)])
                elif e.args:
                    yield from self.item(v, e.args[0], fn, me, d)
                    for x in e.args[1:2]:
                        yield from self.look(x, fn, me, d)
            if held:
                return
        if isinstance(f, ast.Attribute) and f.attr == "__new__" and e.args:
            yield from (("new", v[1]) for v in self.look(e.args[0], fn, me, d) if v[0] == "obj" and isinstance(v[1], type))
            return
        for c in self.look(f, fn, me, d):
            o = c[1] if c[0] in ("obj", "method") else None
            if o is getattr and len(e.args) >= 2:
                yield from self.named(e, fn, me, d)
            elif o is functools.partial and e.args:
                yield from self.look(e.args[0], fn, me, d)
            elif o is typing.cast and len(e.args) == 2:
                yield from self.look(e.args[1], fn, me, d)
            elif any(o is x for x in (list, tuple, sorted, reversed, iter, set, filter)) and e.args:
                for v in self.look(e.args[-1], fn, me, d):
                    own = v[0] == "new" or (v[0] == "obj" and any(c in self.classes for c in _mro(type(v[1]))))
                    yield ("many", list(self.items(v))) if own else v
            elif any(o is x for x in (min, max, next)) and e.args:
                for v in self.look(e.args[0], fn, me, d):
                    yield from self.items(v)
            else:
                yield from self.returned(c, d)

    def returned(self, c, d):
        """What calling c gives back: a new instance, or what the project function's `return` lines can be."""
        if c[0] == "node":
            nid, me = c[1], None
        elif c[0] == "new":
            for m in self.attr(c, "__call__", d):
                if m[0] == "method" and self.targets(m):
                    yield from self.returned(m, d + 1)
            return
        elif c[0] in ("obj", "method"):
            o = c[1]
            if isinstance(o, type):
                yield ("new", o)
                return
            me = c[2] if c[0] == "method" else ("obj", o.__self__) if type(o) is types.MethodType else None
            o = self.plain(o)
            if type(o) is not types.FunctionType and not isinstance(o, type):
                for m in self.attr(("obj", o), "__call__", d):
                    if m[0] == "method" and type(m[1]) is types.FunctionType:
                        o, me = m[1], m[2]
            nid = self.node_of(o)
        else:
            return
        f = self.fns.get(nid or "")
        if f and d < DEPTH:
            found = False
            for r in f.returns[:10]:
                for v in self.look(r, f, me, d + 1):
                    found = True
                    yield v
            if not found and f.node.returns is not None:
                for v in self.typed(f.node.returns, f, d + 1):
                    if v[0] == "many" and re.match(r"(Async)?(Iterat|Generat)", (_text(f.node.returns) or "").rpartition(".")[2]):
                        yield from v[1]                            # what a generator gives, like its yield lines
                    else:
                        yield v

    def named(self, e, fn, me, d):
        """getattr(x, name): the attribute, or every function whose name fits what is written, like "do_" + action."""
        key = e.args[1]
        if isinstance(key, ast.Name) and len(b := fn.binds.get(key.id, [])) == 1 and b[0][0] == "is":
            key = b[0][1]
        parts = (key.values if isinstance(key, ast.JoinedStr) else [key.left, key.right] if isinstance(key, ast.BinOp)
                 and isinstance(key.op, ast.Add) else [key])
        pat = "".join(re.escape(p.value) if isinstance(p, ast.Constant) and isinstance(p.value, str) else ".+" for p in parts)
        if pat.strip(".+") == "":
            return
        for v in self.look(e.args[0], fn, me, d):
            if v[0] not in ("obj", "new"):
                continue
            o = v[1]
            names = (vars(o) if type(o) is types.ModuleType
                     else {k for c in _mro(o if isinstance(o, type) else type(o)) for k in vars(c)})
            for k in sorted(k for k in list(names) if isinstance(k, str) and re.fullmatch(pat, k)):
                yield from self.attr(v, k, d)

    # -------------------------------------------------------------- a callee -> nodes of the map
    def targets(self, v) -> list[str]:
        if v[0] == "node":
            return [v[1]]
        if v[0] == "lambda":                                        # a lambda is not a node: what it calls is
            return self._in_lambda(v[1], v[2])
        if v[0] == "new":                                           # an instance called like a function
            return [i for m in self.attr(v, "__call__", 1) for i in self.targets(m)]
        if v[0] not in ("obj", "method"):
            return []
        o = self.plain(v[1])
        if isinstance(o, type):
            if o not in self.classes or not (i := self.class_node(o)):
                return []
            more = [i2 for k in ("__new__", "__post_init__") for c in _mro(o)[:-1] if k in vars(c)
                    and (i2 := self.node_of(self.plain(vars(c)[k])))]
            init = next((vars(c)["__init__"] for c in _mro(o) if "__init__" in vars(c)), None)
            up = self.node_of(self.plain(init))                   # a constructor inherited from a project class
            return list(dict.fromkeys([i, *([] if up in (None, f"{i}.__init__") else [up]), *more]))
        if type(o) is types.FunctionType:
            if o.__name__ == "<lambda>" and len(xs := self.lambdas.get((o.__code__.co_filename, o.__code__.co_firstlineno),
                    [])) >= 1 and o.__code__.co_filename in self.tops:
                return [i for x in xs for i in self._in_lambda(x, self.tops[o.__code__.co_filename])]
            return [i] if (i := self.node_of(o)) else []
        if type(o) in _PLAIN or type(o) in (types.ModuleType, types.BuiltinFunctionType):
            return []
        for c in _mro(type(o)):
            if "__call__" in vars(c):
                return [i] if (i := self.node_of(self.plain(vars(c)["__call__"]))) else []
        return []

    def _in_lambda(self, x, fn) -> list[str]:
        own = {p.arg for p in (*x.args.posonlyargs, *x.args.args, *x.args.kwonlyargs)}
        out = []
        for c in ast.walk(x.body):
            if isinstance(c, ast.Call) and not (isinstance(c.func, ast.Name) and c.func.id in own) and self.fuel > 0:
                out += [i for v in self.look(c.func, fn, None, 1) for i in self.targets(v)]
        return list(dict.fromkeys(out))

    def inside(self, o) -> list[str]:
        """The project functions a library object holds."""
        if id(o) in self._walked:
            return self._walked[id(o)]
        found, seen, todo = {}, {id(o)}, deque([o])
        keep = [o]                                               # ids stay unique while the objects are alive
        while todo and len(seen) < WALK:
            x = todo.popleft()
            t = type(x)
            more: list = []
            if (t in _PLAIN or t in (types.ModuleType, types.BuiltinFunctionType, types.CodeType, types.FrameType)
                or isinstance(x, type)):
                continue
            if t is types.FunctionType:
                nid = self.node_of(self.plain(x)) or self.node_of(x)
                if nid:
                    found.setdefault(nid)
                    continue
                for c in x.__closure__ or ():
                    try:
                        more.append(c.cell_contents)
                    except ValueError:
                        pass
                more.append(x.__dict__.get("__wrapped__"))
            elif t is types.MethodType:
                if nid := self.node_of(self.plain(x)):
                    found.setdefault(nid)
                    continue
                more = [x.__func__, x.__self__]
            elif t is functools.partial:
                more = [x.func, *x.args, *x.keywords.values()]
            elif isinstance(x, dict):
                more = list(dict.values(x))
            elif isinstance(x, (list, tuple, set, frozenset, deque)):
                more = list(x)
            # a project object given to the library: the members of the library's class it redefines
            elif any(c in self.classes for c in _mro(t)):
                lib = [c for c in _mro(t) if c not in self.classes and c is not object]
                for c in _mro(t):
                    if c in self.classes:
                        for k, m in list(vars(c).items()):
                            if ((k == "__call__" or (not k.startswith("__") and any(k in vars(b) for b in lib)))
                                and (nid := self.node_of(self.plain(m)))):
                                found.setdefault(nid)
                continue
            elif _module(t).split(".")[0] in _QUIET or _is(t, "starlette.applications.Starlette", "starlette.routing.Router"):
                continue
            else:
                more = list(_fields(x).values())
            for m in more:
                if id(m) not in seen and type(m) not in _PLAIN:
                    seen.add(id(m))
                    keep.append(m)
                    todo.append(m)
        self._walked[id(o)] = list(found)
        self._alive = getattr(self, "_alive", []) + [o]
        return self._walked[id(o)]

    def box(self, o, text: str, file: str, line: int) -> str:
        """The node of a library object, named after the project variable that holds it."""
        for f, space in self.spaces.items():
            for k, x in list(space.items()):
                if x is o:
                    mod = next((n["id"] for n in self.graph["nodes"] if n["kind"] == "module" and n["file"] == self.files[f]),
                               None)
                    v = f"{mod}.{k}"
                    if self.nodes.get(v, {}).get("kind") == "variable":
                        return self._box(f"lib:{v}", k, o, self.nodes[v].get("file"), self.nodes[v].get("line"), v)
        name = text.rpartition(".")[0] or text
        return self._box(f"lib:{self.files[file]}:{name}", name.split(".")[-1], o, self.files[file], line, name)

    def _box(self, nid, name, o, file, line, full) -> str:
        if nid not in self.nodes:
            n = {"id": nid, "kind": "library", "name": name, "file": file, "line": line,
                 "package": _module(type(o)).split(".")[0], "full_name": full}
            self.nodes[nid] = n
            self.graph["nodes"].append(n)
        return nid

    # -------------------------------------------------------------- the links
    def settle(self) -> dict:
        edges = {(e["source"], e["target"], e["kind"]): e for e in self.graph["edges"]}
        direct = {(a, b) for a, b, k in edges if k in ("calls", "instantiates")}
        runs = {(a, b) for a, b, k in edges if k == "library_runs"}
        done, added = set(), {"calls": 0, "library": 0}

        def add(a, b, kind, site, **more):
            e = edges.get((a, b, kind))
            if e is None:
                e = edges[a, b, kind] = {"source": a, "target": b, "kind": kind, "count": 0, "sites": [], "origin": "memory",
                                         **more}
                self.graph["edges"].append(e)
            if e.get("origin") == "memory":
                e["count"] += 1
                e["sites"].append(site)
            return e

        around: set[tuple[str, str]] = set()                      # (function, the wrapper its decorator puts around it)
        for nid, fn in self.fns.items():
            for o in fn.live:
                while type(o) is types.FunctionType and (o := o.__dict__.get("__wrapped__")) is not None:
                    if (inner := self.node_of(self.plain(o))) and inner != nid:
                        around.add((inner, nid))
        for inner, nid in sorted(around):
            added["calls"] += 1
            add(inner, nid, "wrapped_by", {"file": self.nodes[inner]["file"], "line": self.nodes[inner]["line"],
                                           "text": "decorator"}, only=True)

        for nid, fn in self.fns.items():
            for c in fn.calls:
                text = _text(c.func) or ""
                site = {"file": self.files[fn.file], "line": c.lineno, "text": text, "args": _args(c)}
                found = self.look(c.func, fn)
                if found:
                    done.add((nid, c.lineno, text))
                ids = list(dict.fromkeys(i for v in found for i in self.targets(v)))
                for i in ids:
                    short = i.removesuffix(".__init__")
                    if (nid, i) in direct or (nid, short) in direct or (i, nid) in around:
                        continue
                    if (nid, i, "in_memory") not in edges:
                        added["calls"] += 1
                    add(nid, i, "in_memory", site, only=len(ids) == 1)
                handed = any(self.targets(v) for a in (*c.args, *(k.value for k in c.keywords))
                             if isinstance(a, (ast.Name, ast.Attribute)) for v in self.look(a, fn))
                # a function handed over: the object is being set up
                if ids or handed or not runs_it(text):
                    continue
                for v in found:
                    o = v[2][1] if v[0] == "method" and v[2][0] == "obj" else v[1] if v[0] == "obj" else None
                    if type(o) is types.MethodType:
                        o = o.__self__
                    if (o is None or type(o) in _PLAIN or isinstance(o, (type, dict, list, tuple, set, types.ModuleType))
                        or any(x in self.classes for x in _mro(type(o)))):
                        continue
                    inner = [i for i in self.inside(o) if i != nid]
                    if not inner:
                        continue
                    b = self.box(o, text, fn.file, c.lineno)
                    add(nid, b, "into_library", site)
                    for i in inner:
                        if (b, i) not in runs:
                            runs.add((b, i))
                            added["library"] += 1
                            add(b, i, "library_runs",
                                {"file": self.files[fn.file], "line": c.lineno, "text": "held by the object"})
            def link(ids, e, line, text="") -> None:
                new = [i for i in dict.fromkeys(ids) if i != nid or text == "property"]
                for i in new:
                    if (nid, i) not in direct and i != nid:
                        added["calls"] += (nid, i, "in_memory") not in edges
                        add(nid, i, "in_memory", {"file": self.files[fn.file], "line": line, "text": text or _text(e) or "",
                                                  "args": []}, only=len(new) == 1)

            for e, line, names in fn.maybe:                        # a + b, x in y, len(x), f"{x}"
                if not any((k in self.special) for k in names):
                    continue
                ids = []
                for v in self.look(e, fn):
                    for k in names:
                        if mine := [i for m in self.attr(v, k, 1) for i in self.targets(m)] if v[0] in ("obj", "new") else []:
                            ids += mine
                            break
                link(ids, e, line)
            for x in fn.reads:
                if x.attr in self.props:
                    ids = []
                    for v in self.look(x.value, fn):
                        c = (next((c for c in _mro(v[1] if v[0] == "new" else type(v[1])) if x.attr in vars(c)), None)
                             if v[0] in ("new", "obj") else None)
                        if (c and type(vars(c)[x.attr]) in (property, functools.cached_property)
                            and (i := self.node_of(self.plain(vars(c)[x.attr])))):
                            ids.append(i)
                    link(ids, x, x.lineno, _text(x) or "")
            for x in fn.raises:                                    # FastAPI gives the error to the handler of its class
                link([i for v in self.look(x, fn) if v[0] in ("obj", "new")
                      and (h := self._handler(v[1] if isinstance(v[1], type) else type(v[1])))
                      for i in self.targets(("obj", h))], x, x.lineno, f"raise {_text(x)}")
            # sorted(rows, key=...), reduce(f, steps): a library walks a list of functions
            for c in fn.calls:
                if any(self.targets(v) for v in self.look(c.func, fn)):
                    continue
                # sorted(handlers) calls none of them
                plain = isinstance(c.func, ast.Name) and c.func.id in vars(builtins) and c.func.id not in fn.binds
                for a in () if plain else (*c.args, *(k.value for k in c.keywords)):
                    if isinstance(a, (ast.Name, ast.Attribute)):
                        link([i for v in self.look(a, fn) if v[0] == "many"
                              or (v[0] == "obj" and type(v[1]) in (list, tuple, set, dict)) for w in self.items(v, values=True)
                              if w[0] in ("lambda", "node")
                              or (w[0] == "obj" and type(w[1]) in (types.FunctionType, types.MethodType, functools.partial))
                              for i in self.targets(w)], a, c.lineno, _text(c.func) or "")
                if (isinstance(c.func, ast.Name) and c.func.id in ("sorted", "min", "max", "sum") and c.args
                    and not any(k.arg == "key" for k in c.keywords)):
                    k = "__add__" if c.func.id == "sum" else "__lt__"
                    link([i for v in self.look(c.args[0], fn) for w in self.items(v, values=True) if w[0] in ("obj", "new")
                          for m in self.attr(w, k, 1) for i in self.targets(m)] if k in self.special else [], c, c.lineno)
            for e, line, names in fn.hidden:
                site = {"file": self.files[fn.file], "line": line, "text": _text(e) or "", "args": []}
                for v in self.look(e, fn):
                    if (v[0] in ("obj", "new") and any(c in self.classes for c in _mro(type(v[1]) if v[0] == "obj" else v[1]))
                        and not (v[0] == "obj" and isinstance(v[1], type))):
                        for m in (w for k in names for w in self.attr(v, k, 0)):
                            for i in self.targets(m):
                                if i != nid and (nid, i) not in direct:
                                    added["calls"] += (nid, i, "in_memory") not in edges
                                    add(nid, i, "in_memory", site, only=True)
        unknown = [u for u in self.graph["unresolved"] if u["kind"] == "call"]
        left = [u for u in unknown if (u["source"], u["line"], u["text"]) not in done]
        self.graph["unresolved"] = [u for u in self.graph["unresolved"] if u["kind"] != "call"] + left
        reach = self._reach()
        self.graph["memory"] = {**added, "unknown_before": sum(self._open(u, reach) for u in unknown),
                                "unknown_after": sum(self._open(u, reach) for u in left)}
        return self.graph["memory"]


    def _handler(self, cls):
        """The app's handler for an error class, the closest parent first."""
        own = getattr(self.app, "exception_handlers", None) if self.app is not None else None
        if not isinstance(own, dict) or not isinstance(cls, type):
            return None
        return next((own[c] for c in _mro(cls) if c in own), None)

    def _reach(self) -> set[str]:
        out: dict[str, list] = defaultdict(list)
        for e in self.graph["edges"]:
            if e["kind"] in ("calls", "instantiates", "passes", "returns", "overridden_by", "into_library", "library_runs",
                             "in_memory", "wrapped_by"):
                out[e["source"]] += [e["target"], *([i] if (i := e["target"] + ".__init__") in self.nodes else [])]
        seen, todo = set(), list(self.starts)
        while todo:
            if (i := todo.pop()) not in seen:
                seen.add(i)
                todo += out.get(i, [])
        return seen

    def _open(self, u: dict, reach: set[str]) -> bool:
        """A call a route can reach whose target is not known and could be a project function: {}.get is not one."""
        last = u["text"].rpartition(".")[2]
        return u["source"] in reach and ("." not in u["text"] or any(k[1] == last for k in self.defs))


def settle(graph: dict, root: Path, app=None, state: dict | None = None) -> dict:
    return Memory(graph, root, app, state).settle()
