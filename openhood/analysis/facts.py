"""Facts about every function, class and module-level name, read from the code.

The calls are resolved with a small type model: every value gets a type when the code says what it is (an instance of
a project class, an object coming from a library, a class, a function, a module), and a call's receiver is resolved
through it: `self.store.search()` → `self.store` was set to a `PostgresRegulationRepository(...)` → its method `search`.
Inheritance is followed (a method not defined in a class is looked up in its bases) and the project classes that
override a method are listed as its implementations. When the type model cannot tell, the answer Jedi gave for the
same call site (in the main graph) is used and marked `via: jedi`; otherwise the call stays unresolved, with why.

Nothing is guessed: a name with two different types (assigned from two different things) has no type.
"""

from __future__ import annotations

import ast
import builtins
import re
import tokenize
from dataclasses import asdict, dataclass, field
from pathlib import Path

MAX = 160
_BUILTINS = set(dir(builtins))
_SKIP = (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda)
_ENV_CALLS = {"os.getenv", "os.environ.get", "getenv", "environ.get"}
_URL = re.compile(r"^[a-z][a-z0-9+.-]*://", re.I)


def _t(node: ast.AST | None) -> str | None:
    if node is None:
        return None
    s = " ".join(ast.unparse(node).split())
    return s if len(s) <= MAX else s[: MAX - 1] + "…"


def _own(node: ast.AST):
    """The nodes of a scope's own code: nested functions, classes and lambdas are not entered (they have their own facts)."""
    # a def/class's own code is its body: decorators, defaults and annotations run in the enclosing scope
    stack = (list(node.body) if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
             else list(ast.iter_child_nodes(node)))
    while stack:
        n = stack.pop()
        yield n
        if not isinstance(n, _SKIP):
            stack.extend(ast.iter_child_nodes(n))


# ------------------------------------------------------------------------------------------- types of values

@dataclass(frozen=True)
class Instance:            # an object of a project class
    cls: str

@dataclass(frozen=True)
class ClassRef:            # a project class itself
    cls: str

@dataclass(frozen=True)
class FuncRef:             # a project function or method
    fn: str

@dataclass(frozen=True)
class ModuleRef:           # a project module
    mod: str

@dataclass(frozen=True)
class Lib:                 # something from a library, by the path that led to it: "langchain_openai.ChatOpenAI().ainvoke"
    path: str

    @property
    def package(self) -> str:
        return self.path.split(".")[0].split("(")[0]


@dataclass(frozen=True)
class Builtin:             # a value of a built-in type: dict, list, str…
    name: str


_LITERAL = {ast.Dict: "dict", ast.DictComp: "dict", ast.List: "list", ast.ListComp: "list", ast.Set: "set",
            ast.SetComp: "set", ast.Tuple: "tuple", ast.JoinedStr: "str", ast.GeneratorExp: "generator"}
_BUILTIN_TYPES = {"dict", "list", "set", "tuple", "str", "bytes", "int", "float", "bool", "frozenset", "bytearray"}
_TYPING = {"Dict": "dict", "List": "list", "Set": "set", "Tuple": "tuple", "FrozenSet": "frozenset"}
_RETURNS = {"sorted": "list", "str": "str", "repr": "str", "len": "int", "dict": "dict", "list": "list", "set": "set",
            "tuple": "tuple", "int": "int", "float": "float", "bool": "bool", "frozenset": "frozenset", "bytes": "bytes"}
_METHOD_RETURNS = {("str", "join"): "str", ("str", "strip"): "str", ("str", "lower"): "str", ("str", "upper"): "str",
                   ("str", "replace"): "str", ("str", "split"): "list", ("str", "format"): "str", ("dict", "items"): "dict_items",
                   ("dict", "keys"): "dict_keys", ("dict", "values"): "dict_values", ("dict", "copy"): "dict",
                   ("list", "copy"): "list"}


def show(t) -> str | None:
    if t is None:
        return None
    return {Instance: lambda: f"instance of {t.cls}", ClassRef: lambda: f"class {t.cls}", FuncRef: lambda: f"function {t.fn}",
            ModuleRef: lambda: f"module {t.mod}", Lib: lambda: f"library {t.path}", Builtin: lambda: t.name}[type(t)]()


# ------------------------------------------------------------------------------------------- facts

@dataclass
class Target:
    kind: str                       # function | method | class | library | builtin | unresolved
    id: str | None = None           # project scope id, or the library path
    via: str | None = None          # how it was found: the receiver's type, or "jedi"
    reason: str | None = None       # why it is unresolved
    implementations: list[str] = field(default_factory=list)   # project methods overriding the one reached
    package: str | None = None


@dataclass
class Call:
    line: int
    text: str
    callee: str
    args: list[str]
    kwargs: dict[str, str]
    awaited: bool
    creates: bool
    target: Target


@dataclass
class Param:
    name: str
    kind: str
    annotation: str | None
    default: str | None
    type: str | None


@dataclass
class FunctionFacts:
    id: str
    name: str
    kind: str                       # function | method | nested function
    owner: str | None
    file: str
    line: int
    end_line: int
    is_async: bool
    is_generator: bool
    decorators: list[str]
    params: list[Param]
    returns_annotation: str | None
    doc: str | None
    calls: list[Call]
    creates: list[str]
    reads: list[dict]
    writes: dict
    returns: list[dict]
    raises: list[dict]
    catches: list[dict]
    literals: list[dict]
    measures: dict


@dataclass
class ClassFacts:
    id: str
    name: str
    file: str
    line: int
    end_line: int
    decorators: list[str]
    bases: list[dict]
    subclasses: list[str]
    class_attributes: list[dict]
    instance_attributes: list[dict]
    methods: list[str]
    init_params: list[Param]
    doc: str | None


@dataclass
class VariableFacts:
    id: str
    name: str
    scope: str
    file: str
    line: int
    value: str | None
    annotation: str | None
    type: str | None
    assigned_lines: list[int]
    read_by: list[str]


# ------------------------------------------------------------------------------------------- the resolver

class Project:
    def __init__(self, root: Path, model: dict, graph: dict | None = None) -> None:
        self.root, self.model, self.S = root, model, model["scopes"]
        self.mods = {f["module"]: f["file"] for f in model["files"]}
        self.node: dict[str, ast.AST] = {}             # scope id → its AST node
        self.assigns: dict[str, dict[str, list]] = {}  # scope id → name → [(value, annotation, how)]
        self.kids: dict[str, list[str]] = {}
        for sid, s in self.S.items():
            if s["parent"]:
                self.kids.setdefault(s["parent"], []).append(sid)
        self._load()
        self.memo: dict = {}
        self.busy: set = set()
        # Jedi's answer for each call site of the main graph: (file, line, callee text) → (target id, edge kind, type)
        self.jedi: dict[tuple, tuple] = {}
        self.ext: dict[str, dict] = {}
        self.gid_scope: dict[str, str] = {}
        if graph:
            for n in graph["nodes"]:
                if n["kind"] == "external":
                    self.ext[n["id"]] = n
            pos = {(s["file"], s["line"], s["name"]): sid for sid, s in self.S.items()}
            for n in graph["nodes"]:
                if n.get("file") and n.get("line") and (n["file"], n["line"], n.get("name")) in pos:
                    self.gid_scope[n["id"]] = pos[(n["file"], n["line"], n["name"])]
            for e in graph["edges"]:
                if e["kind"] in ("calls", "instantiates"):
                    for st in e["sites"]:
                        self.jedi[(st.get("file"), st.get("line"), st.get("text"))] = (e["target"], e["kind"])
        self.subclasses: dict[str, list[str]] = {}
        for sid, s in self.S.items():
            if s["kind"] == "ClassDef":
                for b in self.bases(sid):
                    if isinstance(b, ClassRef):
                        self.subclasses.setdefault(b.cls, []).append(sid)

    # -- loading: the AST node of every scope, and the values assigned in it
    def _load(self) -> None:
        by_file: dict[str, list[str]] = {}
        for sid, s in self.S.items():
            by_file.setdefault(s["file"], []).append(sid)
        for file, sids in by_file.items():
            try:
                with tokenize.open(self.root / file) as fh:
                    tree = ast.parse(fh.read())
            except (SyntaxError, OSError, UnicodeDecodeError):
                continue
            at = {(self.S[s]["kind"], self.S[s]["line"], self.S[s]["name"]): s for s in sids}
            for s in sids:
                if self.S[s]["kind"] == "Module":
                    self.node[s] = tree
            for n in ast.walk(tree):
                if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                    sid = at.get((type(n).__name__, n.lineno, n.name))
                    if sid:
                        self.node[sid] = n
        for sid, n in self.node.items():
            a: dict[str, list] = {}
            for x in _own(n):
                if isinstance(x, ast.Assign):
                    for t in x.targets:
                        if isinstance(t, ast.Name):
                            a.setdefault(t.id, []).append((x.value, None, "assign"))
                elif isinstance(x, ast.AnnAssign) and isinstance(x.target, ast.Name):
                    a.setdefault(x.target.id, []).append((x.value, x.annotation, "annassign"))
                elif isinstance(x, ast.NamedExpr):
                    a.setdefault(x.target.id, []).append((x.value, None, "walrus"))
                elif isinstance(x, (ast.With, ast.AsyncWith)):
                    for it in x.items:
                        if isinstance(it.optional_vars, ast.Name):
                            a.setdefault(it.optional_vars.id, []).append((it.context_expr, None, "with"))
                elif isinstance(x, (ast.For, ast.AsyncFor)) and isinstance(x.target, ast.Name):
                    a.setdefault(x.target.id, []).append((None, None, "for"))
            self.assigns[sid] = a

    # -- names
    def lookup(self, sid: str, name: str) -> str | None:
        """The scope a name read in `sid` belongs to (Python's rules: local, enclosing functions, module)."""
        s = self.S.get(sid)
        if s is None:
            return None
        decl = s["declared"].get(name)
        mod = sid
        while self.S[mod]["parent"]:
            mod = self.S[mod]["parent"]
        if decl == "global":
            return mod
        if any(b["name"] == name for b in s["bindings"]) and decl != "nonlocal":
            return sid
        p = s["parent"]
        while p:
            ps = self.S[p]
            if ps["kind"] != "ClassDef" and any(b["name"] == name for b in ps["bindings"]):
                return p
            p = ps["parent"]
        return None

    def name_type(self, sid: str, name: str):
        owner = self.lookup(sid, name)
        if owner is None:
            return None
        key = ("n", owner, name)
        if key in self.memo:
            return self.memo[key]
        if key in self.busy:
            return None
        self.busy.add(key)
        try:
            t = self._name_type(owner, name)
        finally:
            self.busy.discard(key)
        self.memo[key] = t
        return t

    def _name_type(self, owner: str, name: str):
        s = self.S[owner]
        for k in self.kids.get(owner, []):          # def / class
            ks = self.S[k]
            if ks["name"] == name and ks["kind"] in ("FunctionDef", "AsyncFunctionDef"):
                return FuncRef(k)
            if ks["name"] == name and ks["kind"] == "ClassDef":
                return ClassRef(k)
        bs = [b for b in s["bindings"] if b["name"] == name]
        for b in bs:
            if "imports" in b:
                t = b.get("target") or ""
                if t.startswith("library:"):
                    return Lib(t[8:])
                if ":" in t:
                    m, n = t.split(":", 1)
                    return self.name_type(m, n) if m in self.S else None
                return ModuleRef(t) if t in self.S else None
        params = [b for b in bs if b["by"] == "arg"]
        if params:
            return self.param_type(owner, name)
        types = set()
        for value, ann, how in self.assigns.get(owner, {}).get(name, []):
            t = self.ann_type(owner, ann) if ann is not None else None
            if t is None and value is not None:
                t = self.type_of(value, owner)
            types.add(t)
        return types.pop() if len(types) == 1 else None

    def param_type(self, fn: str, name: str):
        node = self.node.get(fn)
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            return None
        a = node.args
        allp = [*a.posonlyargs, *a.args]
        parent = self.S[fn]["parent"]
        if allp and allp[0].arg == name and self.S[parent]["kind"] == "ClassDef":
            decos = {_t(d) for d in node.decorator_list}
            if "staticmethod" not in decos:
                return ClassRef(parent) if "classmethod" in decos else Instance(parent)
        for p in [*allp, *a.kwonlyargs]:
            if p.arg == name and p.annotation is not None:
                return self.ann_type(parent, p.annotation)
        return None

    def ann_type(self, sid: str, ann: ast.AST | None):
        """The type an annotation names, as an instance: `store: RegulationRepository`, `Optional[X]`, `X | None`."""
        if ann is None:
            return None
        if isinstance(ann, ast.Constant) and isinstance(ann.value, str):
            try:
                ann = ast.parse(ann.value, mode="eval").body
            except SyntaxError:
                return None
        if isinstance(ann, ast.BinOp) and isinstance(ann.op, ast.BitOr):
            sides = [x for x in (ann.left, ann.right) if not (isinstance(x, ast.Constant) and x.value is None)]
            return self.ann_type(sid, sides[0]) if len(sides) == 1 else None
        base = ann.value if isinstance(ann, ast.Subscript) else ann
        bn = base.id if isinstance(base, ast.Name) else base.attr if isinstance(base, ast.Attribute) else None
        if bn in _BUILTIN_TYPES and (isinstance(base, ast.Name) and self.lookup(sid, bn) is None):
            return Builtin(bn)
        if bn in _TYPING:
            return Builtin(_TYPING[bn])
        if isinstance(ann, ast.Subscript) and _t(ann.value) in ("Optional", "typing.Optional", "Annotated", "typing.Annotated"):
            inner = ann.slice.elts[0] if isinstance(ann.slice, ast.Tuple) else ann.slice
            return self.ann_type(sid, inner)
        t = self.type_of(ann, sid)
        if isinstance(t, ClassRef):
            return Instance(t.cls)
        if isinstance(t, Lib):
            return Lib(t.path + "()")
        return None

    # -- expressions
    def type_of(self, e: ast.AST, sid: str):
        if type(e) in _LITERAL:
            return Builtin(_LITERAL[type(e)])
        if isinstance(e, ast.Constant) and type(e.value) in (str, bytes, int, float, bool):
            return Builtin(type(e.value).__name__)
        if isinstance(e, ast.Name) and self.lookup(sid, e.id) is None and e.id in _RETURNS:
            return ClassRef("builtin:" + e.id) if e.id in _BUILTIN_TYPES else None
        if isinstance(e, ast.Name):
            if self.lookup(sid, e.id) is None:
                return None
            return self.name_type(sid, e.id)
        if isinstance(e, ast.Attribute):
            base = self.type_of(e.value, sid)
            return self.member(base, e.attr)
        if isinstance(e, ast.Call):
            if isinstance(e.func, ast.Name) and self.lookup(sid, e.func.id) is None and e.func.id in _RETURNS:
                return Builtin(_RETURNS[e.func.id])
            f = self.type_of(e.func, sid)
            if isinstance(f, Builtin):          # a method of a built-in value
                return None
            if isinstance(e.func, ast.Attribute):
                rt = self.type_of(e.func.value, sid)
                if isinstance(rt, Builtin):
                    r = _METHOD_RETURNS.get((rt.name, e.func.attr))
                    return Builtin(r) if r else None
            if isinstance(f, ClassRef) and f.cls.startswith("builtin:"):
                return Builtin(f.cls[8:])
            if isinstance(f, ClassRef):
                return Instance(f.cls)
            if isinstance(f, FuncRef):
                node = self.node.get(f.fn)
                return (self.ann_type(self.S[f.fn]["parent"], node.returns) if node is not None and node.returns is not None
                        else None)
            if isinstance(f, Lib):
                return Lib(f.path + "()")
            return None
        if isinstance(e, ast.Await):
            return self.type_of(e.value, sid)
        return None

    def member(self, base, attr: str):
        if base is None:
            return None
        if isinstance(base, ModuleRef):
            if base.mod in self.S and self.lookup(base.mod, attr) == base.mod:
                return self.name_type(base.mod, attr)
            sub = f"{base.mod}.{attr}"
            return ModuleRef(sub) if sub in self.S else None
        if isinstance(base, Lib):
            return Lib(f"{base.path}.{attr}")
        if isinstance(base, Builtin):
            return Builtin(f"{base.name}.{attr}")
        if isinstance(base, ClassRef) and base.cls.startswith("builtin:"):
            return Builtin(f"{base.cls[8:]}.{attr}")
        if isinstance(base, (Instance, ClassRef)):
            return self.class_member(base.cls, attr, instance=isinstance(base, Instance))
        return None

    def class_member(self, cls: str, attr: str, instance: bool = True, depth: int = 0):
        """A method or attribute of a project class, through its bases."""
        if depth > 8:
            return None
        for k in self.kids.get(cls, []):
            if self.S[k]["name"] == attr and self.S[k]["kind"] in ("FunctionDef", "AsyncFunctionDef"):
                return FuncRef(k)
            if self.S[k]["name"] == attr and self.S[k]["kind"] == "ClassDef":
                return ClassRef(k)
        if any(b["name"] == attr for b in self.S[cls]["bindings"]):
            t = self.name_type(cls, attr)
            if t is not None:
                return t
        if instance:
            t = self.instance_attr(cls, attr)
            if t is not None:
                return t
        for b in self.bases(cls):
            if isinstance(b, ClassRef):
                t = self.class_member(b.cls, attr, instance, depth + 1)
                if t is not None:
                    return t
            elif isinstance(b, Lib):
                return Lib(f"{b.path}().{attr}" if instance else f"{b.path}.{attr}")
        return None

    def instance_attr(self, cls: str, attr: str):
        """`self.<attr> = value` in the class's methods: one type if every assignment agrees."""
        key = ("a", cls, attr)
        if key in self.memo:
            return self.memo[key]
        if key in self.busy:
            return None
        self.busy.add(key)
        types = set()
        try:
            for m in self.kids.get(cls, []):
                node = self.node.get(m)
                if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    continue
                me = (node.args.posonlyargs + node.args.args)[:1]
                if not me:
                    continue
                for x in _own(node):
                    targets, value, ann = [], None, None
                    if isinstance(x, ast.Assign):
                        targets, value = x.targets, x.value
                    elif isinstance(x, ast.AnnAssign):
                        targets, value, ann = [x.target], x.value, x.annotation
                    for t in targets:
                        if (isinstance(t, ast.Attribute) and t.attr == attr and isinstance(t.value, ast.Name)
                                and t.value.id == me[0].arg):
                            ty = self.ann_type(m, ann) if ann is not None else None
                            if ty is None and value is not None:
                                ty = self.type_of(value, m)
                            if not (isinstance(value, ast.Constant) and value.value is None and ty is None):
                                types.add(ty)
        finally:
            self.busy.discard(key)
        t = types.pop() if len(types) == 1 else None
        self.memo[key] = t
        return t

    def bases(self, cls: str) -> list:
        key = ("b", cls)
        if key in self.memo:
            return self.memo[key]
        node = self.node.get(cls)
        out = [self.type_of(b, self.S[cls]["parent"]) for b in node.bases] if isinstance(node, ast.ClassDef) else []
        self.memo[key] = out
        return out

    # -- calls
    def target(self, call: ast.Call, sid: str, file: str) -> tuple[Target, bool]:
        f = call.func
        t = self.type_of(f, sid)
        via = None
        if isinstance(f, ast.Attribute):
            rt = self.type_of(f.value, sid)
            via = f"{_t(f.value)}: {show(rt)}" if rt is not None else None
        if isinstance(t, Builtin):
            return Target("builtin", t.name, via), False
        if isinstance(t, ClassRef) and t.cls.startswith("builtin:"):
            return Target("builtin", t.cls[8:]), True
        if isinstance(t, FuncRef):
            parent = self.S[self.S[t.fn]["parent"]]
            kind = "method" if parent["kind"] == "ClassDef" else "function"
            impl = self.overrides(t.fn) if kind == "method" else []
            return Target(kind, t.fn, via, implementations=impl), False
        if isinstance(t, ClassRef):
            init = next((k for k in self.kids.get(t.cls, []) if self.S[k]["name"] == "__init__"), None)
            return Target("class", t.cls, via, implementations=[init] if init else []), True
        if isinstance(t, Lib):
            j = self.jedi.get((file, call.lineno, _t(f)))
            creates = bool(j and j[1] == "instantiates")
            return Target("library", t.path, via, package=t.package), creates
        if isinstance(f, ast.Name) and self.lookup(sid, f.id) is None and f.id in _BUILTINS:
            return Target("builtin", f.id), f.id[:1].isupper()
        j = self.jedi.get((file, call.lineno, _t(f)))         # the type model could not tell: Jedi's answer
        if j:
            tid, ek = j
            if tid in self.gid_scope:
                sc = self.gid_scope[tid]
                kind = ("class" if self.S[sc]["kind"] == "ClassDef" else "method"
                        if self.S[self.S[sc]["parent"]]["kind"] == "ClassDef" else "function")
                return Target(kind, sc, "jedi"), ek == "instantiates"
            if tid.startswith("ext:"):
                full = self.ext.get(tid, {}).get("full_name", tid[4:])
                return Target("library", full, "jedi", package=full.split(".")[0]), ek == "instantiates"
        reason = "dynamic callee"
        if isinstance(f, ast.Attribute):
            reason = f"type of {_t(f.value)} not known" if self.type_of(f.value, sid) is None else f"no attribute {f.attr} found"
        elif isinstance(f, ast.Name):
            reason = f"{f.id} not bound" if self.lookup(sid, f.id) is None else f"type of {f.id} not known"
        return Target("unresolved", None, reason=reason), False

    def overrides(self, method: str) -> list[str]:
        """Project methods with the same name in classes that inherit from the method's class."""
        cls, name, out, seen = self.S[method]["parent"], self.S[method]["name"], [], set()
        stack = list(self.subclasses.get(cls, []))
        while stack:
            c = stack.pop()
            if c in seen:
                continue
            seen.add(c)
            m = next((k for k in self.kids.get(c, []) if self.S[k]["name"] == name), None)
            if m:
                out.append(m)
            stack.extend(self.subclasses.get(c, []))
        return sorted(out)


# ------------------------------------------------------------------------------------------- building the facts

def _params(p: Project, sid: str, node) -> list[Param]:
    a = node.args
    pos = [*a.posonlyargs, *a.args]
    defaults = [None] * (len(pos) - len(a.defaults)) + list(a.defaults)
    out = []
    for arg, d in zip(pos, defaults):
        out.append(Param(arg.arg, "positional", _t(arg.annotation), _t(d), show(p.param_type(sid, arg.arg))))
    if a.vararg:
        out.append(Param(a.vararg.arg, "*args", _t(a.vararg.annotation), None, None))
    for arg, d in zip(a.kwonlyargs, a.kw_defaults):
        out.append(Param(arg.arg, "keyword-only", _t(arg.annotation), _t(d), show(p.param_type(sid, arg.arg))))
    if a.kwarg:
        out.append(Param(a.kwarg.arg, "**kwargs", _t(a.kwarg.annotation), None, None))
    return out


def _literals(node) -> list[dict]:
    out, env = [], set()
    for x in _own(node):
        if isinstance(x, ast.Call) and _t(x.func) in _ENV_CALLS and x.args and isinstance(x.args[0], ast.Constant):
            env.add(id(x.args[0]))
        if (isinstance(x, ast.Subscript) and _t(x.value) in ("os.environ", "environ") and isinstance(x.slice, ast.Constant)):
            env.add(id(x.slice))
    body = getattr(node, "body", [])
    doc = body[0].value if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant) else None
    for x in _own(node):
        if isinstance(x, ast.Constant) and isinstance(x.value, str) and x.value.strip() and x is not doc:
            v = x.value if len(x.value) <= MAX else x.value[: MAX - 1] + "…"
            kind = "env" if id(x) in env else "url" if _URL.match(x.value) else "string"
            out.append({"line": x.lineno, "kind": kind, "value": v})
    return sorted(out, key=lambda d: d["line"])


def build(root: str | Path, model: dict, graph: dict | None = None) -> dict:
    root = Path(root)
    p = Project(root, model, graph)
    S = model["scopes"]
    g_nodes = {}
    if graph:
        for n in graph["nodes"]:
            if n.get("file") and n.get("line"):
                g_nodes[(n["file"], n["line"], n.get("name"))] = n
    read_by: dict[str, set] = {}
    for sid, s in S.items():
        for u in s["uses"]:
            if u.get("binding"):
                read_by.setdefault(u["binding"], set()).add(sid)

    functions, classes, variables = {}, {}, {}
    for sid, s in S.items():
        node = p.node.get(sid)
        parent = S.get(s["parent"]) if s["parent"] else None
        if s["kind"] in ("FunctionDef", "AsyncFunctionDef") and node is not None:
            calls, creates = [], []
            awaited = {id(x.value) for x in _own(node) if isinstance(x, ast.Await)}
            for x in _own(node):
                if isinstance(x, ast.Call):
                    tgt, made = p.target(x, sid, s["file"])
                    calls.append(Call(x.lineno, _t(x), _t(x.func), [_t(a) for a in x.args],
                                      {k.arg or "**": _t(k.value) for k in x.keywords}, id(x) in awaited, made, tgt))
                    if made:
                        creates.append(tgt.id or _t(x.func))
            calls.sort(key=lambda c: c.line)
            gn = g_nodes.get((s["file"], s["line"], s["name"]), {})
            writes = {"locals": sorted({b["name"] for b in s["bindings"] if b["by"] != "arg"}),
                      "attributes": [{"target": a["target"], "value": a.get("value"), "line": a["line"]}
                                     for a in s["attributes"]],
                      "globals": sorted(n for n, d in s["declared"].items() if d in ("global", "nonlocal"))}
            reads, seen = [], set()
            own_names = {b["name"] for b in s["bindings"]}
            for u in s["uses"]:
                if u["name"] in seen or u["name"] in own_names:
                    continue
                seen.add(u["name"])
                reads.append({"name": u["name"], "from": u.get("binding"), "type": show(p.name_type(sid, u["name"]))})
            own = list(_own(node))
            functions[sid] = FunctionFacts(
                id=sid, name=s["name"],
                kind="method" if parent and parent["kind"] == "ClassDef" else "function" if parent and parent["kind"] == "Module"
                else "nested function",
                owner=parent["name"] if parent and parent["kind"] != "Module" else None,
                file=s["file"], line=s["line"], end_line=s["end_line"], is_async=s["kind"] == "AsyncFunctionDef",
                is_generator=any(isinstance(x, (ast.Yield, ast.YieldFrom)) for x in own),
                decorators=["@" + _t(d) for d in node.decorator_list], params=_params(p, sid, node),
                returns_annotation=_t(node.returns), doc=ast.get_docstring(node),
                calls=calls, creates=creates, reads=reads, writes=writes,
                returns=[{"line": x.lineno, "kind": type(x).__name__.lower(), "value": _t(x.value)}
                         for x in own if isinstance(x, (ast.Return, ast.Yield, ast.YieldFrom))],
                raises=[{"line": x.lineno, "value": _t(x.exc)} for x in own if isinstance(x, ast.Raise)],
                catches=[{"line": x.lineno, "type": _t(x.type) or "any exception"} for x in own
                         if isinstance(x, ast.ExceptHandler)],
                literals=_literals(node),
                measures={"lines": s["end_line"] - s["line"] + 1, "complexity": gn.get("complexity"),
                          "nesting": gn.get("nesting"),
                          "branches": sum(isinstance(x, (ast.If, ast.IfExp, ast.match_case)) for x in own),
                          "loops": sum(isinstance(x, (ast.For, ast.AsyncFor, ast.While, ast.comprehension)) for x in own),
                          "calls": len(calls)},
            )
        elif s["kind"] == "ClassDef" and node is not None:
            init = next((k for k in p.kids.get(sid, []) if S[k]["name"] == "__init__"), None)
            inst = {}
            for m in p.kids.get(sid, []):
                for a in S[m]["attributes"]:
                    mm = re.fullmatch(r"(\w+)\.(\w+)", a["target"] or "")
                    if mm and mm.group(1) in ("self",) and mm.group(2) not in inst:
                        inst[mm.group(2)] = {"name": mm.group(2), "value": a.get("value"), "method": S[m]["name"],
                                             "line": a["line"],
                                             "type": show(p.instance_attr(sid, mm.group(2)))}
            classes[sid] = ClassFacts(
                id=sid, name=s["name"], file=s["file"], line=s["line"], end_line=s["end_line"],
                decorators=["@" + _t(d) for d in node.decorator_list],
                bases=[{"text": _t(b), "type": show(t)} for b, t in zip(node.bases, p.bases(sid))],
                subclasses=sorted(p.subclasses.get(sid, [])),
                class_attributes=[{"name": b["name"], "value": b.get("value"), "line": b["line"]} for b in s["bindings"]
                                  if not any(S[k]["name"] == b["name"] for k in p.kids.get(sid, []))],
                instance_attributes=list(inst.values()),
                methods=[k for k in p.kids.get(sid, []) if S[k]["kind"] in ("FunctionDef", "AsyncFunctionDef")],
                init_params=_params(p, init, p.node[init])[1:] if init and init in p.node else [],
                doc=ast.get_docstring(node),
            )
        if s["kind"] in ("Module", "ClassDef"):
            seen = set()
            for b in s["bindings"]:
                if b["name"] in seen or "imports" in b or any(S[k]["name"] == b["name"] for k in p.kids.get(sid, [])):
                    continue
                seen.add(b["name"])
                vals = p.assigns.get(sid, {}).get(b["name"], [])
                ann = next((a for _, a, _h in vals if a is not None), None)
                variables[f"{sid}:{b['name']}"] = VariableFacts(
                    id=f"{sid}:{b['name']}", name=b["name"], scope=sid, file=s["file"], line=b["line"], value=b.get("value"),
                    annotation=_t(ann), type=show(p.name_type(sid, b["name"]) if sid in p.S else None),
                    assigned_lines=sorted({x["line"] for x in s["bindings"] if x["name"] == b["name"]}),
                    read_by=sorted(read_by.get(f"{sid}:{b['name']}", set()) - {sid}))

    all_calls = [c for f in functions.values() for c in f.calls]
    by = {}
    for c in all_calls:
        k = c.target.kind + (" (jedi)" if c.target.via == "jedi" else "")
        by[k] = by.get(k, 0) + 1
    return {
        "functions": {k: asdict(v) for k, v in functions.items()},
        "classes": {k: asdict(v) for k, v in classes.items()},
        "variables": {k: asdict(v) for k, v in variables.items()},
        "stats": {"functions": len(functions), "classes": len(classes), "variables": len(variables), "calls": len(all_calls),
                  "calls_by_target": dict(sorted(by.items(), key=lambda x: -x[1]))},
    }
